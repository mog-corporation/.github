#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Banco ROJO/VERDE de paridad e integridad de la copia canonica local wake_canon."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

WAKE_DIR = Path(__file__).resolve().parent
MANIFEST_NAME = "wake-canon.manifest.json"
REQUIRED_FILES = (
    "pr_wake_governance.py",
    "receptor_wake_gobernado.py",
    "identidades_wake.py",
    "sede_wake.py",
    "execution-surfaces.active.json",
)


def verifica_paridad(base_dir: Path) -> list[str]:
    errores: list[str] = []
    manifest_path = base_dir / MANIFEST_NAME
    if not manifest_path.is_file():
        return [f"MANIFIESTO_AUSENTE:{manifest_path}"]
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    files_spec = manifest.get("files") or {}
    if set(files_spec.keys()) != set(REQUIRED_FILES):
        errores.append(f"CONJUNTO_ARCHIVOS_DISTINTO:{sorted(files_spec.keys())}")
    for fname in REQUIRED_FILES:
        fpath = base_dir / fname
        if not fpath.is_file():
            errores.append(f"ARCHIVO_AUSENTE:{fname}")
            continue
        raw = fpath.read_bytes()
        spec = files_spec.get(fname) or {}
        if len(raw) != spec.get("bytes"):
            errores.append(f"BYTES_DISTINTOS:{fname}:esperado={spec.get('bytes')}:actual={len(raw)}")
        sha = hashlib.sha256(raw).hexdigest()
        if sha != spec.get("sha256"):
            errores.append(f"SHA256_DISTINTO:{fname}:esperado={spec.get('sha256')}:actual={sha}")
    return errores


def verifica_importacion(base_dir: Path) -> subprocess.CompletedProcess[str]:
    code = (
        "import sys; sys.path.insert(0, sys.argv[1]); "
        "import pr_wake_governance as pw, receptor_wake_gobernado as rw; "
        "reg = pw.registro_identidades(); "
        "assert reg, 'registro vacio'; "
        "print('IMPORT_OK', len(reg))"
    )
    return subprocess.run(
        [sys.executable, "-I", "-B", "-c", code, str(base_dir)],
        capture_output=True,
        text=True,
        check=False,
    )


def verifica_workflow_texto(texto: str, ruta_script: str) -> list[str]:
    errores: list[str] = []
    if "repository: mog-corporation/mog-universe" in texto:
        errores.append("PROHIBIDO_CHECKOUT_CROSS_REPO_MOG_UNIVERSE")
    if "_mog_universe_canon" in texto:
        errores.append("PROHIBIDO_DIR_TEMP_MOG_UNIVERSE_CANON")
    if ruta_script not in texto:
        errores.append(f"AUSENTE_RUTA_LOCAL:{ruta_script}")
    return errores


def verifica_workflows(workflows_dir: Path) -> list[str]:
    errores: list[str] = []
    targets = (
        ("pr-wake-por-evento-mog.yml", ".github/scripts/wake_canon/pr_wake_governance.py"),
        ("wake-receptor-mog.yml", ".github/scripts/wake_canon/receptor_wake_gobernado.py"),
    )
    for wf_name, script_rel in targets:
        wf_path = workflows_dir / wf_name
        if not wf_path.is_file():
            errores.append(f"WORKFLOW_AUSENTE:{wf_name}")
            continue
        txt = wf_path.read_text(encoding="utf-8")
        for err in verifica_workflow_texto(txt, script_rel):
            errores.append(f"{wf_name}:{err}")
    return errores


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--solo-paridad", action="store_true")
    args = parser.parse_args()

    # P1: paridad exacta de los 5 ficheros canonicos contra wake-canon.manifest.json
    err_p1 = verifica_paridad(WAKE_DIR)
    if err_p1:
        print("FAIL P1:", err_p1, file=sys.stderr)
        return 1
    if args.solo_paridad:
        print("PASS P1 solo-paridad (5/5 ficheros SHA-256 exacto)")
        return 0

    # P2: importacion aislada limpia y resolucion de execution-surfaces.active.json
    res_p2 = verifica_importacion(WAKE_DIR)
    if res_p2.returncode != 0:
        print("FAIL P2:", res_p2.stdout, res_p2.stderr, file=sys.stderr)
        return 1

    # P3: workflows libres de checkout privado cross-repo y apuntando a wake_canon/
    workflows_dir = WAKE_DIR.parents[1] / "workflows"
    err_p3 = verifica_workflows(workflows_dir)
    if err_p3:
        print("FAIL P3:", err_p3, file=sys.stderr)
        return 1

    # N1..N3 en copia temporal aislada
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        for fname in (*REQUIRED_FILES, MANIFEST_NAME):
            shutil.copy2(WAKE_DIR / fname, tmp_dir / fname)

        # N1: mutar 1 byte de identidades_wake.py debe romper paridad
        id_path = tmp_dir / "identidades_wake.py"
        id_path.write_bytes(id_path.read_bytes() + b"\n")
        err_n1 = verifica_paridad(tmp_dir)
        if not err_n1:
            print("FAIL N1: mutacion de 1 byte no detectada", file=sys.stderr)
            return 1

        # N2: eliminar identidades_wake.py debe provocar ModuleNotFoundError
        id_path.unlink()
        res_n2 = verifica_importacion(tmp_dir)
        if res_n2.returncode == 0 or "identidades_wake" not in (res_n2.stderr + res_n2.stdout):
            print("FAIL N2: falta ModuleNotFoundError esperado", res_n2.stderr, file=sys.stderr)
            return 1

        # N3: detectar reintroduccion de checkout privado cross-repo
        mut_yaml = (workflows_dir / "pr-wake-por-evento-mog.yml").read_text(encoding="utf-8") + (
            "\n      - uses: actions/checkout@x\n        with:\n"
            "          repository: mog-corporation/mog-universe\n"
        )
        err_n3 = verifica_workflow_texto(mut_yaml, ".github/scripts/wake_canon/pr_wake_governance.py")
        if "PROHIBIDO_CHECKOUT_CROSS_REPO_MOG_UNIVERSE" not in err_n3:
            print("FAIL N3: mutante cross-repo no detectado", file=sys.stderr)
            return 1

    print("PASS banco_wake_canon_local: P1..P3 + N1..N3 (6/6 controles)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
