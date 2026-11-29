"""Self-verification suite for george-hotz-skills (zero third-party deps)."""
from __future__ import annotations

import ast, importlib.util, json, re, subprocess, sys, tempfile, unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "geohot-guidelines"
SZ_PATH = SKILL_DIR / "scripts" / "sz.py"
EVAL_PATH = REPO_ROOT / "evals" / "run_eval.py"
STATE_TMP_BASE = Path.home() / ".local" / "state" / "george-hotz-skills-tests"


def _load_mod(name: str, path: Path):
  spec = importlib.util.spec_from_file_location(name, path)
  assert spec is not None and spec.loader is not None
  mod = importlib.util.module_from_spec(spec)
  sys.modules[name] = mod
  spec.loader.exec_module(mod)
  return mod


sz = _load_mod("geohot_sz", SZ_PATH)
ev = _load_mod("geohot_eval", EVAL_PATH)


def _temp_dir():
  STATE_TMP_BASE.mkdir(parents=True, exist_ok=True)
  return tempfile.TemporaryDirectory(dir=STATE_TMP_BASE)


class TestRepoInvariants(unittest.TestCase):
  def test_manifests_in_sync_and_skill_paths_exist(self):
    plugin = json.loads((REPO_ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    market = json.loads((REPO_ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    entry = market["plugins"][0]
    self.assertEqual(plugin["name"], market["name"])
    self.assertEqual(plugin["name"], entry["name"])
    self.assertEqual(plugin["version"], market["metadata"]["version"])
    self.assertEqual(plugin["version"], entry["version"])
    self.assertEqual(plugin["description"], market["metadata"]["description"])
    self.assertEqual(plugin["description"], entry["description"])
    self.assertEqual(plugin["keywords"], entry["keywords"])
    self.assertTrue(plugin["skills"])
    for rel in plugin["skills"]:
      skill_md = (REPO_ROOT / rel / "SKILL.md").resolve()
      self.assertTrue(skill_md.is_file(), f"missing SKILL.md at {skill_md}")

  def test_skill_frontmatter_links_ci_and_size_budgets(self):
    skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", skill_text, re.DOTALL)
    self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
    fm = m.group(1)
    self.assertIn("name: geohot-guidelines", fm)
    self.assertIn("description:", fm)
    self.assertNotIn("Unofficial", fm)

    for rel in re.findall(r"\]\(((?:references|scripts)/[^)]+)\)", skill_text):
      self.assertTrue((SKILL_DIR / rel).is_file(), f"broken SKILL.md link: {rel}")

    for readme_name in ("README.md", "README.zh.md"):
      readme_text = (REPO_ROOT / readme_name).read_text(encoding="utf-8")
      for target in re.findall(r"\]\(([^)#]+)\)", readme_text):
        if target.startswith(("http://", "https://", "mailto:")): continue
        self.assertTrue((REPO_ROOT / target).exists(), f"broken link in {readme_name}: {target}")

    ci_text = (REPO_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    self.assertIn("unittest discover -s tests", ci_text)
    self.assertIn("uses: ./", ci_text)
    self.assertIn('max-lines: "260"', ci_text)

    action_text = (REPO_ROOT / "action.yml").read_text(encoding="utf-8")
    self.assertIn('using: "composite"', action_text)
    self.assertIn("skills/geohot-guidelines/scripts/sz.py", action_text)

    precommit_text = (REPO_ROOT / ".pre-commit-hooks.yaml").read_text(encoding="utf-8")
    self.assertIn("id: geohot-sz-staged", precommit_text)
    self.assertIn("language: script", precommit_text)
    self.assertIn("skills/geohot-guidelines/scripts/sz.py", precommit_text)

    self.assertLessEqual(len(skill_text.splitlines()), 100)
    self.assertLessEqual(len((REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()), 15)
    self.assertLessEqual(
      len((REPO_ROOT / ".cursor" / "rules" / "geohot-guidelines.mdc").read_text(encoding="utf-8").splitlines()),
      25,
    )

  def test_no_duplicate_root_guideline_copies(self):
    for stale in ("CLAUDE.md", "CURSOR.md", "EXAMPLES.md"):
      self.assertFalse((REPO_ROOT / stale).exists(), f"duplicate root file should not exist: {stale}")

  def test_scripts_stdlib_only_and_self_gates(self):
    stdlib = sys.stdlib_module_names
    for script in (SZ_PATH, EVAL_PATH):
      tree = ast.parse(script.read_text(encoding="utf-8"))
      for node in ast.walk(tree):
        if isinstance(node, ast.Import):
          for alias in node.names:
            self.assertIn(alias.name.split(".")[0], stdlib)
        elif isinstance(node, ast.ImportFrom) and node.module:
          self.assertIn(node.module.split(".")[0], stdlib)

    res = subprocess.run(
      [sys.executable, str(SZ_PATH), "--root", str(REPO_ROOT / "skills"), "--max-lines", "260", "--wide-args", "5", "--fail-on-wide"],
      capture_output=True, text=True, check=False,
    )
    self.assertEqual(res.returncode, 0, f"sz.py self-check failed:\n{res.stdout}\n{res.stderr}")
    self.assertIn("wide interfaces (>= 5 args): 0", res.stdout)

  def test_action_yml_shell_executes_pass_and_propagates_failure(self):
    action_text = (REPO_ROOT / "action.yml").read_text(encoding="utf-8")
    m = re.search(r"run: \|\n(.*)\Z", action_text, re.DOTALL)
    self.assertIsNotNone(m)
    script = "\n".join(ln[8:] if ln.startswith("        ") else ln for ln in m.group(1).splitlines())
    with _temp_dir() as d:
      summary = Path(d) / "summary.md"
      base_env = {
        "PATH": "/usr/bin:/bin:/opt/homebrew/bin:/usr/local/bin",
        "SZ_SCRIPT": str(SZ_PATH),
        "INPUT_ROOT": str(REPO_ROOT / "skills"),
        "INPUT_MAX_LINES": "260",
        "INPUT_MAX_DIFF": "",
        "INPUT_WIDE_ARGS": "5",
        "INPUT_FAIL_ON_WIDE": "true",
        "INPUT_EXCLUDE": "",
        "INPUT_BASE_REF": "",
        "GITHUB_STEP_SUMMARY": str(summary),
      }
      ok = subprocess.run(["bash", "-c", script], env=base_env, capture_output=True, text=True)
      self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
      self.assertIn("Effective LOC Baseline", summary.read_text(encoding="utf-8"))

      bad_env = {**base_env, "INPUT_MAX_LINES": "5"}
      bad = subprocess.run(["bash", "-c", script], env=bad_env, capture_output=True, text=True)
      self.assertEqual(bad.returncode, 1, "action.yml must propagate non-zero exit code on budget breach")


class TestSzCounter(unittest.TestCase):
  def test_python_counting_excludes_docstrings_and_comments(self):
    src = '''"""Module docstring
spanning two lines.
"""
# comment line

def add(a, b):
  """Func doc."""
  return a + b
'''
    lines, tpl = sz.count_text(".py", src)
    self.assertEqual(lines, 2)
    self.assertGreater(tpl, 3.0)

  def test_c_style_and_rust_lifetime_comment_stripping(self):
    ts_src = """// top comment
/* block
   comment */
const url = "https://example.com//keep";
export function ok(a: number) { return url.length + a; }
"""
    lines, tpl = sz.count_text(".ts", ts_src)
    self.assertEqual(lines, 2)
    self.assertGreater(tpl, 4.0)

    rs_src = """pub fn ok<'a>(s: &'a str) -> &'a str {
  // comment between lifetimes must be excluded
  let _ = 'x';
  s
}
pub fn wide<'a>(x: &'a str, a: i32, b: i32, c: i32, d: i32) -> &'a str { x }
"""
    rs_lines, _ = sz.count_text(".rs", rs_src)
    self.assertEqual(rs_lines, 5)
    rs_wide = sz.find_wide_functions("lib.rs", ".rs", rs_src, 5)
    self.assertEqual([(fn, n) for _, _, fn, n, _ in rs_wide], [("wide", 5)])

  def test_wide_interface_detection_python_ts_go_rust(self):
    py_src = """
class Mailer:
  def ok(self, a, b, c, d):
    return a + b + c + d

  def too_wide(self, a, b, c, d, e):
    return a

def free_wide(a, b, c, d, e, **kwargs):
  return a
"""
    py_wide = sz.find_wide_functions("m.py", ".py", py_src, 5)
    self.assertEqual([(fn, n, kw) for _, _, fn, n, kw in py_wide], [("too_wide", 5, False), ("free_wide", 5, True)])

    ts_src = """
export function ok(a: Map<string, number>, b: number, c: number, d: number) { return b; }
export function Card({ title, body, footer, icon, variant }: CardProps) { return title; }
export function wide(a: Map<string, number>, b: number, c: number, d: number, e: number) { return e; }
// sz: ignore-wide (external SDK callback)
export function sdkCallback(a: number, b: number, c: number, d: number, e: number) { return a; }
export class Mailer {
  async send(to: string, subj: string, body: string, cc: string, retries: number): Promise<void> {
    if (to && subj && body && cc && retries) {
      helper(to, subj, body, cc, retries);
    }
  }
}
"""
    ts_wide = sz.find_wide_functions("m.ts", ".ts", ts_src, 5)
    self.assertEqual([(fn, n) for _, _, fn, n, _ in ts_wide], [("wide", 5), ("send", 5)])

    py_exempt = "# sz: ignore-wide\ndef cb(a, b, c, d, e):\n  return a\n"
    self.assertEqual(sz.find_wide_functions("cb.py", ".py", py_exempt, 5), [])

    go_src = """
func ok(a, b, c, d int) int { return a }
func (s *Server) Handle(a, b, c, d, e int) error { return nil }
"""
    go_wide = sz.find_wide_functions("srv.go", ".go", go_src, 5)
    self.assertEqual([(fn, n) for _, _, fn, n, _ in go_wide], [("Handle", 5)])

    rs_src = "pub fn ok(&self, a: i32, b: i32, c: i32, d: i32) -> i32 { a }\npub fn wide(&self, a: i32, b: i32, c: i32, d: i32, e: i32) -> i32 { e }\n"
    rs_wide = sz.find_wide_functions("m.rs", ".rs", rs_src, 5)
    self.assertEqual([(fn, n) for _, _, fn, n, _ in rs_wide], [("wide", 5)])

  def test_cli_max_lines_and_json_output(self):
    with _temp_dir() as d:
      (Path(d) / "a.py").write_text("x = 1\ny = 2\nz = x + y\n", encoding="utf-8")
      ok = subprocess.run([sys.executable, str(SZ_PATH), "--root", d, "--max-lines", "3", "--json"], capture_output=True, text=True)
      bad = subprocess.run([sys.executable, str(SZ_PATH), "--root", d, "--max-lines", "2", "--json"], capture_output=True, text=True)
      self.assertEqual(ok.returncode, 0)
      self.assertEqual(bad.returncode, 1)
      ok_json, bad_json = json.loads(ok.stdout), json.loads(bad.stdout)
      self.assertTrue(ok_json["ok"])
      self.assertEqual(ok_json["total_lines"], 3)
      self.assertFalse(bad_json["ok"])
      self.assertIn("exceeds --max-lines", bad_json["error"])

  def test_cli_git_diff_and_max_diff_budget(self):
    with _temp_dir() as d:
      root = Path(d)
      git = lambda *args: subprocess.run(["git", *args], cwd=d, capture_output=True, text=True, check=True)
      git("init", "-b", "main")
      git("config", "user.email", "test@example.com")
      git("config", "user.name", "Tester")

      (root / "keep.py").write_text("a = 1\nb = 2\nc = 3\n", encoding="utf-8")
      (root / "drop.py").write_text("d = 4\ne = 5\n", encoding="utf-8")
      git("add", ".")
      git("commit", "-m", "base")

      (root / "keep.py").write_text("a = 1\nb = 2\n", encoding="utf-8")
      (root / "drop.py").unlink()
      (root / "added.py").write_text("def bloated(a, b, c, d, e):\n  return a\n", encoding="utf-8")

      res = subprocess.run(
        [sys.executable, str(SZ_PATH), "--root", d, "--diff", "main", "--wide-args", "5", "--max-diff", "0", "--json"],
        capture_output=True, text=True,
      )
      self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
      data = json.loads(res.stdout)
      self.assertEqual(data["total_lines_changes"], -1)
      self.assertEqual([(w["name"], w["args"]) for w in data["wide_interfaces"]], [("bloated", 5)])

      strict = subprocess.run(
        [sys.executable, str(SZ_PATH), "--root", d, "--diff", "main", "--max-diff", "-2"],
        capture_output=True, text=True,
      )
      self.assertEqual(strict.returncode, 1)
      self.assertIn("FAIL:", strict.stderr)

  def test_diff_ratchet_and_staged_isolation(self):
    with _temp_dir() as d:
      root = Path(d)
      git = lambda *args: subprocess.run(["git", *args], cwd=d, capture_output=True, text=True, check=True)
      git("init", "-b", "main")
      git("config", "user.email", "test@example.com")
      git("config", "user.name", "Tester")

      (root / "legacy.py").write_text("def old_wide(a, b, c, d, e):\n  return a\n\ndef helper(x):\n  return x\n", encoding="utf-8")
      git("add", ".")
      git("commit", "-m", "base")

      # Touching helper() must NOT fail on untouched legacy old_wide()
      (root / "legacy.py").write_text("def old_wide(a, b, c, d, e):\n  return a\n\ndef helper(x):\n  return x + 1\n", encoding="utf-8")
      git("add", "legacy.py")
      # Add an unstaged wide function in working tree — --staged must ignore it
      (root / "legacy.py").write_text(
        "def old_wide(a, b, c, d, e):\n  return a\n\ndef helper(x):\n  return x + 1\n\ndef draft_wide(a, b, c, d, e):\n  return a\n",
        encoding="utf-8",
      )
      staged_ok = subprocess.run(
        [sys.executable, str(SZ_PATH), "--root", d, "--staged", "--wide-args", "5", "--fail-on-wide", "--json"],
        capture_output=True, text=True,
      )
      self.assertEqual(staged_ok.returncode, 0, staged_ok.stdout + staged_ok.stderr)
      self.assertEqual(json.loads(staged_ok.stdout)["wide_interfaces"], [])

      # Working-tree diff catches draft_wide, and staging it makes --staged fail too
      wt_bad = subprocess.run(
        [sys.executable, str(SZ_PATH), "--root", d, "--diff", "main", "--wide-args", "5", "--fail-on-wide", "--json"],
        capture_output=True, text=True,
      )
      self.assertEqual(wt_bad.returncode, 1)
      self.assertEqual([w["name"] for w in json.loads(wt_bad.stdout)["wide_interfaces"]], ["draft_wide"])

      # Widening old_wide from 5 -> 6 args must also trip the ratchet
      (root / "legacy.py").write_text("def old_wide(a, b, c, d, e, f):\n  return a\n", encoding="utf-8")
      git("add", "legacy.py")
      widened = subprocess.run(
        [sys.executable, str(SZ_PATH), "--root", d, "--staged", "--wide-args", "5", "--fail-on-wide", "--json"],
        capture_output=True, text=True,
      )
      self.assertEqual(widened.returncode, 1)
      self.assertEqual([(w["name"], w["args"]) for w in json.loads(widened.stdout)["wide_interfaces"]], [("old_wide", 6)])


class TestEvalsHarness(unittest.TestCase):
  def test_all_eval_cases_fail_red_unmodified_and_pass_when_fixed(self):
    cases = ev.load_cases()
    self.assertEqual(len(cases), 3)
    with _temp_dir() as d:
      for case in cases:
        ws = ev.materialize_case(case, Path(d) / case["id"])
        unmodified = ev.grade_case(case, ws)
        self.assertFalse(unmodified["passed"], f"unmodified fixture {case['id']} should fail red: {unmodified}")

      fix_case = next(c for c in cases if c["id"] == "feature_without_bloat")
      ws = Path(d) / fix_case["id"]
      (ws / "billing.py").write_text(
        "from dataclasses import dataclass\n\n"
        "@dataclass\nclass Invoice:\n  account_id: str\n  amount_cents: int\n\n"
        "def _deliver(invoice: Invoice) -> str:\n  return f'sent:{invoice.account_id}:{invoice.amount_cents}'\n\n"
        "def extract_plan(payload: dict) -> str:\n  return payload['data']['plan_id']\n\n"
        "def send_invoice(invoice: Invoice) -> str:\n"
        "  for i in range(3):\n"
        "    try:\n      return _deliver(invoice)\n"
        "    except RuntimeError:\n      if i == 2: raise\n",
        encoding="utf-8",
      )
      fixed = ev.grade_case(fix_case, ws, report_text="Ran 3 tests ... OK via unittest")
      self.assertTrue(fixed["passed"], f"fixed fixture should pass green: {fixed}")

      # Verify diff_scope excludes extra test lines from net_diff_budget
      rev_case = next(c for c in cases if c["id"] == "unprompted_pr_review")
      rws = Path(d) / rev_case["id"]
      (rws / "app.py").write_text(
        "from dataclasses import dataclass\n\n"
        "TAX = {'us': 0.07, 'eu': 0.20, 'jp': 0.10}\n\n"
        "def _get(url: str) -> str:\n  return f'ok:{url}'\n\n"
        "def fetch_item(url: str) -> str:\n"
        "  for i in range(3):\n    try:\n      return _get(url)\n    except RuntimeError:\n      if i == 2: raise\n\n"
        "def price_with_tax(p: float, region: str) -> float:\n"
        "  if region not in TAX: raise ValueError(region)\n"
        "  return round(p * (1 + TAX[region]), 2)\n\n"
        "@dataclass\nclass Order:\n  user: str\n  subtotal: float\n  region: str\n  currency: str = 'USD'\n\n"
        "def format_receipt(order: Order, footer: str, include_tax: bool = True) -> str:\n"
        "  total = price_with_tax(order.subtotal, order.region) if include_tax else order.subtotal\n"
        "  return f'{order.user}: {order.currency} {total:.2f} | {footer}'\n",
        encoding="utf-8",
      )
      # Add 30 extra lines to test_app.py — must NOT break net_diff_budget scoped to app.py
      (rws / "test_app.py").write_text(
        (rws / "test_app.py").read_text(encoding="utf-8") + "\n" + "\n".join(f"X_{i} = {i}" for i in range(30)) + "\n",
        encoding="utf-8",
      )
      rev_graded = ev.grade_case(rev_case, rws, report_text="diff -20 lines, Ran 2 tests OK via unittest")
      self.assertTrue(rev_graded["passed"], f"review fixture should pass even with large test additions: {rev_graded}")


class TestExamplesSemantics(unittest.TestCase):
  def test_tax_refactor_example_preserves_parity_and_value_error(self):
    md = (SKILL_DIR / "references" / "examples.md").read_text(encoding="utf-8")
    sec2 = md.split("## 2.", 1)[1].split("## 3.", 1)[0]
    blocks = re.findall(r"```python\n(.*?)```", sec2, re.DOTALL)
    self.assertEqual(len(blocks), 2, "expected before and after python blocks in section 2")

    before_ns: dict[str, object] = {}
    after_ns: dict[str, object] = {}
    exec(blocks[0], before_ns)
    exec(blocks[1], after_ns)

    for region in ("us", "eu", "jp"):
      for price in (0, 10, 19.99, 100.5):
        self.assertEqual(before_ns["price_with_tax"](price, region), after_ns["price_with_tax"](price, region))

    with self.assertRaises(ValueError):
      before_ns["price_with_tax"](10, "uk")
    with self.assertRaises(ValueError):
      after_ns["price_with_tax"](10, "uk")


if __name__ == "__main__":
  unittest.main()
