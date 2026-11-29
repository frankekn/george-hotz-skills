---
name: geohot-guidelines
description: Install mechanical complexity gates (LOC/token budgets, narrow-API boundary tests, parity/invariant checks, minimal AGENTS.md) or run a measurement-first delete-first diff review and refactor. Use when tightening a repo's agent feedback loop, auditing or trimming AGENTS.md/CLAUDE.md, adding complexity or architecture tests, or reviewing or simplifying a branch or PR.
---

# geohot-guidelines

Enforce simplicity through **executable gates and observed output**, not prose slogans. Every run measures first, removes unneeded machinery before adding new layers, and proves claims with real command output.

Choose the mode matching the request:
- **Mode A (Harness Setup):** install mechanical complexity gates, add observability/parity checks, or trim `AGENTS.md` / `CLAUDE.md` to operational facts. Read [`references/gates.md`](references/gates.md).
- **Mode B (Delete-First Review & Refactor):** review a branch/PR diff, simplify existing code, or collapse abstractions/interfaces. Consult [`references/examples.md`](references/examples.md) for borderline calls.

## Measurement command

Run the bundled counter (zero external dependencies), where `<skill_dir>` is the directory containing this `SKILL.md` (add `--json` for machine-readable output):

```bash
python3 <skill_dir>/scripts/sz.py --root <src_dir> --wide-args 5
python3 <skill_dir>/scripts/sz.py --diff <base_ref> --wide-args 5 --fail-on-wide
python3 <skill_dir>/scripts/sz.py --staged --wide-args 5 --fail-on-wide
```

In `--diff` / `--staged` mode, `--wide-args` ratchets to **new or widened** functions only so legacy code does not flood the diff. Mark unavoidable external callback signatures with `sz: ignore-wide` on the signature or preceding line.

If `<skill_dir>/scripts/sz.py` is not present (single-file install), fall back to `git diff --stat <base_ref>` plus a quick AST/grep scan for functions with `>= 5` parameters.

---

## Mode A: Harness Setup

1. **Measure the current feedback loop.** Run the repo's existing test, typecheck, and lint commands; record exact commands and runtime. Run `sz.py --root <src_dir> --wide-args 5` to establish effective LOC, tokens/line, and wide-interface baselines.
   - *Done when:* baseline LOC, wide-interface count, and timed verification commands come from real runs.
2. **Pick only missing, high-leverage gates.** Select from [`references/gates.md`](references/gates.md) based on observed repo risks:
   - **LOC / size budget:** add `sz.py --max-lines` or a build-size check when core modules drift upward.
   - **Narrow-API & purity test:** add an AST or static import/export test when modules leak internals or cross boundaries.
   - **Differential parity / static invariant gate:** add a reference-vs-replacement state check with explicit `EXEMPT` entries, or a build-time invariant scan for recurring bug classes.
   - **Scriptable observability:** expose a CLI/JSON trace or `DEBUG` switch when debugging relies on guessing.
   - *Done when:* each chosen gate maps to an observed risk in the repo rather than speculative boilerplate.
3. **Implement and prove red-to-green.** Add the gate to the normal test or CI entrypoint, confirm it fails on a deliberate violation (via a unit test of the gate or a temporary check), and confirm it passes cleanly on head.
   - *Done when:* every new gate runs inside the standard verification command and passes on head.
4. **Trim `AGENTS.md` / `CLAUDE.md` to operational facts.** Delete philosophy essays and style rules already enforced by linters/formatters. Keep only: (a) fastest test, typecheck, lint, and gate commands, (b) pointers to real debug/observability docs or CLIs, and (c) concrete environment footguns proven by past incidents.
   - *Done when:* every remaining line runs a command, points to a real file/tool, or prevents a documented failure mode.

---

## Mode B: Delete-First Review & Refactor

1. **Measure before judging.** Run `sz.py --diff <base_ref> --wide-args 5` (or `--root <dir>` for existing code). Record net effective LOC delta, tokens/line shifts, newly added files/classes/flags, and every function with `>= 5` parameters.
   - *Done when:* the file-level delta table and wide-interface list come from command output.
2. **Audit every addition against callers and invariants.** For each new layer (manager/handler/factory/adapter/config flag), duplicated source of truth + reconciler, or wide interface:
   - Search callers across the repo with `rg` before deleting or collapsing.
   - **Inline or delete** single-caller abstractions unless they guard a named invariant (auth, money, data integrity, lifecycle, IO boundary, or public API compatibility).
   - **Collapse** duplicated logic + dispatcher into one source of truth while preserving exact error types and edge-case semantics.
   - **Fix wide boundaries** (`>= 5` args) by splitting responsibilities or passing an existing domain value; keep width visible rather than sweeping arguments into an untyped options/`**kwargs` bag.
   - *Done when:* every kept abstraction has either `>= 2` real callers or a named invariant, and every deletion has zero dangling callers.
3. **Prove behavior with observed values.** Run the smallest real test or repro against the modified code and inspect actual inputs/outputs instead of inferring from reading.
   - *Done when:* every correctness or safety claim is backed by command output on the current head, or explicitly marked unverified with the blocker.
4. **Promote recurring leaks into a gate.** If the review exposed a repeatable failure mode (boundary leak, line bloat, silent assumption), propose or install a Mode A mechanical gate rather than adding prose rules.

---

## Required Output

End every run with three short blocks:
1. **Measured delta:** exact `sz.py` totals / net diff and flagged wide-interface count.
2. **Decisions:** what was deleted, collapsed, or gated, plus the caller count or named invariant for any kept abstraction.
3. **Verification:** exact commands run and observed results (or explicit unverified items with blockers).
