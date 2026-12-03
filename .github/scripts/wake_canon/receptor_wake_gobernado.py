#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""receptor_wake_gobernado.py - ultima milla del wake por evento: recibe `mog-pr-wake` y despierta al vehiculo.

El emisor (`pr_wake_governance.py`) compone el `repository_dispatch` y no tenia consumidor en repo.
Este instrumento es el consumidor: revalida el mismo contrato (esquema, peticion, JOB, correlacion,
writer != destino, roster confiable) y, solo si el actor de ESTE runner es el destino declarado,
ejecuta el tick del vehiculo (preflight Nivel 0: sin delta no se lanza LLM). No abre sesiones, no
firma, no aprueba y no inventa destinos: sin raiz de vehiculo declarada responde NO_MEDIDO.

Estados: DESPERTADO (tick rc 0 con contrato `mog.m1.tick_preflight.v2`), DESPERTADO_SIN_CONTRATO
(tick rc 0 sin contrato: defecto visible), VEHICULO_ROTO (tick rc != 0), TICK_TIMEOUT, SKIP (el
destino es otro actor o ya se proceso), REJECTED (contrato violado) y NO_MEDIDO (dato ausente).

IDENTIDAD (P2 review 4574347639): el roster de la variable de repo y el actor de ESTE runner se
resuelven al actor canonico con la MISMA funcion que usa el emisor (`identidades_wake.py` contra
`execution-surfaces.active.json`). Sin esa resolucion, un roster con `qoderai[bot]`/`qoderai`
rechazaba el destino canonico `ingenieria-qoder` con TARGET_NO_CONFIABLE. Sin registro legible
el recibo es NO_MEDIDO: nunca se acepta a ciegas.

Uso: receptor_wake_gobernado.py --event EV --repo OWNER/REPO [--trusted-csv CSV] [--actor-slug S]
     [--vehicle-root DIR] [--state-file F] [--timeout N] [--receipt-out F]
Salida: una linea JSON `mog.wake.receipt.v1`. Exit 0 = DESPERTADO/SKIP; 1 = REJECTED o vehiculo
roto; 2 = NO_MEDIDO. Solo biblioteca estandar."""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True

# Resolucion cuenta GitHub -> actor COMPARTIDA con el emisor (una sola copia en
# `identidades_wake.py`): el dispatch llega con el actor canonico y el roster de la variable de
# repo puede venir como login de la app. Normalizar solo un lado cierra TARGET_NO_CONFIABLE
# (P2 review 4574347639).
_DIRECTORIO = Path(__file__).resolve().parent
if str(_DIRECTORIO) not in sys.path:
    sys.path.insert(0, str(_DIRECTORIO))
from identidades_wake import actor_canonico, registro_identidades  # noqa: E402
import sede_wake  # noqa: E402

ESQUEMA = "mog.github-wake.v1"
ESQUEMA_TICK = "mog.m1.tick_preflight.v2"
JOB_ID_RE = re.compile(r"^j[0-9a-f]{12}$")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
HEAD_RE = re.compile(r"^[0-9a-f]{40}$")
CORRELACION_RE = re.compile(r"^(?P<repo>[^#\s]+)#(?P<num>[0-9]+)$")
REQUERIDOS = ("job_id", "correlation", "target_actor", "writer", "head", "idempotency_key")


def recibo(state: str, cause: str, **kw) -> dict:
    """Recibo de una linea: lo que el run deja medido, sin adornos."""
    data = {"schema": "mog.wake.receipt.v1", "state": state, "cause": cause,
            "ts": time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())}
    data.update(kw)
    return data


def _roster(texto: str, registro: dict[str, str]) -> set[str]:
    """Roster de la variable de repo resuelto a actores canonicos, igual que el emisor."""
    return {s for s in (actor_canonico(x, registro) for x in (texto or "").split(",") if x.strip())
            if s}


def _ultimo_contrato_tick(texto: str) -> dict | None:
    """Ultimo objeto JSON del tick que declare el contrato esperado (no el primero que parsee)."""
    decoder = json.JSONDecoder()
    for inicio in reversed([i for i, ch in enumerate(texto or "") if ch == "{"]):
        try:
            objeto, _ = decoder.raw_decode(texto[inicio:])
        except ValueError:
            continue
        if isinstance(objeto, dict) and objeto.get("schema") == ESQUEMA_TICK:
            return objeto
    return None


def _tick_vehiculo(root: Path, timeout: int) -> tuple[str, int, str, str]:
    """Ejecuta el tick del contenedor. `timeout`/`rc`/stdout/stderr, sin interpretar."""
    comando = [sys.executable, "-B", str(root / "bin" / "tick_qoder.py")]
    entorno = dict(os.environ, MOG_QODER_HUB_C_ROOT=str(root))
    try:
        p = subprocess.run(comando, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, cwd=str(root), env=entorno)
    except subprocess.TimeoutExpired:
        return "timeout", -1, "", ""
    except OSError as exc:
        return "oserror", -1, "", str(exc)
    return "ok", p.returncode, p.stdout or "", p.stderr or ""


def _cola(texto: str, tope: int = 300) -> str:
    return " ".join((texto or "").split())[-tope:]


def evaluar(evento, repo: str, trusted: str, actor_slug: str, vehicle_root: str,
            state_file: str = "", timeout: int = 240,
            tick=_tick_vehiculo) -> tuple[int, dict]:
    """Contrato del receptor. Devuelve (exit, recibo). Sin efectos si no es este actor."""
    if not isinstance(evento, dict):
        return 2, recibo("NO_MEDIDO", "EVENT_UNREADABLE")
    accion = str(evento.get("action") or "mog-pr-wake")
    if accion != "mog-pr-wake":
        return 1, recibo("REJECTED", "EVENTO_NO_WAKE", accion=accion)
    payload = evento.get("client_payload")
    if not isinstance(payload, dict):
        return 2, recibo("NO_MEDIDO", "PAYLOAD_AUSENTE")
    # El emisor anida el contrato bajo `wake` para no pasar del tope de 10 propiedades raiz
    # de GitHub; un payload plano (forma vieja) no se acepta a medias: se mide y se rechaza.
    contrato = payload.get("wake")
    if not isinstance(contrato, dict):
        return 2, recibo("NO_MEDIDO", "PAYLOAD_SIN_CAPA_WAKE", claves=sorted(payload))
    payload = contrato
    if payload.get("schema") != ESQUEMA:
        return 1, recibo("REJECTED", "SCHEMA_NO_SOPORTADO", payload_schema=str(payload.get("schema") or ""))
    if payload.get("request") != "WAKE":
        return 1, recibo("REJECTED", "REQUEST_NO_WAKE", request=str(payload.get("request") or ""))
    faltan = [k for k in REQUERIDOS if not str(payload.get(k) or "").strip()]
    if faltan:
        return 2, recibo("NO_MEDIDO", "PAYLOAD_INCOMPLETO", faltan=faltan)
    job = str(payload["job_id"]).strip().lower()
    if not JOB_ID_RE.match(job):
        return 1, recibo("REJECTED", "JOB_ID_INVALIDO", job_id=job)
    correlacion = str(payload["correlation"]).strip()
    m = CORRELACION_RE.match(correlacion)
    if not m or m.group("repo").lower() != repo.lower():
        return 1, recibo("REJECTED", "CORRELACION_AJENA", correlation=correlacion, repo=repo)
    pr = int(m.group("num"))
    version = payload.get("expected_version")
    if version is not None and str(version) != str(pr):
        return 1, recibo("REJECTED", "VERSION_DIVERGENTE", expected_version=version, pr=pr)
    writer = str(payload["writer"]).strip().lower()
    target = str(payload["target_actor"]).strip().lower()
    if not (SLUG_RE.match(writer) and SLUG_RE.match(target)):
        return 1, recibo("REJECTED", "SLUG_INVALIDO", writer=writer, target_actor=target)
    head = str(payload["head"]).strip().lower()
    if not HEAD_RE.match(head):
        return 1, recibo("REJECTED", "HEAD_INVALIDO", head=head)
    clave = str(payload["idempotency_key"]).strip()
    registro = registro_identidades()
    if not registro:
        return 2, recibo("NO_MEDIDO", "REGISTRO_IDENTIDADES_NO_LEGIBLE")
    # La misma resolucion que el emisor, en las DOS puntas: el contrato viaja con el actor
    # canonico y la variable de repo (roster y actor del runner) puede traer el login de la app.
    writer = actor_canonico(writer, registro)
    target = actor_canonico(target, registro)
    actor = actor_canonico(actor_slug, registro)
    comun = dict(repo=repo, pr=pr, correlation=correlacion, job_id=job, writer=writer,
                 target_actor=target, head=head, idempotency_key=clave)
    roster = _roster(trusted, registro)
    if not roster:
        return 2, recibo("NO_MEDIDO", "TRUSTED_NO_CONFIGURADOS", **comun)
    if writer == target:
        return 1, recibo("REJECTED", "WRITER_IGUAL_VERIFIER", **comun)
    if target not in roster:
        return 1, recibo("REJECTED", "TARGET_NO_CONFIABLE", **comun)
    if not actor:
        return 2, recibo("NO_MEDIDO", "ACTOR_DEL_RUNNER_NO_DECLARADO", **comun)
    if actor != target:
        return 0, recibo("SKIP", "OTRO_ACTOR", actor_slug=actor, **comun)
    raiz_texto = (vehicle_root or "").strip()
    if not raiz_texto:
        return 2, recibo("NO_MEDIDO", "VEHICULO_NO_DECLARADO", actor_slug=actor, **comun)
    raiz = Path(raiz_texto)
    if not raiz.is_dir():
        return 2, recibo("NO_MEDIDO", "VEHICULO_NO_ENCONTRADO", actor_slug=actor,
                         vehicle_root=str(raiz), **comun)
    if not (raiz / "bin" / "tick_qoder.py").is_file():
        return 2, recibo("NO_MEDIDO", "TICK_AUSENTE", actor_slug=actor,
                         vehicle_root=str(raiz), **comun)
    if state_file and _ya_procesada(state_file, clave):
        return 0, recibo("SKIP", "DUPLICADO", actor_slug=actor, vehicle_root=str(raiz), **comun)

    inicio = time.time()
    modo, rc, salida, error = tick(raiz, timeout)
    segundos = round(time.time() - inicio, 2)
    detalle = dict(actor_slug=actor, vehicle_root=str(raiz), tick_rc=rc, tick_segundos=segundos)
    if modo == "timeout":
        return 1, recibo("TICK_TIMEOUT", "TICK_EXCEDE_TOPE", timeout_s=timeout, **detalle, **comun)
    if modo != "ok":
        return 1, recibo("VEHICULO_ROTO", "TICK_NO_EJECUTABLE", stderr=_cola(error), **detalle, **comun)
    if rc != 0:
        return 1, recibo("VEHICULO_ROTO", "TICK_FALLO", stderr=_cola(error), **detalle, **comun)
    contrato = _ultimo_contrato_tick(salida)
    if contrato is None:
        return 1, recibo("DESPERTADO_SIN_CONTRATO", "TICK_SIN_CONTRATO", stdout=_cola(salida),
                         **detalle, **comun)
    salud = contrato.get("vehiculo_integro")
    detalle["tick_schema"] = contrato["schema"]
    if not isinstance(salud, bool):
        return 2, recibo("NO_MEDIDO", "TICK_SALUD_NO_MEDIDA", **detalle, **comun)
    if not salud:
        return 1, recibo("VEHICULO_ROTO", "TICK_VEHICULO_NO_INTEGRO",
                         vehiculo_integro=False, **detalle, **comun)
    filtro = contrato.get("filtro_coste_nivel_0")
    if filtro is None:
        filtro = {}
    if not isinstance(filtro, dict):
        return 2, recibo("NO_MEDIDO", "TICK_FILTRO_INVALIDO", **detalle, **comun)
    tick_medido = dict(detalle, vehiculo_integro=True,
                       has_delta=filtro.get("has_delta"),
                       action_required=filtro.get("action_required"))
    if state_file:
        _anota_procesada(state_file, clave)
    return 0, recibo("DESPERTADO", "TICK_OK", **tick_medido, **comun)


def _ya_procesada(ruta: str, clave: str) -> bool:
    try:
        return clave in Path(ruta).read_text(encoding="utf-8").splitlines()
    except OSError:
        return False


def _anota_procesada(ruta: str, clave: str) -> None:
    try:
        p = Path(ruta)
        p.parent.mkdir(parents=True, exist_ok=True)
        # Ledger con permisos minimos: 0600 explicito, no el 0644 del umask por defecto.
        descriptor = sede_wake.abre_privado(p, os.O_CREAT | os.O_WRONLY | os.O_APPEND)
        try:
            sede_wake.escribe_todo(descriptor, (clave + "\n").encode("utf-8"))
        finally:
            os.close(descriptor)
    except OSError:
        pass  # el dedupe es una comodidad, no el contrato: no se convierte en verde ni en rojo


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Receptor del wake por evento: valida mog-pr-wake y despierta al vehiculo.")
    ap.add_argument("--event", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--trusted-csv", default=os.environ.get("MOG_TRUSTED_WAKE_AUTHORS", ""))
    ap.add_argument("--actor-slug", default=os.environ.get("MOG_WAKE_ACTOR", ""))
    ap.add_argument("--vehicle-root", default=os.environ.get("MOG_VEHICLE_ROOT", ""))
    ap.add_argument("--state-file", default=os.environ.get("MOG_WAKE_STATE_FILE", ""))
    ap.add_argument("--timeout", type=int, default=240)
    ap.add_argument("--receipt-out")
    a = ap.parse_args(argv)

    try:
        evento = json.loads(Path(a.event).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        evento = None
    codigo, dato = evaluar(evento, a.repo, a.trusted_csv, a.actor_slug, a.vehicle_root,
                           state_file=a.state_file, timeout=a.timeout)
    linea = json.dumps(dato, ensure_ascii=False)
    print(linea)
    if a.receipt_out:
        sede_wake.escribe_privado(
            a.receipt_out, (json.dumps(dato, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
