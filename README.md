# VectorHive — Headless FreeCAD RLVR Environment (5-Task Smoke-Test Pack)

A self-contained, Linux-containerized **Reinforcement Learning with Verifiable Rewards (RLVR)** harness for **parametric 3D CAD & mechanical engineering** built on **FreeCAD 1.0+ / OpenCASCADE (OCCT)**.

> **Scope Note (Read First):** These 5 tasks are lightweight **L1–L2 infrastructure & verifier smoke tests** designed to demonstrate our headless Linux execution loop, deterministic B-Rep geometric graders (`evaluate.py`), atomic weighted rubrics, and failure taxonomy (including **silent spatial failures** that survive an agent's self-check).  
> For production pilots, VectorHive pairs FreeCAD/OCCT verifier engineers with mechanical engineers to author **L3–L4 multi-part mechanical assemblies** around COTS `.STEP` components (tolerance stackups, bolt/wrench clearances, zero-interference kinematics, and multi-turn agent stump verification).

---

## Why Headless FreeCAD for CAD RL Environments?

- **Runs in 10,000+ Linux Containers:** Unlike Windows-bound commercial CAD (SolidWorks / CATIA), headless FreeCAD + OCCT runs natively inside standard Linux microVMs / Docker containers with zero seat-licensing bottlenecks.
- **Deterministic Geometric Rewards (No LLM-as-Judge):** Every task grades candidate `.FCStd` artifacts directly via OCCT B-Rep inspection—analytic `Shape.Volume`, `BoundBox`, face surface types (`Part::GeomCylinder`, `Part::GeomCone`), cross-section slicing, and `base.Shape.common(arm.Shape).Volume == 0` interference checks.
- **Catches Silent Spatial Failures:** In `VH-FC-001`, Claude Opus 5.5's script exits `0`, prints `solve() == 0`, and passes `Shape.isValid() == True`—yet places the revolute arm upside-down underneath the base. Only deterministic B-Rep grading catches it.

---

## Benchmark Summary (5-Task Smoke-Test Pack)

| Task ID | Category | Failure Taxonomy | Baseline Model | Baseline Result | Golden Reward |
|---|---|---|---|---|---|
| **`VH-FC-001`** | Assembly / Kinematics | `SILENT_GEOMETRIC_FAILURE`, `ASSEMBLY_FRAME_OVERWRITE` | Claude Opus 5.5 | **FAIL** *(exits 0, arm upside-down at z = -5..0)* | **1.00** (20/20) |
| **`VH-FC-002`** | Parametric CAD / TNP | `PARAMETRIC_RECOMPUTE_BREAK`, `TOPOLOGICAL_NAMING_STALE_REF` | Claude Sonnet 5.5 | **FAIL** *(Fillet marked Invalid on 40→30 mm edit)* | **1.00** (18/18) |
| **`VH-FC-003`** | Precision Geometry / ISO | `API_ENUM_HALLUCINATION`, `HELICAL_BREP_EXECUTION` | Claude Sonnet 5.5 | **FAIL** *(crashes before build: GUI enum string)* | **1.00** (18/18) |
| **`VH-FC-004`** | Feature Modeling / Fasteners | `API_ENUM_GUI_CONFUSION`, `VERSION_SENSITIVE_ENUM` | Claude Sonnet 5.5 | **FAIL** *(GUI label passed to `ThreadType`)* | **1.00** (16/16) |
| **`VH-FC-005`** | B-Rep Kernel / OCCT | `API_SIGNATURE_HALLUCINATION` | GPT-5.6 | **FAIL** *(`TypeError` on `makeThickness` args)* | **1.00** (14/14) |

---

## Quickstart (Docker or Local Headless FreeCAD)

### 1. Run via Docker (Linux)
```bash
docker build -t vectorhive-freecad-rl .

# Verify all 5 golden reference solutions (expected: 1.00 reward on all 5)
docker run --rm vectorhive-freecad-rl

# Grade all 5 frontier-model baseline outputs
docker run --rm vectorhive-freecad-rl python3 run_eval.py --all --mode baseline

# Grade a single agent candidate script
docker run --rm -v "$(pwd)/my_agent_out.py:/tmp/cand.py" vectorhive-freecad-rl \
  python3 run_eval.py --task VH-FC-001 --candidate /tmp/cand.py
```

### 2. Output Schema (JSON Reward)
`run_eval.py` executes the candidate script in an isolated temporary directory with a strict timeout, locates the generated `.FCStd` file, and invokes the task's `evaluate.py` verifier:

```json
{
  "task_id": "VH-FC-001",
  "passed": true,
  "reward": 1.0,
  "points_earned": 20,
  "points_possible": 20,
  "exec_exit_code": 0,
  "exec_time_sec": 0.48,
  "criteria": [
    {"id": "R1", "weight": 2, "passed": true, "detail": "Opened ... cleanly"},
    {"id": "R2", "weight": 2, "passed": true, "detail": "Base=Base Arm=Arm valid=True"},
    {"id": "R3", "weight": 5, "passed": true, "detail": "Arm pivot=(25.0000, 25.0000, 10.0000), err=0.000000 mm"},
    {"id": "R4", "weight": 4, "passed": true, "detail": "Arm BoundBox.ZMin=10.0000 mm (expected 10.0000 mm)"},
    {"id": "R5", "weight": 3, "passed": true, "detail": "Arm yaw=45.0000 deg (expected +-45.0000 deg)"},
    {"id": "R6", "weight": 4, "passed": true, "detail": "Base/Arm overlap volume=0.000000 mm^3 (expected 0)"}
  ]
}
```

---

## Repository Layout (3 Drop-In RL Formats Included)

```text
freecad-rl-env-sample/
├── Dockerfile                  # Standalone headless Ubuntu 24.04 + FreeCAD Python runtime
├── run_eval.py                 # Unified sandboxed RLVR runner -> JSON reward
├── dataset.jsonl               # Machine-readable manifest (all 5 tasks, rubrics, baselines)
├── harbor_tasks/               # Official Harbor / Terminal-Bench v1.0 format (Fleet AI, Scale, Anthropic/OpenAI evals)
│   └── vh-fc-00X-.../
│       ├── instruction.md      # Agent prompt
│       ├── task.toml           # Metadata & timeouts (Harbor v1.0)
│       ├── environment/Dockerfile
│       ├── solution/solve.sh   # Oracle script -> /workspace/test.FCStd
│       └── tests/test.sh       # Writes 0.0-1.0 to /logs/verifier/reward.txt
├── prime_verifiers_env/        # Official Prime Intellect `verifiers` module
│   ├── pyproject.toml
│   └── vectorhive_freecad_rl.py  # Exports load_environment() -> vf.SingleTurnEnv + vf.Rubric
└── tasks/                      # Canonical structured task folders (golden + baselines + renders)
    └── VH-FC-00X_<slug>/
        ├── task.json           # Structured metadata, atomic weighted rubric, taxonomy
        ├── prompt.md           # Self-contained engineering prompt
        ├── evaluate.py         # Deterministic OCCT / B-Rep verifier
        ├── golden/             # Verified reference solution (.py + .FCStd [+ .step])
        ├── baselines/          # Raw frontier model failure script + FreeCAD 1.0.2 log
        └── shots/              # Visual verification renders (baseline fail vs golden pass)
```

---

## Production Pipeline (L3–L4 Custom Pilots)

VectorHive delivers custom batches in **Prime-Verifiers**, **Harbor**, or your internal JSONL/Docker schema:
- **L2 Parametric & Kernel Tasks:** Single-part parametric edits, TNP robustness, B-Rep shelling/threads/lofts with automated Python verifiers.
- **L3–L4 Multi-Part Assemblies & DFM:** 4–8 part functional assemblies built around COTS `.STEP` motors, bearings, and fasteners—verifying worst-case tolerance stackups, fastener/wrench clearances, zero-interference motion envelopes, and multi-turn agent stump proof.

**Contact:** `contact@vectorhive.online`
