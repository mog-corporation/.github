#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""identidades_wake.py - resolucion canonica cuenta GitHub -> actor, compartida por emisor y receptor.

El login de GitHub y el actor canonico no son el mismo slug: `qoderai[bot]` (app `qoderai`) es
la cuenta y `ingenieria-qoder` es el actor (AGENTS.md). Si cada punta del wake normaliza a su
manera, el emisor emite `target_actor: ingenieria-qoder` y el receptor compara contra un roster
crudo con `qoderai[bot]` y cierra TARGET_NO_CONFIABLE: el wake no llega nunca (P2 review
4574347639). Esta es la unica resolucion: el mapa sale del registro canonico versionado
`execution-surfaces.active.json` (`identity_evidence.login` y `identity_evidence.app_slug` ->
`actor_id`), no de una tabla horneada.

Un login que no figura en el registro conserva su slug (no se inventa identidad). Sin registro
legible el mapa queda vacio: el emisor cierra NO_MEDIDO y el receptor no puede resolver el
destino, asi que falla cerrado. Ninguno de los dos inventa un verde.

Uso: `from identidades_wake import actor_canonico, registro_identidades`. Solo biblioteca
estandar.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
BOT_RE = re.compile(r"\[bot\]$")
REGISTRO_IDENTIDADES = Path(__file__).with_name("execution-surfaces.active.json")


def slug_github(login) -> str:
    """Login de GitHub -> slug canonico: minusculas y sin el sufijo `[bot]`."""
    texto = str(login or "").strip().lower()
    texto = BOT_RE.sub("", texto)
    return texto if SLUG_RE.match(texto) else ""


def registro_identidades() -> dict[str, str | tuple[str, ...]]:
    """login/app GitHub (slug) -> actor o actores, desde el registro canonico de superficies.

    Es el mismo registro generado que usan los gates de superficies (`actor_id` +
    `identity_evidence.login`/`app_slug`): el vinculo cuenta GitHub -> actor no se hornea aqui.
    """
    try:
        datos = json.loads(REGISTRO_IDENTIDADES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    grupos: dict[str, set[str]] = {}
    for superficie in datos.get("surface_candidates") or []:
        if not isinstance(superficie, dict):
            continue
        actor = str(superficie.get("actor_id") or "").strip().lower()
        identidad = superficie.get("identity_evidence") or {}
        if not actor or not isinstance(identidad, dict):
            continue
        for clave in ("login", "app_slug"):
            slug = slug_github(identidad.get(clave))
            if slug:
                grupos.setdefault(slug, set()).add(actor)
    # Una cuenta de servicio suele resolver a un solo actor. Una cuenta compartida puede
    # representar varios actores, pero solo si cada vinculo aparece expresamente en el
    # registro gobernado; conservarlos todos evita que el orden del JSON conceda identidad.
    return {slug: (next(iter(actores)) if len(actores) == 1 else tuple(sorted(actores)))
            for slug, actores in grupos.items()}


def actores_canonicos(login, registro=None) -> frozenset[str]:
    """Actores vinculados expresamente a un login; sin vinculo conserva solo su slug.

    Una cuenta compartida no se convierte en comodin: el conjunto procede exclusivamente de
    filas firmadas/gobernadas del registro. Valores escalares se aceptan por compatibilidad con
    los dobles de banco y con registros anteriores.
    """
    base = slug_github(login)
    if not base:
        return frozenset()
    mapa = registro if registro is not None else registro_identidades()
    valor = mapa.get(base)
    if valor is None:
        return frozenset((base,))
    if isinstance(valor, str):
        candidatos = (valor,)
    elif isinstance(valor, (list, tuple, set, frozenset)):
        candidatos = valor
    else:
        return frozenset()
    return frozenset(actor for actor in (slug_github(x) for x in candidatos) if actor)


def actor_canonico(login, registro=None) -> str:
    """Resuelve solo vinculos univocos; una cuenta compartida permanece como login."""
    actores = actores_canonicos(login, registro)
    return next(iter(actores)) if len(actores) == 1 else slug_github(login)
