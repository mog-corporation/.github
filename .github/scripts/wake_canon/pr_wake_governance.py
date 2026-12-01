#!/usr/bin/env python3
"""pr_wake_governance.py - contrato de wake gobernado por EVENTO DE PR (espeja mog-github-wake:v1).

Via mas efectiva sin sobre-ingenieria: el receptor es GitHub Actions (nativo, autenticado); el
wake es un repository_dispatch al actuador canonico (el mismo que consume el wake de debates).
No abre sesiones; solo produce el contrato de dispatch + telemetria. Fail-closed. SIN secretos.

AUTORIZACION (hallazgo P2, review 4574166934): el contrato escrito en el cuerpo del PR no se
cree por si solo: el cuerpo lo puede editar cualquiera con permiso sobre el PR. Antes de emitir
se liga a la evidencia autenticada del evento:
  - `writer` debe ser el AUTOR del PR (`pull_request.user.login`, normalizado sin `[bot]`);
  - el `Independent verifier` declarado debe estar ASIGNADO en GitHub (`assignees` o
    `requested_reviewers`) ademas de pertenecer a MOG_TRUSTED_WAKE_AUTHORS;
  - el actor autenticado (`sender.login`) debe ser el autor, el verificador asignado o un actor
    del roster;
  - el JOB debe ser unico en el cuerpo y coincidir con el marcador canonico
    `mog-review-rounds:v1` del mismo HEAD, escritor y verificador.
El marcador es coherencia y trazabilidad, no identidad (asi lo declara check_review_rounds): la
identidad la fijan autor, asignacion y sender. Un campo forjado cierra REJECTED; un dato ausente
cierra NO_MEDIDO. Nunca verde por suposicion.

ALIAS AUTENTICADO (P2 review 4574275521): la cuenta GitHub y el actor canonico no son el mismo
slug. `qoderai[bot]`/`qoderai` es el login de la app y `ingenieria-qoder` es el actor (AGENTS.md,
regla de Qoder como contraparte). Antes de comparar asignacion, roster o marcador, todo login se
resuelve contra el registro canonico versionado `execution-surfaces.active.json` mediante el
modulo compartido `identidades_wake.py` (`identity_evidence.login`/`app_slug` -> `actor_id`); el
receptor usa la MISMA resolucion para su roster (P2 review 4574347639). El dispatch conserva el
slug canonico, que es el que compara el receptor. Sin registro legible el pase cierra NO_MEDIDO.

REACTIVACION POR EDICION (P2 review 4574275527): un push deja el marcador anterior y el
`synchronize` cierra MARCADOR_HEAD_DIVERGENTE; corregir el marcador no genera otro evento. El
workflow escucha tambien `edited` (solo cambios de cuerpo): el emisor revalida el marcador
exact-head y, si ya coincide, emite. DEDUPE EN EL EVENTO (P2 review 4574373867): solo se emite
en la transicion de un cuerpo NO despachable a uno despachable para este HEAD/JOB/escritor
(`changes.body.from`); un segundo `edited` que conserva el marcador exacto cierra
`SKIP/EDITED_SIN_TRANSICION` sin dispatch. No depende de estado local del runner ni del
state-file opcional del receptor: el evento es el mecanismo primario.

SEDE DE DEDUPE (P2 review 4574479159): la guarda de transicion solo mira el cuerpo anterior, de
modo que alternar exact->stale->exact volvia a emitir en cada restauracion. La clave PR+HEAD se
CONSUME ahora de forma atomica ANTES del dispatch en una sede gobernada de GitHub (`sede_wake.py`:
`POST /git/refs` crea `refs/tags/mog-wake-ledger/pr-<n>-<head12>`; 201 gana, 422 "already exists"
cierra `SKIP/CLAVE_YA_CONSUMIDA`). Es un CAS del servidor: sobrevive a reinicios y a runs
simultaneos sin depender del state-file opcional del receptor ni de estado local del runner. La
primera emision de cada HEAD nuevo gana la clave (un push cambia el HEAD y vuelve a despertar).

IDEMPOTENCIA: la clave se deriva del PR+HEAD, no del run_id; asi un `synchronize` repetido o un
rerun del mismo HEAD no multiplican el consumo. El workflow agrupa la concurrencia por PR+HEAD
(`cancel-in-progress: false`) y la sede es el arbitro atomico entre runs.

ENTREGA: el emisor entrega el sobre por la misma sede (`POST /dispatches`, o el doble local del
banco). Un rechazo PROBADO (4xx) libera la clave para permitir el reintento; una respuesta
ambigua (5xx/red) la conserva: fail-closed, nunca dos wakes por la misma clave. Sin sede o
entrega declaradas el pase cierra NO_MEDIDO.

Sobre del dispatch: el contrato viaja ANIDADO bajo `wake` dentro del `client_payload`. GitHub
rechaza `POST /dispatches` con HTTP 422 cuando el `client_payload` pasa de 10 propiedades raiz
("No more than 10 properties are allowed"); anidar deja la raiz en una sola clave, que es el
mismo sobre que ya usa el wake de debates (mog-github-wake). El tope se mide igualmente en cada
pase y, si se excediera, el pase cierra NO_MEDIDO sin emitir.

Uso: pr_wake_governance.py --event <GITHUB_EVENT_PATH> --repo OWNER/REPO [--run-id N]
      Entorno: MOG_WAKE_SEDE=ref|archivo:<dir>, MOG_WAKE_ENTREGA=api|archivo:<f>,
      MOG_WAKE_SEDE_SHA=<commit de la rama base>, GH_TOKEN/GITHUB_TOKEN.
Salida: JSON de telemetria de una linea. Exit 0 = DISPATCH_OK (consumida la sede y entregado);
1 = REJECTED/SKIP (no emitir, visible); 2 = NO_MEDIDO (no emitir, dato ausente o sede/entrega
no medible). El dedupe PR+HEAD vive en la sede, no en el runner ni en el receptor.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

# La resolucion cuenta GitHub -> actor es la MISMA que usa el receptor (una sola copia):
# `identidades_wake.py` contra el registro canonico `execution-surfaces.active.json`.
_DIRECTORIO = Path(__file__).resolve().parent
if str(_DIRECTORIO) not in sys.path:
    sys.path.insert(0, str(_DIRECTORIO))
from identidades_wake import actores_canonicos, actor_canonico, registro_identidades  # noqa: E402
import sede_wake  # noqa: E402

WRITER_RE = re.compile(r"(?im)^\W*writer:\s*`?([a-z0-9][a-z0-9._-]*)`?")
VERIFIER_RE = re.compile(r"(?im)^\W*independent verifier:\s*`?([a-z0-9][a-z0-9._-]*)`?")
JOB_RE = re.compile(r"\bj[0-9a-f]{12}\b")
JOB_ID_RE = re.compile(r"^j[0-9a-f]{12}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
MARCADOR_RONDAS_RE = re.compile(r"<!--\s*mog-review-rounds:v1\s+(\{.*?\})\s*-->", re.S)

EVENT_TYPE = "mog-pr-wake"
LIMITE_CLAVES_GITHUB = 10  # POST /dispatches: mas de 10 propiedades raiz en client_payload => HTTP 422


def medir_limite(payload: dict) -> tuple[int, dict]:
    """Mide el tope de propiedades raiz del client_payload; por encima de 10 GitHub responde 422."""
    claves = sorted(payload)
    medida = {"claves": len(claves), "limite": LIMITE_CLAVES_GITHUB}
    if len(claves) > LIMITE_CLAVES_GITHUB:
        return 2, dict(medida, state="NO_MEDIDO", cause="CLIENT_PAYLOAD_EXCEDE_LIMITE_GITHUB")
    return 0, dict(medida, state="OK")


def envolver_dispatch(dispatch: dict) -> tuple[int, dict, dict]:
    """Anida el contrato bajo `wake`: la raiz queda en 1 clave y no choca con el tope de GitHub."""
    sobre = {"event_type": EVENT_TYPE, "client_payload": {"wake": dispatch}}
    codigo, medida = medir_limite(sobre["client_payload"])
    return codigo, medida, sobre


def asignados(pr: dict, registro: dict[str, str] | None = None) -> set[str]:
    """Asignacion viva en GitHub resuelta a actores canonicos (assignees + requested_reviewers)."""
    gente = list(pr.get("assignees") or []) + list(pr.get("requested_reviewers") or [])
    return {s for s in (actor_canonico((x or {}).get("login"), registro)
                        for x in gente if isinstance(x, dict)) if s}


def marcador_rondas(body: str) -> tuple[dict | None, str]:
    """Marcador canonico `mog-review-rounds:v1`: exactamente uno (coherencia, no identidad)."""
    marcas = MARCADOR_RONDAS_RE.findall(body or "")
    if not marcas:
        return None, "MARCADOR_RONDAS_AUSENTE"
    if len(marcas) != 1:
        return None, "MARCADOR_RONDAS_NO_UNICO"
    try:
        datos = json.loads(marcas[0])
    except ValueError:
        return None, "MARCADOR_RONDAS_JSON_INVALIDO"
    return (datos, "") if isinstance(datos, dict) else (None, "MARCADOR_RONDAS_JSON_INVALIDO")


def marcador_despachable(body: str, head: str, job: str, writer: str, target: str,
                         registro: dict[str, str]) -> bool:
    """El cuerpo YA permitia emitir para este HEAD/JOB/escritor/verificador.

    Un `edited` solo aporta informacion cuando pasa de un marcador que NO permitia emitir
    (stale) a uno que si. Si el cuerpo anterior ya era despachable, el edit es cosmetica o
    ruido: mismo HEAD, mismo JOB, mismo escritor y verificador. Se mide sobre el evento
    (`changes.body.from`), no sobre estado del runner: el evento es el mecanismo primario.
    """
    marcador, _ = marcador_rondas(body)
    if marcador is None:
        return False
    mw = WRITER_RE.search(body)
    mv = VERIFIER_RE.search(body)
    if not (mw and mv):
        return False
    if actor_canonico(mw.group(1), registro) != writer:
        return False
    if actor_canonico(mv.group(1), registro) != target:
        return False
    if sorted(set(JOB_RE.findall(MARCADOR_RONDAS_RE.sub(" ", body)))) != [job]:
        return False
    return (str(marcador.get("head") or "").strip().lower() == head
            and str(marcador.get("job") or "").strip().lower() == job
            and actor_canonico(marcador.get("writer"), registro) == writer
            and actor_canonico(marcador.get("independent_verifier"), registro) == target)


def telemetria(state, **kw):
    kw["schema"] = "mog.pr-wake.telemetry.v1"
    kw["state"] = state
    kw["ts"] = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    print(json.dumps(kw, ensure_ascii=False))
    return kw


def pr_del_evento(event):
    pr = event.get("pull_request")
    if pr:
        return pr
    wr = event.get("workflow_run") or {}
    prs = wr.get("pull_requests") or []
    return prs[0] if prs else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--event", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", ""))
    a = ap.parse_args()

    registro = registro_identidades()
    if not registro:
        telemetria("NO_MEDIDO", cause="REGISTRO_IDENTIDADES_NO_LEGIBLE")
        return 2
    trusted = {actor_canonico(x.strip(), registro)
               for x in os.environ.get("MOG_TRUSTED_WAKE_AUTHORS", "").split(",") if x.strip()}
    trusted.discard("")
    if not trusted:
        telemetria("NO_MEDIDO", cause="TRUSTED_WAKE_AUTHORS_NO_CONFIGURADOS")
        return 2
    try:
        event = json.loads(Path(a.event).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        telemetria("NO_MEDIDO", cause="EVENT_UNREADABLE")
        return 2

    pr = pr_del_evento(event)
    if not pr or not pr.get("number"):
        telemetria("NO_MEDIDO", cause="NO_PR_IN_EVENT")
        return 2
    number = int(pr["number"])
    body = pr.get("body") or ""
    head = ((pr.get("head") or {}).get("sha") or "").lower()
    autor_login = str((pr.get("user") or {}).get("login") or "").strip().lower()
    actor_login = str((event.get("sender") or {}).get("login") or "").strip().lower()
    autores = actores_canonicos(autor_login, registro)
    actores_evento = actores_canonicos(actor_login, registro)

    mw = WRITER_RE.search(body)
    mv = VERIFIER_RE.search(body)
    # El JOB se mide en el cuerpo del contrato, fuera del marcador de rondas: el marcador se
    # valida aparte para no confundir su `job` con una segunda declaracion.
    jobs = JOB_RE.findall(MARCADOR_RONDAS_RE.sub(" ", body))
    if not (mw and mv and jobs):
        telemetria("NO_MEDIDO", cause="PR_SIN_CONTRATO_WRITER_VERIFIER_JOB", pr=number)
        return 2
    # El login de la cuenta y el actor canonico no son el mismo slug: se resuelven antes de
    # comparar asignacion, roster o marcador; el dispatch conserva el actor canonico.
    writer = actor_canonico(mw.group(1), registro)
    target = actor_canonico(mv.group(1), registro)
    if not (SLUG_RE.match(writer) and SLUG_RE.match(target)):
        telemetria("NO_MEDIDO", cause="SLUG_INVALIDO", pr=number)
        return 2

    # 1) El escritor declarado se liga al AUTOR autenticado del PR.
    if not autores:
        telemetria("NO_MEDIDO", cause="AUTOR_NO_DECLARADO", pr=number)
        return 2
    if writer not in autores:
        telemetria("REJECTED", cause="WRITER_NO_ES_AUTOR", pr=number, writer=writer,
                   author_candidates=sorted(autores), author_login=autor_login or None,
                   reaction="-1")
        return 1
    if writer == target:
        telemetria("REJECTED", cause="WRITER_IGUAL_VERIFIER", pr=number, reaction="-1")
        return 1

    # 2) El actor autenticado debe tener vinculo con el PR o con el roster.
    if not actores_evento:
        telemetria("NO_MEDIDO", cause="ACTOR_NO_AUTENTICADO", pr=number)
        return 2
    autorizados = actores_evento.intersection({writer, target} | trusted)
    if not autorizados:
        telemetria("REJECTED", cause="ACTOR_NO_AUTORIZADO", pr=number,
                   actor_candidates=sorted(actores_evento), actor_login=actor_login or None,
                   author_candidates=sorted(autores), target_actor=target,
                   reaction="-1")
        return 1
    actor = (writer if writer in autorizados else
             (target if target in autorizados else sorted(autorizados or actores_evento)[0]))
    como = "AUTOR" if actor == writer else ("VERIFIER" if actor == target else "ROSTER")

    # 3) El verificador debe seguir en el roster Y estar asignado en GitHub.
    if target not in trusted:
        telemetria("REJECTED", cause="TARGET_NO_CONFIABLE", pr=number, target_actor=target, reaction="-1")
        return 1
    asignados_pr = asignados(pr, registro)
    if target not in asignados_pr:
        telemetria("REJECTED", cause="VERIFIER_NO_ASIGNADO", pr=number, target_actor=target,
                   asignados=sorted(asignados_pr), reaction="-1")
        return 1

    # 4) JOB unico y coherente con el marcador canonico del mismo HEAD.
    distintos = sorted(set(jobs))
    if len(distintos) > 1:
        telemetria("REJECTED", cause="JOB_AMBIGUO", pr=number, jobs=distintos, reaction="-1")
        return 1
    job = distintos[0]
    marcador, causa_marcador = marcador_rondas(body)
    if marcador is None:
        estado = "REJECTED" if causa_marcador == "MARCADOR_RONDAS_NO_UNICO" else "NO_MEDIDO"
        extra = {"reaction": "-1"} if estado == "REJECTED" else {}
        telemetria(estado, cause=causa_marcador, pr=number, **extra)
        return 1 if estado == "REJECTED" else 2
    job_marcador = str(marcador.get("job") or "").strip().lower()
    if not JOB_ID_RE.match(job_marcador):
        telemetria("NO_MEDIDO", cause="MARCADOR_SIN_JOB", pr=number)
        return 2
    if job != job_marcador:
        telemetria("REJECTED", cause="JOB_NO_DECLARADO_EN_MARCADOR", pr=number, job=job,
                   job_marcador=job_marcador, reaction="-1")
        return 1
    if str(marcador.get("head") or "").strip().lower() != head:
        telemetria("REJECTED", cause="MARCADOR_HEAD_DIVERGENTE", pr=number,
                   head_marcador=str(marcador.get("head") or "")[:40], head=head[:40], reaction="-1")
        return 1
    if actor_canonico(marcador.get("writer"), registro) != writer:
        telemetria("REJECTED", cause="MARCADOR_WRITER_DIVERGENTE", pr=number, writer=writer,
                   reaction="-1")
        return 1
    if actor_canonico(marcador.get("independent_verifier"), registro) != target:
        telemetria("REJECTED", cause="MARCADOR_VERIFIER_DIVERGENTE", pr=number,
                   target_actor=target, reaction="-1")
        return 1

    # REACTIVACION (P2 review 4574275527 y 4574373867): un `edited` solo despierta cuando el
    # cuerpo pasa de NO despachable a despachable para este HEAD. Un segundo edit que conserva
    # el marcador exacto no emite: el dedupe se mide en el propio evento, no en estado local
    # del runner (que cada run pierde) ni en el state-file opcional del receptor.
    if str(event.get("action") or "") == "edited":
        cambios = event.get("changes") if isinstance(event.get("changes"), dict) else {}
        cuerpo_previo = cambios.get("body") if isinstance(cambios.get("body"), dict) else {}
        if marcador_despachable(str(cuerpo_previo.get("from") or ""), head, job, writer,
                                target, registro):
            telemetria("SKIP", cause="EDITED_SIN_TRANSICION", pr=number, head=head[:12],
                       idempotency_key="pr-wake:%s#%d:%s" % (a.repo, number, head[:12]))
            return 1

    # SEDE (P2 review 4574479159): la clave PR+HEAD se consume de forma atomica ANTES de
    # emitir. Ni el estado local del runner ni el state-file opcional del receptor sostienen el
    # dedupe: crear el ref es un CAS del servidor (201 gana, 422 ya existe) y sobrevive a
    # reinicios y runs simultaneos. La configuracion se mide ANTES de consumir para no quemar la
    # clave por un fallo de configuracion.
    cfg_entrega, causa_entrega = sede_wake.config_entrega()
    if cfg_entrega is None:
        telemetria("NO_MEDIDO", cause=causa_entrega, pr=number)
        return 2
    cfg_sede, causa_sede = sede_wake.config_sede()
    if cfg_sede is None:
        telemetria("NO_MEDIDO", cause=causa_sede, pr=number)
        return 2
    head12 = head[:12]
    clave = sede_wake.clave_sede(a.repo, number, head12)
    estado_sede, detalle_sede = sede_wake.consumir(a.repo, number, head12, cfg_sede)
    if estado_sede == "YA_CONSUMIDA":
        telemetria("SKIP", cause="CLAVE_YA_CONSUMIDA", pr=number, head=head12,
                   idempotency_key=clave, sede_ref=detalle_sede.get("sede_ref"))
        return 1
    if estado_sede != "CONSUMIDA":
        telemetria("NO_MEDIDO", cause=detalle_sede.get("cause", "SEDE_NO_CONSUMIBLE"),
                   pr=number, sede_ref=detalle_sede.get("sede_ref"),
                   status=detalle_sede.get("status"))
        return 2

    delivery = str(a.run_id or event.get("delivery") or ("%s#%d:%s" % (a.repo, number, head[:8])))
    dispatch = {
        "schema": "mog.github-wake.v1",
        "request": "WAKE",
        "job_id": job,
        "correlation": "%s#%d" % (a.repo, number),
        "target_actor": target,
        "writer": writer,
        "head": head,
        "expected_version": number,
        "reason": event.get("action") or (event.get("workflow_run") or {}).get("name") or "pr-event",
        # Clave estable por PR+HEAD: synchronize repetido o rerun del mismo HEAD no duplican.
        "idempotency_key": clave,
    }
    codigo, medida, sobre = envolver_dispatch(dispatch)
    if codigo != 0:
        sede_wake.liberar(a.repo, number, head12, cfg_sede)
        telemetria(medida["state"], pr=number, cause=medida["cause"], sede="liberada",
                   claves_payload=medida["claves"], limite_payload=medida["limite"])
        return codigo
    estado_entrega, detalle_entrega = sede_wake.entregar(a.repo, sobre, cfg_entrega)
    if estado_entrega != "OK":
        if estado_entrega == "RECHAZADA":
            causa_entrega = "ENTREGA_RECHAZADA_%s" % detalle_entrega.get("status")
        elif estado_entrega == "INDETERMINADA":
            causa_entrega = "ENTREGA_INDETERMINADA_%s" % detalle_entrega.get("status")
        else:
            causa_entrega = detalle_entrega.get("cause") or "ENTREGA_NO_CONSUMIBLE"
        liberada = bool(detalle_entrega.get("liberar")) and sede_wake.liberar(
            a.repo, number, head12, cfg_sede)
        telemetria("NO_MEDIDO", cause=causa_entrega, pr=number, head=head12,
                   idempotency_key=clave, sede="liberada" if liberada else "retenida",
                   status_entrega=detalle_entrega.get("status"))
        return 2
    sede_wake.escribe_privado(
        "pr-wake-dispatch.json", json.dumps(sobre, ensure_ascii=False).encode("utf-8"))
    telemetria("DISPATCH_OK", pr=number, target_actor=target, writer=writer, job=job,
               author=writer, author_candidates=sorted(autores), actor=actor,
               actor_candidates=sorted(actores_evento), author_login=autor_login or None,
               actor_login=actor_login or None, autorizacion=como, delivery_id=delivery,
               head=head12, reaction="eyes", sede="consumida",
               sede_ref=detalle_sede.get("sede_ref"), entrega=detalle_entrega.get("entrega"),
               claves_payload=medida["claves"], limite_payload=medida["limite"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
