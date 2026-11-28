"""Self-verification suite for george-hotz-skills (zero third-party deps)."""
from __future__ import annotations

import ast
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "geohot-guidelines"
SZ_PATH = SKILL_DIR / "scripts" / "sz.py"
STATE_TMP_BASE = Path.home() / ".local" / "state" / "george-hotz-skills-tests"


def _load_sz():
  spec = importlib.util.spec_from_file_location("geohot_sz", SZ_PATH)
  assert spec is not None and spec.loader is not None
  mod = importlib.util.module_from_spec(spec)
  spec.loader.exec_module(mod)
  return mod


sz = _load_sz()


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

  def test_skill_frontmatter_links_and_size_budgets(self):
    skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", skill_text, re.DOTALL)
    self.assertIsNotNone(m, "SKILL.md must start with YAML frontmatter")
    fm = m.group(1)
    self.assertIn("name: geohot-guidelines", fm)
    self.assertIn("description:", fm)
    self.assertNotIn("Unofficial", fm)

    for rel in re.findall(r"\]\(((?:references|scripts)/[^)]+)\)", skill_text):
      self.assertTrue((SKILL_DIR / rel).is_file(), f"broken SKILL.md link: {rel}")

    self.assertLessEqual(len(skill_text.splitlines()), 100)
    self.assertLessEqual(len((REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8").splitlines()), 15)
    self.assertLessEqual(
      len((REPO_ROOT / ".cursor" / "rules" / "geohot-guidelines.mdc").read_text(encoding="utf-8").splitlines()),
      25,
    )

  def test_no_duplicate_root_guideline_copies(self):
    for stale in ("CLAUDE.md", "CURSOR.md", "EXAMPLES.md"):
      self.assertFalse((REPO_ROOT / stale).exists(), f"duplicate root file should not exist: {stale}")

  def test_sz_py_stdlib_only_and_self_gates(self):
    tree = ast.parse(SZ_PATH.read_text(encoding="utf-8"))
    stdlib = sys.stdlib_module_names
    for node in ast.walk(tree):
      if isinstance(node, ast.Import):
        for alias in node.names:
          self.assertIn(alias.name.split(".")[0], stdlib)
      elif isinstance(node, ast.ImportFrom) and node.module:
        self.assertIn(node.module.split(".")[0], stdlib)

    res = subprocess.run(
      [sys.executable, str(SZ_PATH), "--root", str(REPO_ROOT / "skills"), "--max-lines", "260", "--wide-args", "5"],
      capture_output=True, text=True, check=False,
    )
    self.assertEqual(res.returncode, 0, f"sz.py self-check failed:\n{res.stdout}\n{res.stderr}")
    self.assertIn("wide interfaces (>= 5 args): 0", res.stdout)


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

  def test_c_style_counting_excludes_comments_preserves_strings(self):
    src = """// top comment
/* block
   comment */
const url = "https://example.com//keep";
export function ok(a: number) { return url.length + a; }
"""
    lines, tpl = sz.count_text(".ts", src)
    self.assertEqual(lines, 2)
    self.assertGreater(tpl, 4.0)

  def test_wide_interface_detection_python_and_c_style(self):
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
export function wide(a: Map<string, number>, b: number, c: number, d: number, e: number) { return e; }
"""
    ts_wide = sz.find_wide_functions("m.ts", ".ts", ts_src, 5)
    self.assertEqual([(fn, n) for _, _, fn, n, _ in ts_wide], [("wide", 5)])

    rs_src = "pub fn ok(&self, a: i32, b: i32, c: i32, d: i32) -> i32 { a }\npub fn wide(&self, a: i32, b: i32, c: i32, d: i32, e: i32) -> i32 { e }\n"
    rs_wide = sz.find_wide_functions("m.rs", ".rs", rs_src, 5)
    self.assertEqual([(fn, n) for _, _, fn, n, _ in rs_wide], [("wide", 5)])

  def test_cli_max_lines_budget_pass_and_fail(self):
    with _temp_dir() as d:
      p = Path(d) / "a.py"
      p.write_text("x = 1\ny = 2\nz = x + y\n", encoding="utf-8")
      ok = subprocess.run([sys.executable, str(SZ_PATH), "--root", d, "--max-lines", "3"], capture_output=True, text=True)
      bad = subprocess.run([sys.executable, str(SZ_PATH), "--root", d, "--max-lines", "2"], capture_output=True, text=True)
      self.assertEqual(ok.returncode, 0)
      self.assertEqual(bad.returncode, 1)
      self.assertIn("FAIL:", bad.stderr)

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

      # Shrink keep.py (-1), delete drop.py (-2), add new untracked file (+2 with wide fn) => net -1
      (root / "keep.py").write_text("a = 1\nb = 2\n", encoding="utf-8")
      (root / "drop.py").unlink()
      (root / "added.py").write_text("def bloated(a, b, c, d, e):\n  return a\n", encoding="utf-8")

      res = subprocess.run(
        [sys.executable, str(SZ_PATH), "--root", d, "--diff", "main", "--wide-args", "5", "--max-diff", "0"],
        capture_output=True, text=True,
      )
      self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
      self.assertIn("total lines changes: -1", res.stdout)
      self.assertIn("added.py:1  bloated(5 args)", res.stdout)

      strict = subprocess.run(
        [sys.executable, str(SZ_PATH), "--root", d, "--diff", "main", "--max-diff", "-2"],
        capture_output=True, text=True,
      )
      self.assertEqual(strict.returncode, 1)
      self.assertIn("FAIL:", strict.stderr)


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
