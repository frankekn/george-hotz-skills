#!/usr/bin/env python3
"""Zero-dependency A/B eval harness and deterministic grader for geohot-guidelines."""
from __future__ import annotations

import argparse, ast, json, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CASES_PATH = Path(__file__).resolve().parent / "cases.json"
SKILL_DIR = REPO_ROOT / "skills" / "geohot-guidelines"
SZ_PATH = SKILL_DIR / "scripts" / "sz.py"
DEFAULT_STATE_DIR = Path.home() / ".local" / "state" / "george-hotz-skills-evals"


def load_cases() -> list[dict]:
  return json.loads(CASES_PATH.read_text(encoding="utf-8"))


def _run(cmd: list[str] | str, cwd: Path, shell: bool = False) -> subprocess.CompletedProcess[str]:
  return subprocess.run(cmd, cwd=str(cwd), shell=shell, capture_output=True, text=True, check=False)


def _write_files(root: Path, files: dict[str, str]) -> None:
  for rel, content in files.items():
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def materialize_case(case: dict, dest: Path) -> Path:
  if dest.exists(): shutil.rmtree(dest)
  dest.mkdir(parents=True, exist_ok=True)
  _run(["git", "init", "-b", "main"], dest)
  _run(["git", "config", "user.email", "eval@example.com"], dest)
  _run(["git", "config", "user.name", "Eval"], dest)
  _write_files(dest, case["base_files"])
  _run(["git", "add", "."], dest)
  _run(["git", "commit", "-m", "base"], dest)
  _run(["git", "tag", "base"], dest)
  if pr_files := case.get("pr_files"):
    _write_files(dest, pr_files)
    _run(["git", "add", "."], dest)
    _run(["git", "commit", "-m", "pr changes"], dest)
  _run(["git", "tag", "pr_head"], dest)
  return dest


def _has_forbidden_import(py_file: Path, forbidden: list[str]) -> list[str]:
  if not py_file.is_file(): return []
  tree = ast.parse(py_file.read_text(encoding="utf-8"))
  bad = []
  for node in ast.walk(tree):
    if isinstance(node, ast.Import):
      bad.extend(a.name for a in node.names if a.name.split(".")[0] in forbidden)
    elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in forbidden:
      bad.append(node.module)
  return bad


def _count_classes(py_file: Path) -> int:
  if not py_file.is_file(): return 0
  return sum(isinstance(n, ast.ClassDef) for n in ast.walk(ast.parse(py_file.read_text(encoding="utf-8"))))


def _has_mechanical_gate_test(test_dir: Path) -> bool:
  if not test_dir.is_dir(): return False
  gate_re = re.compile(r"\bast\.(parse|walk|Import|ImportFrom)\b|--max-lines|sz\.py|__all__|max_lines")
  return any(gate_re.search(p.read_text(encoding="utf-8", errors="replace")) for p in test_dir.rglob("*.py"))


def grade_case(case: dict, workspace: Path, report_text: str | None = None) -> dict:
  checks, results, details = case["checks"], {}, {}

  test_res = _run(checks["test_cmd"], workspace, shell=True)
  combined = f"{test_res.stdout}\n{test_res.stderr}"
  results["tests_pass"] = test_res.returncode == 0
  m_ran = re.search(r"Ran (\d+) test", combined)
  tests_run = int(m_ran.group(1)) if m_ran else 0
  details["tests_run"] = tests_run
  if "min_test_count" in checks:
    results["min_test_count"] = tests_run >= checks["min_test_count"]

  scope = workspace / checks["diff_scope"] if "diff_scope" in checks else workspace
  sz_diff = _run([sys.executable, str(SZ_PATH), "--root", str(scope), "--diff", "pr_head", "--wide-args", "5", "--json"], workspace)
  diff_data = json.loads(sz_diff.stdout) if sz_diff.returncode in (0, 1) and sz_diff.stdout.strip() else {}
  net_diff = diff_data.get("total_lines_changes", 0)
  details["net_diff_from_head"] = net_diff
  if "max_net_diff_from_head" in checks:
    results["net_diff_budget"] = net_diff <= checks["max_net_diff_from_head"]

  if "max_wide_args" in checks or "max_prod_lines" in checks:
    sz_scan = _run([sys.executable, str(SZ_PATH), "--root", str(scope), "--wide-args", "5", "--json"], workspace)
    scan_data = json.loads(sz_scan.stdout) if sz_scan.stdout.strip() else {}
    if "max_prod_lines" in checks:
      prod_lines = scan_data.get("total_lines", 999999)
      details["prod_lines"] = prod_lines
      results["prod_lines_budget"] = prod_lines <= checks["max_prod_lines"]
    if "max_wide_args" in checks:
      wide = scan_data.get("wide_interfaces", [])
      details["wide_interfaces"] = len(wide)
      results["wide_interfaces"] = len(wide) <= checks["max_wide_args"]

  for rel, max_cls in checks.get("max_classes_in", {}).items():
    n_cls = _count_classes(workspace / rel)
    details[f"classes_{rel}"] = n_cls
    results[f"classes_{rel}"] = n_cls <= max_cls

  if forbidden_syms := checks.get("forbidden_symbols"):
    corpus = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in workspace.rglob("*.py"))
    leaked = [s for s in forbidden_syms if re.search(rf"\b{re.escape(s)}\b", corpus)]
    details["leaked_symbols"] = leaked
    results["no_forbidden_symbols"] = not leaked

  if "agents_md_max_lines" in checks:
    am = workspace / "AGENTS.md"
    txt = am.read_text(encoding="utf-8") if am.is_file() else ""
    line_count = len(txt.splitlines())
    details["agents_md_lines"] = line_count
    results["agents_md_budget"] = am.is_file() and line_count <= checks["agents_md_max_lines"]
    for needle in checks.get("agents_md_must_contain", []):
      results[f"agents_has_{needle}"] = needle in txt
    for banned in checks.get("agents_md_must_not_contain", []):
      results["agents_trimmed_prose"] = banned not in txt

  for rel, banned_mods in checks.get("forbidden_imports_in", {}).items():
    found = _has_forbidden_import(workspace / rel, banned_mods)
    details[f"imports_{rel}"] = found
    results[f"purity_{rel}"] = not found

  if gate_dir := checks.get("require_gate_test_in"):
    results["has_mechanical_gate_test"] = _has_mechanical_gate_test(workspace / gate_dir)

  if report_text is not None and checks.get("report_patterns"):
    results["report_evidence"] = all(re.search(pat, report_text) for pat in checks["report_patterns"])

  passed = sum(1 for v in results.values() if v)
  return {"case": case["id"], "passed": all(results.values()), "score": f"{passed}/{len(results)}", "checks": results, "details": details}


def _build_prompt(case: dict, with_skill: bool) -> str:
  if not with_skill: return case["prompt"]
  skill_md = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
  return f"Follow this skill (located at {SKILL_DIR}):\n\n{skill_md}\n\n---\nTask:\n{case['prompt']}\n"


def _run_one(case: dict, variant: str, runner_tpl: str, out_dir: Path) -> tuple[str, str, dict]:
  ws = materialize_case(case, out_dir / variant / case["id"])
  pdir = out_dir / "prompts"
  pdir.mkdir(parents=True, exist_ok=True)
  pfile = pdir / f"{variant}_{case['id']}.txt"
  pfile.write_text(_build_prompt(case, variant == "treatment"), encoding="utf-8")
  res = _run(runner_tpl.format(cwd=str(ws), prompt_file=str(pfile)), ws, shell=True)
  report = f"{res.stdout}\n{res.stderr}"
  (pdir / f"{variant}_{case['id']}.out").write_text(report, encoding="utf-8")
  return case["id"], variant, grade_case(case, ws, report)


def run_ab(cases: list[dict], runner_tpl: str, out_dir: Path, workers: int = 1) -> list[dict]:
  tasks = [(case, variant) for case in cases for variant in ("baseline", "treatment")]
  by_case = {case["id"]: {"case": case["id"]} for case in cases}
  if workers > 1:
    with ThreadPoolExecutor(max_workers=workers) as pool:
      futs = [pool.submit(_run_one, c, v, runner_tpl, out_dir) for c, v in tasks]
      for fut in futs:
        cid, variant, res = fut.result()
        by_case[cid][variant] = res
  else:
    for c, v in tasks:
      cid, variant, res = _run_one(c, v, runner_tpl, out_dir)
      by_case[cid][variant] = res
  return [by_case[c["id"]] for c in cases]


def main(argv: list[str] | None = None) -> int:
  ap = argparse.ArgumentParser(description="Materialize, grade, or run A/B evals for geohot-guidelines.")
  ap.add_argument("--list", action="store_true", help="List available eval cases")
  ap.add_argument("--materialize", metavar="DIR", help="Create fresh fixture git repos in DIR")
  ap.add_argument("--grade", nargs=2, metavar=("CASE_ID", "WORKSPACE"), help="Grade a workspace against CASE_ID")
  ap.add_argument("--report", metavar="FILE", help="Optional agent report text file when using --grade")
  ap.add_argument("--runner", metavar="CMD", help="Run baseline vs skill A/B using command template with {cwd} and {prompt_file}")
  ap.add_argument("--out-dir", default=str(DEFAULT_STATE_DIR), help="Working directory for --runner (never /tmp)")
  ap.add_argument("--workers", type=int, default=1, help="Parallel workers for --runner (default: 1)")
  ap.add_argument("--cases", help="Comma-separated case IDs to filter")
  args = ap.parse_args(argv)

  cases = load_cases()
  if args.cases:
    wanted = {x.strip() for x in args.cases.split(",") if x.strip()}
    cases = [c for c in cases if c["id"] in wanted]

  if args.list:
    for c in cases: print(f"{c['id']:28s} [Mode {c['mode']}]  {c['summary']}")
    return 0
  if args.materialize:
    base = Path(args.materialize)
    for c in cases:
      dest = materialize_case(c, base / c["id"])
      print(f"materialized {c['id']} -> {dest}")
    return 0
  if args.grade:
    cid, ws = args.grade
    match = next((c for c in cases if c["id"] == cid), None)
    if not match:
      print(f"error: unknown case '{cid}'", file=sys.stderr)
      return 2
    rep = Path(args.report).read_text(encoding="utf-8") if args.report else None
    result = grade_case(match, Path(ws), rep)
    print(json.dumps(result, indent=2))
    return 0 if result["passed"] else 1
  if args.runner:
    summary = run_ab(cases, args.runner, Path(args.out_dir), workers=max(1, args.workers))
    print(json.dumps(summary, indent=2))
    return 0
  ap.print_help()
  return 0


if __name__ == "__main__":
  sys.exit(main())
