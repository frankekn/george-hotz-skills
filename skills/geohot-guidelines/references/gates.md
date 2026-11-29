# Mechanical Complexity Gates

Executable patterns distilled from `tinygrad/tinygrad` and `tinygrad/custom_mec_public`. Add only the gates that target an observed failure mode in the target repository.

---

## 1. Effective LOC Budget & PR Diff Visibility

**Precedent:** `tinygrad/sz.py`, `.github/workflows/test.yml` (`MAX_LINE_COUNT`), `.github/workflows/szdiff.yml` (per-PR line & tokens/line table); `custom_mec_public/fw/derive_runs.py` (`DERIVE_BUDGET`).

**When to add:** Core modules grow steadily across PRs, or a binary/firmware/bundle has a strict size ceiling.

**Pattern:**
- Use the reusable GitHub Action (`uses: frankekn/george-hotz-skills@main`), or copy `scripts/sz.py` into the repo (e.g. `tools/sz.py`).
- Enforce an explicit upper bound in CI slightly above the current baseline, ratcheting downward after cleanups:
  ```bash
  python3 tools/sz.py --root src --max-lines 2500
  ```
- On PRs or staged commits, ratchet wide interfaces (`>= 5` args) so only **new or widened** functions fail CI without choking on legacy code (exempt unavoidable external callbacks with `sz: ignore-wide`):
  ```bash
  python3 tools/sz.py --root src --diff origin/main --wide-args 5 --fail-on-wide
  python3 tools/sz.py --staged --wide-args 5 --fail-on-wide
  ```

**Failure check:** Run with `--max-lines 1` and confirm exit code `1`.

---

## 2. Narrow-API & Purity Boundary Test

**Precedent:** `tinygrad/slopkernels/test/test_slopkernels.py` (`test_narrow_api_and_purity_boundary`).

**When to add:** A core or isolated subsystem keeps absorbing runtime helpers, cross-layer imports, or extra entrypoints.

**Pattern (Python AST test):**
```python
import ast
import pathlib
import unittest


class TestBoundary(unittest.TestCase):
  def test_narrow_api_and_purity(self):
    import mypkg.core as core
    self.assertEqual(set(core.__all__), {"build", "run"})

    forbidden = {"requests", "sqlalchemy", "os"}
    core_dir = pathlib.Path(core.__file__).resolve().parent
    for p in core_dir.rglob("*.py"):
      tree = ast.parse(p.read_text(encoding="utf-8"))
      for node in ast.walk(tree):
        if isinstance(node, ast.Import):
          for alias in node.names:
            self.assertNotIn(alias.name.split(".")[0], forbidden, f"{p}: forbidden import {alias.name}")
        elif isinstance(node, ast.ImportFrom) and node.module:
          self.assertNotIn(node.module.split(".")[0], forbidden, f"{p}: forbidden import {node.module}")
```

**Pattern (Node / TypeScript zero-dep `node --test` boundary check):**
```js
import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";

const FORBIDDEN = /^(next|react|prisma|node:fs|fs)\b/;
const IMPORT_RE = /^\s*import\s+.*?from\s+["']([^"']+)["']/gm;

test("core stays pure and only exposes index.ts", () => {
  const coreDir = path.resolve("src/core");
  for (const f of fs.readdirSync(coreDir).filter((n) => n.endsWith(".ts"))) {
    const src = fs.readFileSync(path.join(coreDir, f), "utf8");
    for (const [, mod] of src.matchAll(IMPORT_RE)) {
      assert.doesNotMatch(mod, FORBIDDEN, `${f}: forbidden import ${mod}`);
    }
  }
  const appFiles = fs.readdirSync(path.resolve("src/app")).filter((n) => n.endsWith(".ts"));
  for (const f of appFiles) {
    const src = fs.readFileSync(path.join("src/app", f), "utf8");
    for (const [, mod] of src.matchAll(IMPORT_RE)) {
      assert.doesNotMatch(mod, /\/core\/(?!index\b)/, `${f}: import core only via index (${mod})`);
    }
  }
});
```

For Go/Rust, enforce the same boundary with the ecosystem's own fast check (e.g. a Go `go list -f '{{.Imports}}'` test or Cargo crate/visibility boundaries).

**Failure check:** Add a unit test passing a temporary violating file/AST, or temporarily add a forbidden import and verify the test turns red.

---

## 3. Differential Parity with an Explicit `EXEMPT` Ledger

**Precedent:** `custom_mec_public/emu/` + `custom_mec_public/test/test_parity.py`.

**When to add:** Rewriting, simplifying, or porting an existing implementation where silent behavior drift is costly.

**Pattern:**
- Drive both the reference implementation and the replacement with the same inputs and compare observable outputs / state snapshots.
- Keep intentional divergences in one explicit dictionary (`EXEMPT`) with a one-line reason per key, never buried in prose comments:
  ```python
  EXEMPT = {
    "timestamp": "wall-clock field, checked separately for monotonicity",
  }

  def assert_parity(ref_state: dict, new_state: dict) -> None:
    keys = (set(ref_state) | set(new_state)) - set(EXEMPT)
    diffs = {k: (ref_state.get(k), new_state.get(k)) for k in sorted(keys) if ref_state.get(k) != new_state.get(k)}
    assert not diffs, f"state parity mismatch: {diffs}"
  ```
- Keep the suite fast (target `< 15s` with parallel workers) so agents actually run it on every edit.

**Failure check:** Perturb one non-exempt field in a test case and confirm `assert_parity` fails with the exact key diff.

---

## 4. Build-Time Static Invariant Gate

**Precedent:** `custom_mec_public/fw/derive_runs.py` (jump-target and computed-jump gates run on every `make`).

**When to add:** A specific bug class (bad build output, forbidden symbol, missing manifest entry, unsafe reference) can break production silently even when unit tests pass.

**Pattern:**
- Run a fast post-build inspection script directly inside the build/test target that parses the real artifact (ELF, bundle, schema, manifest) and exits non-zero with the offending symbol/address and exact fix hint.

**Failure check:** Feed a synthetic bad artifact into the gate function in unit tests and assert non-zero exit / raised error.

---

## 5. Minimal Operational `AGENTS.md`

**Precedent:** `tinygrad/AGENTS.md` (Geohot deleted the 2025 philosophy-style `AGENTS.md` in commit `e8bd432` and replaced it in `fdffc6c` with 6 lines of commands and real footguns).

**Template (target <= 15 lines):**
```markdown
# Notes

- Fast tests: `<fastest targeted test command with parallelism>`
- Typecheck: `<typecheck command>`
- Lint / gates: `<lint and sz.py / boundary gate commands>`
- Debugging / traces: read `<path/to/observability-doc.md>` (or `<debug CLI command>`)
- Footguns:
  - `<concrete environment constraint proven by a real failure>`
```

**Pruning rules:**
- Delete coding-philosophy paragraphs ("write clean code", "prefer simplicity"). Put those invariants in gates #1-#4.
- Delete formatting rules already enforced by `ruff` / `prettier` / `gofmt` / `rustfmt`.
- Keep every remaining line testable or directly tied to a real command, file, or failure.

---

## 6. Low-Overhead Delivery Hooks (CI, `pre-commit`, and Opt-In Agent Hook)

**Prefer delivery boundaries over per-edit hooks:** running a gate on every edit or pure Q&A turn wastes latency and risks forcing extra LLM turns mid-refactor.

1. **CI (zero local overhead):** add `uses: frankekn/george-hotz-skills@main` to GitHub Actions (ratchets new/widened wide interfaces on PRs and enforces optional `--max-lines` / `--max-diff`).
2. **`pre-commit` (~50ms only when code is staged):**
   ```yaml
   - repo: https://github.com/frankekn/george-hotz-skills
     rev: main
     hooks:
       - id: geohot-sz-staged
   ```
3. **Opt-in Agent `Stop` hook (never enable globally):** if a specific repo wants an advisory agent hook, guard it with a repo sentinel + ~5ms git fast-path so untouched turns never even start Python:
   ```bash
   #!/usr/bin/env bash
   [ -f .geohot-gate ] || exit 0
   git diff --quiet -- '*.py' '*.ts' '*.tsx' '*.js' '*.jsx' '*.go' '*.rs' '*.c' '*.h' && exit 0
   python3 /path/to/sz.py --diff HEAD --wide-args 5 --fail-on-wide || true  # advisory; drop '|| true' to block
   ```
