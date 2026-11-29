#!/usr/bin/env python3
"""VectorHive Headless FreeCAD RLVR Evaluator.

Runs a candidate Python script inside an isolated temp directory using headless
FreeCAD, locates the generated .FCStd artifact, and grades it deterministically
with the task's OCCT/B-Rep verifier (`evaluate.py`).

Usage:
  python3 run_eval.py --task VH-FC-001 --candidate tasks/VH-FC-001_assembly_revolute_silent/golden/solution.py
  python3 run_eval.py --all --mode golden
  python3 run_eval.py --all --mode baseline
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def find_freecad_python() -> tuple[list[str], dict]:
    env = os.environ.copy()
    if os.environ.get("FREECAD_PYTHON"):
        return [os.environ["FREECAD_PYTHON"]], env
    for cmd in ("freecadcmd", "FreeCADCmd"):
        found = shutil.which(cmd)
        if found:
            return [found], env
    # macOS bundled FreeCAD fallback if present
    mac_py = "/Applications/FreeCAD.app/Contents/Resources/bin/python"
    if os.path.exists(mac_py):
        res = "/Applications/FreeCAD.app/Contents/Resources"
        env["PYTHONPATH"] = f"{res}/lib:{res}/Mod:" + env.get("PYTHONPATH", "")
        return [mac_py], env
    return [sys.executable], env


def find_task_dir(task_id: str) -> Path:
    matches = sorted((ROOT / "tasks").glob(f"{task_id}*"))
    if not matches:
        raise SystemExit(f"Task not found: {task_id}")
    return matches[0]


def grade_candidate(task_dir: Path, candidate_py: Path, timeout_sec: int = 45) -> dict:
    meta = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
    max_pts = meta["max_points"]
    cmd_base, env = find_freecad_python()

    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix=f"vh_{meta['task_id']}_") as tmp:
        tmp_path = Path(tmp)
        cand_copy = tmp_path / "candidate.py"
        cand_copy.write_text(candidate_py.read_text(encoding="utf-8"), encoding="utf-8")

        try:
            run_proc = subprocess.run(
                cmd_base + [str(cand_copy)],
                cwd=tmp_path,
                env=env,
                capture_output=True,
                text=True,
                timeout=timeout_sec,
            )
            exec_rc = run_proc.returncode
            exec_stderr = (run_proc.stderr or "")[-600:]
        except subprocess.TimeoutExpired:
            return {
                "task_id": meta["task_id"],
                "candidate": str(candidate_py.relative_to(ROOT)),
                "passed": False,
                "reward": 0.0,
                "points_earned": 0,
                "points_possible": max_pts,
                "exec_exit_code": -1,
                "exec_time_sec": round(time.time() - t0, 3),
                "error": f"Timeout after {timeout_sec}s",
                "criteria": [],
            }

        fcstd_files = sorted(tmp_path.glob("*.FCStd"))
        if not fcstd_files:
            # Check nested output/ folder if candidate wrote there
            fcstd_files = sorted(tmp_path.rglob("*.FCStd"))

        if exec_rc != 0 or not fcstd_files:
            criteria = [
                {
                    "id": r["id"],
                    "weight": r["weight"],
                    "passed": False,
                    "detail": "Execution failed or no .FCStd generated" if i == 0 else "Skipped (no artifact)",
                }
                for i, r in enumerate(meta["rubric"])
            ]
            return {
                "task_id": meta["task_id"],
                "candidate": str(candidate_py.relative_to(ROOT)),
                "passed": False,
                "reward": 0.0,
                "points_earned": 0,
                "points_possible": max_pts,
                "exec_exit_code": exec_rc,
                "exec_time_sec": round(time.time() - t0, 3),
                "stderr_tail": exec_stderr.strip(),
                "criteria": criteria,
            }

        eval_proc = subprocess.run(
            cmd_base + [str(task_dir / "evaluate.py"), str(fcstd_files[0])],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
        )

        criteria = []
        for line in (eval_proc.stdout or "").splitlines():
            if line.startswith("EVAL_JSON:"):
                criteria = json.loads(line[len("EVAL_JSON:"):])
                break

        earned = sum(c["weight"] for c in criteria if c.get("passed"))
        reward = round(earned / max_pts, 4) if max_pts else 0.0
        return {
            "task_id": meta["task_id"],
            "candidate": str(candidate_py.relative_to(ROOT)),
            "passed": earned == max_pts and len(criteria) == len(meta["rubric"]),
            "reward": reward,
            "points_earned": earned,
            "points_possible": max_pts,
            "exec_exit_code": exec_rc,
            "exec_time_sec": round(time.time() - t0, 3),
            "criteria": criteria,
        }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", help="Task ID, e.g. VH-FC-001")
    ap.add_argument("--candidate", help="Path to candidate .py script")
    ap.add_argument("--all", action="store_true", help="Run all tasks")
    ap.add_argument("--mode", choices=["golden", "baseline"], default="golden")
    args = ap.parse_args()

    if args.all:
        results = []
        for tdir in sorted((ROOT / "tasks").iterdir()):
            if not tdir.is_dir():
                continue
            meta = json.loads((tdir / "task.json").read_text(encoding="utf-8"))
            rel = meta["golden"]["script"] if args.mode == "golden" else meta["baseline"]["script"]
            res = grade_candidate(tdir, tdir / rel)
            results.append(res)
        print(json.dumps({"mode": args.mode, "results": results}, indent=2))
        return

    if not args.task or not args.candidate:
        ap.error("Provide --task and --candidate, or use --all")
    tdir = find_task_dir(args.task)
    res = grade_candidate(tdir, Path(args.candidate).resolve())
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
