# 12 Departamentos IA MoG, Cuentas GitHub, `COP_0001` y Orquestación (`Projects` & `Discussions`)

> **MoG CORPORATION** · **Fecha de corte:** `2026-12-25` · **JOB:** `jdd0d184ec2c5` · **Principio:** `CHANNEL_IS_NOT_AUTHORITY`  
> Total de departamentos activos: **`12`** (`DPTO_01..DPTO_11`, `DPTO_13`; `DPTO_12 = SIN_ASIGNAR_EN_CANON`) · Total de agentes en padrón: **`98`**.

## 1. Arquitectura Multi-Cuenta y `COP_0001`
- Cada identidad GitHub dispone de un medallón `512×512` R2 propio en [`profile/assets/`](./profile/assets/) y [`assets/brand/`](./assets/brand/) (serie `avatar-mog-automation-*-512-r2.png`), manteniendo intactos los emblemas `r1`.
- El carril **`COP_0001` (`ingenieria-copilot` · `Copilot 0x`)** actúa en apoyo de ingeniería (`DPTO_03`) y nunca comparte credenciales con `@mog-verificador` ni `@mortega-spec`.
- Las cuentas bot `qoderai[bot]` (`qoder-bot`) y `chatgpt-codex-connector[bot]` (`codex-bot`) mantienen `credential_group` disjuntos de los escritores humanos y de automatización.

## 2. Desglose Completo por Departamento IA

### `DPTO_01` · Presidencia, Gobierno y Estado Mayor
- **Plugin:** `mog-dpto-presidencia` · **Ámbito:** MoG CORPORATION · **Efectivos:** `5` agentes
- **Frontera de seguridad:** `READ_ONLY / GOBIERNO`
- **Misión:** Gobierno ejecutivo, Estado Mayor, coordinación de Mesas y preservación de decisiones humanas irreducibles.
- **Actores del padrón:** `admin-tesoreria-ceo`, `gestion-chat`, `gobierno-workspace`, `mesa`, `sys`

### `DPTO_02` · Arquitectura, Investigación y SOTA
- **Plugin:** `mog-dpto-arquitectura` · **Ámbito:** MoG CORPORATION · **Efectivos:** `11` agentes
- **Frontera de seguridad:** `READ_ONLY / DISEÑO`
- **Misión:** Arquitectura de contratos, gates, esquemas de datos, FinOps/costemetría, SRE, radar SOTA e IAM.
- **Actores del padrón:** `arq-contratos-gates`, `arq-datos-esquemas`, `arq-finops-costemetria`, `arq-observabilidad-sre`, `arq-radar-sota`, `arq-seguridad-iam`, `doctrina-mog`, `gepeto-arquitecto`, `gepeto-arquitecto-dc`, `maq-gepeto-arquitecto`, `radar-doctrinal`

### `DPTO_03` · Ingeniería de Software, Plataforma y Despliegue
- **Plugin:** `mog-perfil-ingenieria` · **Ámbito:** MoG CORPORATION · **Efectivos:** `33` agentes
- **Frontera de seguridad:** `WRITE_REVERSIBLE (PR)`
- **Misión:** Desarrollo, sincronización del Frente de 13 APPS, integración CI Nivel 0, CAD/BIM y Copilot IA (`COP_0001`).
- **Actores del padrón:** `claudio-ingeniero`, `claute-miguel`, `delineante-cad`, `deploy-suite`, `eco-tecnico`, `frente-apps-sync`, `gepeto-tecnico`, `gepeto-tecnico-dc`, `inge-sys`, `ingenieria-antigravity`, `ingenieria-bridge`, `ingenieria-bridge-84`, `ingenieria-bridge-86`, `ingenieria-bridge-orquestador`, `ingenieria-cloud`, `ingenieria-codex`, `ingenieria-copilot`, `ingenieria-cron`, `ingenieria-dc`, `ingenieria-eco-code`, `ingenieria-eco-code-0002`, `ingenieria-gemini`, `ingenieria-github`, `ingenieria-ingeteyco-code`, `ingenieria-maq-ejecutor`, `ingenieria-max-chat`, `ingenieria-qoder`, `ingeniero-aterrizaje`, `maq-gepeto-tecnico`, `mogbot-dc`, `mogbot-delineante`, `ops-slack-claude`, `ops-webhook`

### `DPTO_04` · Dirección Creativa, Diseño y Marketing
- **Plugin:** `mog-dpto-creativo` · **Ámbito:** MoG CORPORATION · **Efectivos:** `4` agentes
- **Frontera de seguridad:** `WRITE_REVERSIBLE (PR)`
- **Misión:** Dirección creativa subordinada al Design System El Norte, emblema único R1/R2, accesibilidad WCAG 2.2 AA y contenido.
- **Actores del padrón:** `gepeto-creativo`, `maq-gepeto-creativo`, `marketing`, `youtube-excavador`

### `DPTO_05` · Verificación Independiente, Auditoría y Calidad
- **Plugin:** `mog-dpto-verificacion` · **Ámbito:** MoG CORPORATION · **Efectivos:** `11` agentes
- **Frontera de seguridad:** `READ_ONLY (writer != verifier)`
- **Misión:** Verificación independiente de HEAD exacto, bancos ROJO/VERDE, E2E, readbacks y auditoría de bus.
- **Actores del padrón:** `bus-vigia`, `gemini-verify`, `gepeto-verificador-mog`, `ingenieria-maq-e2e`, `ingenieria-maq-medidor`, `ingenieria-maq-verificador`, `ingenieria-runner-verif`, `martillo-bus-ro`, `verificador`, `verificador-aq0001`, `verificador-independiente`

### `DPTO_06` · Operaciones, Obras, SAT y Mantenimiento
- **Plugin:** `mog-dpto-operaciones` · **Ámbito:** 01 Eco-Logics / 02 Ingeteyco · **Efectivos:** `7` agentes
- **Frontera de seguridad:** `READ_ONLY / PLANIFICACIÓN`
- **Misión:** Planificación de obras, producción, obra civil/eléctrica, SAT y mantenimiento con segregación por empresa.
- **Actores del padrón:** `claute-javi`, `claute-jose`, `claute-leo`, `claute-solana`, `claute-tony`, `planificador-obras`, `sat-mantenimiento`

### `DPTO_07` · Logística, Almacén, Compras y ERP Telematel
- **Plugin:** `mog-dpto-logistica-erp` · **Ámbito:** 01 Eco-Logics / 02 Ingeteyco · **Efectivos:** `6` agentes
- **Frontera de seguridad:** `READ_ONLY / ERP_BATCH_GOB`
- **Misión:** Logística, almacén propio estocado, compras y operativa ERP Telematel / OpenEdge sin escrituras directas no gobernadas.
- **Actores del padrón:** `compras`, `eco-erp`, `ingenieria-eco-chat`, `mogbot-erp-telematel`, `mogbot-logistica`, `openedge-batch`

### `DPTO_08` · Comercial, Ventas, Estudios y Licitaciones
- **Plugin:** `mog-dpto-comercial` · **Ámbito:** 01 Eco-Logics / 02 Ingeteyco · **Efectivos:** `3` agentes
- **Frontera de seguridad:** `READ_ONLY / PROPUESTA`
- **Misión:** Estudios, licitaciones, pliegos técnicos, ventas y atención al cliente en portal sin envío externo autónomo.
- **Actores del padrón:** `atencion-cliente-portal`, `licitaciones-pliegos`, `ventas`

### `DPTO_09` · Administración, Finanzas, Tesorería y Gestoría
- **Plugin:** `mog-dpto-administracion` · **Ámbito:** 01 Eco-Logics / 02 Ingeteyco · **Efectivos:** `7` agentes
- **Frontera de seguridad:** `READ_ONLY (SIN DINERO REAL)`
- **Misión:** Administración, facturación, tesorería analítica, ofimática y generación documental PDF sin movimientos bancarios.
- **Actores del padrón:** `claudio-gestion`, `claute-michel`, `claute-raquel`, `eco-office`, `gestor`, `mogbot-office`, `mogbot-pdf`

### `DPTO_10` · RRHH, PRL, CAE y Academia MoG
- **Plugin:** `mog-dpto-rrhh-academia` · **Ámbito:** MoG CORPORATION · **Efectivos:** `5` agentes
- **Frontera de seguridad:** `READ_ONLY / ACADEMIA`
- **Misión:** RRHH, calidad/PRL/CAE, FAQs canónicas y formación continua / evaluación curricular en la Academia MoG.
- **Actores del padrón:** `calidad-prl-cae`, `director-academia-mog`, `formador-academia`, `mogbot-faq`, `rrhh`

### `DPTO_11` · Legal, Compliance, Patrimonial e Inmobiliario
- **Plugin:** `mog-dpto-legal-patrimonial` · **Ámbito:** MoG CORPORATION / Inversiones MoG · **Efectivos:** `5` agentes
- **Frontera de seguridad:** `READ_ONLY (SIN OPERACIONES)`
- **Misión:** Legal, compliance, análisis patrimonial e inmobiliario sin ejecución de operaciones ni exposición de datos personales.
- **Actores del padrón:** `claudio-patrimonial`, `gepeto-patrimonial`, `inmobiliario-patrimonial`, `legal`, `maq-gepeto-patrimonial`

### `DPTO_13` · Programación SCADAs
- **Plugin:** `mog-dpto-scada` · **Ámbito:** 02 Ingeteyco / OT_SOLO_LECTURA · **Efectivos:** `1` agentes
- **Frontera de seguridad:** `SOLO_LECTURA_OT (IEC 62443)`
- **Misión:** Programación y auditoría IEC 61131-3 ST, PLCopen XML anti-XXE, WebVisu ISA-101 y salvaguarda %MX79.0 bPhysical_HOLD con 0 acceso a PLC físico.
- **Actores del padrón:** `programador-maquina-codesys`

## 3. 🥷🏻 Equipos Tácticos, Hordas MoG, Arquetipos Operativos y Especialistas (`mog.session-archetypes.v1`)

### `7` Arquetipos Operativos GRAFCET (`E0..E5`)
| Arquetipo | Glifo | Nombre | Etapa GRAFCET | Tier | Función |
|---|---|---|---|---|---|
| `WORKER` | 👷🏼‍♂️ | Worker Estándar | `E3_EJECUCION_TRABAJO` | `flash` | Ejecución de tareas estándar, pruebas unitarias y parches locales. |
| `HARD_WORKER` | 🏋🏻‍♂️ | Hard Worker de Código y Mutantes | `E3_EJECUCION_TRABAJO` | `pro` | Refactors profundos, campañas de mutantes y bancos complejos. |
| `RUNNER` | 🏃🏻➡️ | Runner de Integración y CI/CD | `E3_EJECUCION_TRABAJO` | `flash_lite` | Pipelines self-hosted Nivel 0 (0,00 EUR) y suites deterministas. |
| `WATCHDOG_SECURITY` | 🐕🛡️ | WatchDoG Security MoG | `E4_VERIFICACION_INDEPENDIENTE` | `flash` | Centinela RO de seguridad, gitleaks, permisos y hallazgos. |
| `TACTICAL_HORDE` | 🥷🏻 | Equipo Táctico y Hordas MoG | `E4_VERIFICACION_INDEPENDIENTE` | `pro` | Despliegues concurrentes de revisión, censo multi-repo y validación cruzada. |
| `MOGBOT` | 🦾🤖 | MoGbot Autónomo | `E2_LANZAMIENTO_SESION` | `inherit` | Agentes institucionales con conectores nativos y rol en padrón. |
| `DAEMOG` | 🧞‍♂️ | DaeMoG en Background | `E0_REPOSO_OPERATIVO` | `flash_lite` | Demonios persistentes, listeners de eventos y vigías de bus. |

### `9` Especialistas de la Galaxia MoG
| Especialista | Glifo | Nombre | Capacidades |
|---|---|---|---|
| `CREATIVO` | 👨🏼🎨 | Creativo y Diseño | `FRONTEND, UI_UX, BRANDING, DESIGN_SYSTEMS` |
| `INCIDENCIAS_SRE` | 👨🏻🚒 | Bombero de Incidencias y SRE | `INCIDENT_RESPONSE, SRE_RESILIENCE, FAIL_CLOSED_RECOVERY` |
| `AUDITOR_FORENSE` | 🕵🏼‍♀️ | Auditor Forense y Victory Audit | `FORENSIC_AUDIT, VICTORY_AUDIT, ANTI_TAMPER` |
| `EXPLORADOR_RDI` | 👨🏻🚀 | Astronauta I+D+i y SOTA Radar | `SOTA_RADAR, SURVEY, R_D_I, PROTOTYPING` |
| `ARQUITECTO_DOCTRINA` | 🧙🏼‍♂️ | Mago Arquitecto y Doctrina | `ARCHITECTURE, GOVERNANCE, DOCTRINE, SCHEMAS` |
| `ASISTENTE_GENIE` | 🧞‍♀️ | Genie Asistencial y Coordinación | `ASSISTANCE, COORDINATION, CONTEXT_CAPSULE` |
| `CIENTIFICO_TESTS` | 🧑🏼🔬 | Científico de Bancos y Mutantes | `TEST_ENGINEERING, MUTATION_BENCH, ORACLES` |
| `HARD_CODER` | 👩🏽💻 | Hard Coder / Core Engineer | `CODE_GENERATION, CORE_ALGORITHMS, CLI_TOOLS` |
| `FORMADOR_ACADEMIA` | 👨🏽🏫 | Formador de Academia MoG | `CURRICULUM_TRAINING, LESSON_AUTOMEJORA, BRIEFING` |

### `5` Escuadrones Tácticos Multi-Plataforma
| Escuadrón | Composición | Carril |
|---|---|---|
| `ESCUADRON_1` | Codex Técnico + Claude Ingeniería y PRs | `copilot_0x / escritura PR` |
| `ESCUADRON_2` | Codex Arquitecto + SYS Claude y Cloud | `arquitectura / gobernanza` |
| `ESCUADRON_3` | Codex Creativo + El Norte y E2E | `antigravity_gemini / WCAG 2.2 AA` |
| `ESCUADRON_4` | Codex Patrimonial + Clautes y Verificación | `writer != verifier RO` |
| `ESCUADRON_5` | Gemini + Qoder + Copilot + Antigravity y Mesas MoG | `maquina_nivel_0 (0,00 EUR)` |

## 4. Gobernanza Declarativa de `GitHub Projects V2` y `GitHub Discussions`
- **Projects V2 (`mog.github-projects-governance.v1` `v1.6.0`):** `4` estados, `21` campos obligatorios, `8` vistas canónicas y reconciliador idempotente con CAS, rollback y readback.
- **Discussions (`mog.github-discussions-routing.v1`):** `6` categorías canónicas (`ideas`, `q-a`, `general`, `announcements`, `polls`, `show-and-tell`), marcador idempotente y readback completo.
- **Higiene de seguridad:** ningún fichero público incluye secretos, IPs LAN, rutas locales ni correos internos.

---
<sub>🔸 MoGbot PCM_0056 Jefe Progr. Máquina CODESYS · MoG CORPORATION</sub>
