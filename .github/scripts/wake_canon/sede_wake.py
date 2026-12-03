#!/usr/bin/env python3
"""sede_wake.py - sede atomica de dedupe por PR+HEAD y entrega del `repository_dispatch`.

SEDE GOBERNADA (P2 review 4574479159): `POST /dispatches` no tiene clave de idempotencia y el
emisor no puede depender del state-file opcional del receptor (ni de estado local del runner,
que cada run pierde). La sede canonica es un REF Git: `POST /git/refs` es atomico en el
servidor (201 la primera vez; 422 "Reference already exists" las siguientes), asi que la clave
PR+HEAD se consume UNA sola vez aunque varios runs, reinicios o eventos simultaneos lleguen a
la vez. El ref vive en `refs/tags/mog-wake-ledger/pr-<n>-<head12>` y apunta a un commit ya
presente de la rama base (`MOG_WAKE_SEDE_SHA`): no mueve historia ni aporta cambios de
contenido, y los `on: push` del repo filtran por `branches: main` o por paths. Crece a lo sumo
un tag por HEAD observado; NO se borra al emitir, porque borrarlo devolveria la clave y
reabriria la duplicacion que esta sede cierra (solo se libera ante un 4xx de entrega probado).

FAIL-CLOSED: sin backend declarado, token, sha valido o respuesta reconocible NO se emite. Si la
entrega se rechaza de forma PROBADA (4xx) se libera la sede para permitir el reintento; si es
ambigua (5xx, red o cuerpo truncado) se conserva y se reporta: mejor un wake perdido y visible
que un consumo duplicado. Un DELETE solo confirma liberacion con 204 (borrado) o 404 (ausencia
comprobada); un 422 Validation Failed deja la sede RETENIDA (no se declara liberada).

PERMISOS: todo fichero del ledger (sede, entregas, dispatch y estado/recibo del receptor) se
crea con permisos privados explicitos: 0600+fchmod en POSIX y DACL exclusiva del SID propietario
en Windows; la escritura del dispatch es atomica (temporal en el mismo directorio +
`os.replace`). CodeQL HIGH "overly permissive file permissions" en las creaciones 0644 queda
cerrado por la clase, no por linea.

Backends por entorno:
  MOG_WAKE_SEDE=ref              sede real por ref Git (produccion)
  MOG_WAKE_SEDE=archivo:<dir>    doble local atomico (O_CREAT|O_EXCL) para el banco
  MOG_WAKE_ENTREGA=api           POST /repos/{repo}/dispatches real
  MOG_WAKE_ENTREGA=archivo:<f>   doble local (append) para el banco
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
from http.client import HTTPException, IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from pathlib import Path

RE_HEAD12 = re.compile(r"^[0-9a-f]{12}$")
RE_SHA40 = re.compile(r"^[0-9a-f]{40}$")
PREFIJO_SEDE = "refs/tags/mog-wake-ledger/"
# Permisos MINIMOS explicitos para todo fichero del ledger (sede, entregas, dispatch, estado y
# recibo del receptor): solo el usuario del runner. El modo se fija al crear (0600) y se
# reafirma con fchmod para no depender del umask (CodeQL: overly permissive file permissions).
MODO_LEDGER = 0o600
TIMEOUT_ACL_SEGUNDOS = 15


def _decodifica_oem(datos: bytes | None) -> str:
    """Decodifica la salida de utilidades Windows sin depender de la pagina de codigos."""
    try:
        return (datos or b"").decode("oem", errors="replace")
    except LookupError:
        return (datos or b"").decode("utf-8", errors="replace")


def _ejecuta_windows(argumentos: list[str], *, entorno=None) -> str:
    try:
        resultado = subprocess.run(argumentos, capture_output=True, check=False, env=entorno,
                                   timeout=TIMEOUT_ACL_SEGUNDOS)
    except subprocess.TimeoutExpired as error:
        raise OSError("ACL_NO_VERIFICADA: tiempo agotado en %s" % argumentos[0]) from error
    if resultado.returncode != 0:
        raise OSError("ACL_NO_APLICADA: %s devolvio %d" %
                      (argumentos[0], resultado.returncode))
    return _decodifica_oem(resultado.stdout).strip()


def _identidad_windows() -> tuple[str, str]:
    """Nombre calificado y SID del usuario efectivo; un nombre sin dominio no autentica."""
    salida = _ejecuta_windows(["whoami", "/user", "/fo", "csv", "/nh"])
    primera = salida.splitlines()[0].strip() if salida else ""
    coincidencia = re.fullmatch(r'"([^"]+)","(S-1-\d+(?:-\d+)+)"', primera)
    if not coincidencia:
        raise OSError("ACL_NO_APLICADA: identidad actual no legible")
    return coincidencia.group(1), coincidencia.group(2)


def _propietario_sid_windows(ruta: Path) -> str:
    tipo = "Directory" if ruta.is_dir() else "File"
    guion = ("[System.IO.%s]::GetAccessControl($env:MOG_WAKE_ACL_PATH)" % tipo
             + ".GetOwner([System.Security.Principal.SecurityIdentifier]).Value")
    entorno = dict(os.environ)
    entorno["MOG_WAKE_ACL_PATH"] = str(ruta)
    salida = _ejecuta_windows(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", guion],
        entorno=entorno)
    if not re.fullmatch(r"S-1-\d+(?:-\d+)+", salida):
        raise OSError("ACL_NO_APLICADA: propietario SID no legible")
    return salida


def _icacls(ruta: Path, *argumentos: str) -> str:
    return _ejecuta_windows(["icacls", str(ruta), *argumentos])


def _principales_dacl(salida: str, ruta: Path) -> list[str]:
    principales = []
    for linea in salida.splitlines():
        resto = linea.strip()
        if resto.startswith(str(ruta)):
            resto = resto[len(str(ruta)):].strip()
        if ":(" in resto:
            principales.append(resto.split(":(", 1)[0].strip())
    return principales


def _dacl_privada_windows(ruta) -> bool:
    """Relee propietario y DACL; solo el usuario efectivo puede conservar una ACE."""
    ruta = Path(ruta)
    nombre, sid = _identidad_windows()
    if _propietario_sid_windows(ruta).casefold() != sid.casefold():
        return False
    actuales = _principales_dacl(_icacls(ruta), ruta)
    propios = {nombre.casefold(), sid.casefold()}
    return bool(actuales) and all(x.casefold() in propios for x in actuales)


def _exige_contrato_privado() -> None:
    """Valida el contrato del ledger ANTES de crear el inodo: 0644 no debe materializarse."""
    if MODO_LEDGER != 0o600:
        raise OSError("ACL_NO_APLICADA: el contrato del ledger exige 0600")


def _restringe_privado(ruta, descriptor: int) -> None:
    """Aplica y verifica el permiso privado con el mecanismo nativo de cada plataforma."""
    _exige_contrato_privado()
    if os.name != "nt":
        os.fchmod(descriptor, MODO_LEDGER)
        return
    ruta = Path(ruta)
    nombre, sid = _identidad_windows()
    if _propietario_sid_windows(ruta).casefold() != sid.casefold():
        raise OSError("ACL_PROPIETARIO_NO_COINCIDE")
    _icacls(ruta, "/reset")
    _icacls(ruta, "/inheritance:r")
    _icacls(ruta, "/grant:r", "*%s:F" % sid)
    if not _dacl_privada_windows(ruta):
        raise OSError("ACL_NO_VERIFICADA: el DACL no es solo del propietario")


def abre_privado(ruta, flags: int) -> int:
    """Abre/crea un ledger privado (0600 POSIX o DACL exclusiva Windows)."""
    _exige_contrato_privado()
    descriptor = os.open(ruta, flags, MODO_LEDGER)
    try:
        _restringe_privado(ruta, descriptor)
    except (OSError, subprocess.SubprocessError):
        os.close(descriptor)
        raise
    return descriptor


def _lee(flujo) -> tuple[bytes, bool]:
    """Lee el cuerpo sin dejar escapar truncados: (datos, truncado). IncompleteRead => truncado."""
    try:
        return flujo.read(), False
    except (IncompleteRead, HTTPException, OSError):
        return b"", True


def _retira_temporal(ruta: str) -> bool:
    """Retira el temporal; si no se puede, lo reporta en stderr (no oculta el fallo)."""
    try:
        os.unlink(ruta)
        return True
    except FileNotFoundError:
        return True
    except OSError as error:
        print("aviso: no se pudo retirar el temporal del ledger %s: %s" % (ruta, error),
              file=sys.stderr)
        return False


def escribe_todo(descriptor: int, datos: bytes) -> None:
    """Escritura completa en un descriptor (os.write puede ser parcial)."""
    visto = 0
    while visto < len(datos):
        visto += os.write(descriptor, datos[visto:])


def escribe_privado(ruta, datos: bytes) -> None:
    """Escritura atomica (temporal 0600 en el mismo directorio + os.replace) del ledger."""
    _exige_contrato_privado()
    directorio = os.path.dirname(os.path.abspath(ruta)) or "."
    descriptor, temporal = tempfile.mkstemp(dir=directorio, prefix=".mog-ledger-")
    try:
        with os.fdopen(descriptor, "wb") as fichero:
            _restringe_privado(temporal, fichero.fileno())
            fichero.write(datos)
            fichero.flush()
            os.fsync(fichero.fileno())
    except OSError:
        # Fallo al escribir: se propaga el error original; el temporal se retira de forma
        # explicita y, si no se puede, queda reportado (nunca un `except: pass` ciego).
        _retira_temporal(temporal)
        raise
    os.replace(temporal, ruta)


def ref_sede(number: int, head12: str) -> str:
    """Ref unico y estable por PR+HEAD (legible y ordenable en la lista de tags)."""
    return "%spr-%d-%s" % (PREFIJO_SEDE, int(number), head12.lower())


def clave_sede(repo: str, number: int, head12: str) -> str:
    """Misma clave que viaja en el dispatch: una sola definicion de identidad."""
    return "pr-wake:%s#%d:%s" % (repo, int(number), head12.lower())


def transporte_http(method: str, url: str, cuerpo=None, token: str = "",
                    timeout: int = 20) -> tuple[int, bytes, bool]:
    """Transporte unico (sede y entrega). 0 = red/no medible; nunca lanza.

    Devuelve (estado, cuerpo, truncado). `IncompleteRead` al leer la respuesta normal o el
    cuerpo de un HTTPError se captura y se marca `truncado=True`: la entrega es INDETERMINADA
    y la sede se retiene (no se adivina el resultado)."""
    datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8") if cuerpo is not None else None
    peticion = Request(url, data=datos, method=method, headers={
        "Authorization": "Bearer " + token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "Content-Type": "application/json",
        "User-Agent": "mog-pr-wake",
    })
    try:
        with urlopen(peticion, timeout=timeout) as respuesta:
            cuerpo, truncado = _lee(respuesta)
            return respuesta.status, cuerpo, truncado
    except HTTPError as error:
        cuerpo, truncado = _lee(error)
        return error.code, cuerpo, truncado
    except (URLError, OSError, HTTPException):
        return 0, b"", True


def _api_base() -> str:
    return (os.environ.get("GITHUB_API_URL") or "https://api.github.com").rstrip("/")


def _token() -> str:
    return os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""


def config_sede() -> tuple[dict | None, str]:
    modo = os.environ.get("MOG_WAKE_SEDE") or ""
    if modo == "ref":
        token = _token()
        sha = (os.environ.get("MOG_WAKE_SEDE_SHA") or "").strip().lower()
        if not token:
            return None, "SEDE_SIN_TOKEN"
        if not RE_SHA40.match(sha):
            return None, "SEDE_SHA_INVALIDO"
        return {"modo": "ref", "token": token, "sha": sha, "api": _api_base()}, ""
    if modo.startswith("archivo:") and len(modo) > len("archivo:"):
        return {"modo": "archivo", "dir": modo[len("archivo:"):]}, ""
    return None, "SEDE_NO_DEFINIDA"


def config_entrega() -> tuple[dict | None, str]:
    modo = os.environ.get("MOG_WAKE_ENTREGA") or ""
    if modo == "api":
        token = _token()
        if not token:
            return None, "ENTREGA_SIN_TOKEN"
        return {"modo": "api", "token": token, "api": _api_base()}, ""
    if modo.startswith("archivo:") and len(modo) > len("archivo:"):
        return {"modo": "archivo", "ruta": modo[len("archivo:"):]}, ""
    return None, "ENTREGA_NO_DEFINIDA"


def _publica_asiento_local(ruta: str, datos: bytes) -> None:
    """Publica el asiento completo por creación exclusiva en el mismo directorio."""
    _exige_contrato_privado()
    descriptor, temporal = tempfile.mkstemp(dir=os.path.dirname(ruta), prefix=".mog-asiento-")
    try:
        with os.fdopen(descriptor, "wb") as fichero:
            _restringe_privado(temporal, fichero.fileno())
            fichero.write(datos)
            fichero.flush()
            os.fsync(fichero.fileno())
        os.link(temporal, ruta)
    finally:
        _retira_temporal(temporal)


def consumir(repo: str, number: int, head12: str, cfg: dict | None = None
             ) -> tuple[str, dict]:
    """Consume la clave PR+HEAD ANTES de emitir. CONSUMIDA solo la gana un pase."""
    head12 = (head12 or "").lower()
    if not RE_HEAD12.match(head12):
        return "NO_CONSUMIBLE", {"cause": "HEAD_INVALIDO"}
    if cfg is None:
        cfg, causa = config_sede()
        if cfg is None:
            return "NO_CONSUMIBLE", {"cause": causa}
    ref = ref_sede(number, head12)
    if cfg["modo"] == "archivo":
        ruta = os.path.join(cfg["dir"], "pr-%d-%s.seat" % (int(number), head12))
        datos = json.dumps({"clave": clave_sede(repo, number, head12),
                            "head": head12}).encode("utf-8")
        try:
            _publica_asiento_local(ruta, datos)
        except FileExistsError:
            try:
                completo = os.lstat(ruta).st_size == len(datos)
            except OSError:
                completo = False
            if completo:
                return "YA_CONSUMIDA", {"sede_ref": ruta}
            return "NO_CONSUMIBLE", {"cause": "SEDE_NO_CONSUMIBLE", "sede_ref": ruta}
        except OSError:
            return "NO_CONSUMIBLE", {"cause": "SEDE_NO_CONSUMIBLE", "sede_ref": ruta}
        return "CONSUMIDA", {"sede_ref": ruta}
    estado, cuerpo, truncado = transporte_http(
        "POST", cfg["api"] + "/repos/%s/git/refs" % repo,
        {"ref": ref, "sha": cfg["sha"]}, token=cfg["token"])
    if estado == 201:
        # El 201 confirma la creacion (CAS ganado); el cuerpo no decide la clasificacion.
        return "CONSUMIDA", {"sede_ref": ref}
    if estado in (409, 422) and not truncado and b"already exists" in (cuerpo or b"").lower():
        return "YA_CONSUMIDA", {"sede_ref": ref}
    return "NO_CONSUMIBLE", {"cause": "SEDE_NO_CONSUMIBLE", "sede_ref": ref,
                             "status": estado, "truncado": truncado}


def liberar(repo: str, number: int, head12: str, cfg: dict | None = None) -> bool:
    """Devuelve la sede SOLO tras un rechazo probado (4xx) para permitir el reintento."""
    head12 = (head12 or "").lower()
    if not RE_HEAD12.match(head12):
        return False
    if cfg is None:
        cfg, _ = config_sede()
        if cfg is None:
            return False
    if cfg["modo"] == "archivo":
        try:
            os.unlink(os.path.join(cfg["dir"], "pr-%d-%s.seat" % (int(number), head12)))
            return True
        except OSError:
            return False
    ref = ref_sede(number, head12)
    estado, _, _ = transporte_http("DELETE", cfg["api"] + "/repos/%s/git/refs/%s"
                                   % (repo, ref[len("refs/"):]), token=cfg["token"])
    # Solo 204 (borrado confirmado) o 404 (ausencia comprobada). El 422 es validacion fallida
    # o proteccion antispam: la sede NO se declara liberada y el fallo se propaga como retenida.
    return estado in (204, 404)


def entregar(repo: str, sobre: dict, cfg: dict | None = None) -> tuple[str, dict]:
    """Entrega el sobre ya medido (raiz <=10). OK / RECHAZADA(4xx, liberar) / INDETERMINADA."""
    if cfg is None:
        cfg, causa = config_entrega()
        if cfg is None:
            return "NO_ENTREGADA", {"cause": causa}
    if cfg["modo"] == "archivo":
        try:
            descriptor = abre_privado(cfg["ruta"], os.O_CREAT | os.O_WRONLY | os.O_APPEND)
        except OSError:
            return "NO_ENTREGADA", {"cause": "ENTREGA_ARCHIVO_NO_ESCRIBIBLE"}
        try:
            escribe_todo(descriptor, json.dumps(sobre, ensure_ascii=False).encode("utf-8") + b"\n")
        finally:
            os.close(descriptor)
        return "OK", {"entrega": "archivo:local"}
    estado, _, truncado = transporte_http("POST", cfg["api"] + "/repos/%s/dispatches" % repo,
                                          sobre, token=cfg["token"])
    if 200 <= estado < 300 and not truncado:
        return "OK", {"entrega": "api", "status": estado}
    if 200 <= estado < 300 and truncado:
        # Un 2xx con cuerpo cortado no confirma la entrega completa: indeterminada.
        return "INDETERMINADA", {"status": estado, "truncado": True, "liberar": False}
    if 400 <= estado < 500:
        return "RECHAZADA", {"status": estado, "liberar": True}
    return "INDETERMINADA", {"status": estado, "truncado": truncado, "liberar": False}
