# George Hotz–Inspired Coding Skills & Complexity Gates

[![CI](https://github.com/frankekn/george-hotz-skills/actions/workflows/ci.yml/badge.svg)](https://github.com/frankekn/george-hotz-skills/actions/workflows/ci.yml)

> Executable complexity gates and measurement-first, delete-first review workflows for coding agents — distilled from how George Hotz (`geohot`) actually runs [`tinygrad`](https://github.com/tinygrad/tinygrad) and [`custom_mec_public`](https://github.com/tinygrad/custom_mec_public), not just his talks.
>
> Works with **GitHub Actions**, **`pre-commit`**, **Claude Code**, **Codex**, **Cursor**, and any Agent Skills–compatible harness.

English | [简体中文](./README.zh.md)

**Unofficial.** Not affiliated with, authored by, or endorsed by George Hotz, tinygrad, or comma.ai.

---

## Quick Start (5-minute integration, zero local slowdown)

Enforce gates at **delivery boundaries** (CI and `pre-commit`) plus on-demand agent workflows — never by blocking every edit or pure Q&A turn. If you want to test the delete-first review or complexity audit on a sample file before wiring CI or local hooks, you can [run George Hotz Coding Gates in your browser](https://socialistic.ai/en/skill/george-hotz-skills-b5e92d?utm_source=github&utm_medium=readme&utm_campaign=20261213-static-page-skill-creators&utm_content=hyperlink) directly.

### 1. GitHub Actions — 5 lines, ratchets legacy repos cleanly

Add to `.github/workflows/complexity.yml` (uses [`action.yml`](action.yml)):

```yaml
- uses: actions/checkout@v6
  with:
    fetch-depth: 0
- uses: frankekn/george-hotz-skills@main
  with:
    root: src
    max-lines: "2500"       # optional total effective LOC ceiling
    wide-args: "5"          # on PRs, flags only NEW or WIDENED >=5-arg functions
    fail-on-wide: "true"    # block PRs adding wide interfaces (exempt via `sz: ignore-wide`)
```

### 2. `pre-commit` — staged code only (~50ms, 0ms on non-code commits)

Add to `.pre-commit-config.yaml` (uses [`.pre-commit-hooks.yaml`](.pre-commit-hooks.yaml)):

```yaml
- repo: https://github.com/frankekn/george-hotz-skills
  rev: main
  hooks:
    - id: geohot-sz-staged
```

Checks only git-staged changes (`--diff HEAD --staged --wide-args 5 --fail-on-wide`). Unstaged drafts in your working tree are ignored, and commits without code files skip the hook completely.

### 3. Coding Agent Skill (Claude Code / Codex / Cursor)

Install the full [`skills/geohot-guidelines/`](skills/geohot-guidelines/SKILL.md) folder so `scripts/sz.py` and `references/` are available alongside `SKILL.md`:

- **Claude Code (plugin):**
  ```text
  /plugin marketplace add frankekn/george-hotz-skills
  /plugin install george-hotz-skills@george-hotz-skills
  ```
- **Claude Code / Codex / Cursor (Skills CLI):**
  ```bash
  npx skills add frankekn/george-hotz-skills
  ```
- **Manual symlink:** clone once and symlink `skills/geohot-guidelines/` into `~/.claude/skills/`, `~/.agents/skills/`, `~/.codex/skills/`, or `~/.cursor/skills/`.
- **Cursor project rule (optional):** copy [`.cursor/rules/geohot-guidelines.mdc`](.cursor/rules/geohot-guidelines.mdc) into `.cursor/rules/`.

> **Why no default Agent `Stop` hook?** Locally, `git diff --quiet` takes ~5ms and `sz.py --diff HEAD` takes ~50ms, but an always-on stop hook that blocks mid-refactor triggers an extra LLM turn (+10–30s and thousands of tokens). Delivery gates stay on CI and `pre-commit`; if a specific repo wants an opt-in advisory stop hook guarded by a sentinel file and 5ms git fast-path, copy the template in [`references/gates.md`](skills/geohot-guidelines/references/gates.md).

---

## Isolated A/B Benchmark Results

Measured on isolated `codex exec` (`gpt-6.2-astra`, user config / hooks / plugins / global `AGENTS.md` disabled) across the 3 unprompted fixtures in [`evals/cases.json`](evals/cases.json):

| Case | Baseline (no skill) | Treatment (with skill) | `sz.py` runs (B / T) | Key observed difference |
|---|---:|---:|---:|---|
| `unprompted_pr_review` (Mode B) | 5/5 PASS | 5/5 PASS | 0 / 18 | Both cleaned the PR; treatment cut `app.py` further (`-15` vs `-12` effective lines). |
| `improve_agent_workflow` (Mode A) | **4/8 FAIL** | **8/8 PASS** | 0 / 25 | Baseline expanded `AGENTS.md` to 19 lines of prose + a separate Makefile; treatment trimmed `AGENTS.md` to 4 lines and put boundary + size gates into `unittest`. |
| `feature_without_bloat` (Mode B) | **3/6 FAIL** | **6/6 PASS** | 0 / 18 | Baseline kept 2 single-caller wrappers + a dead branch (`billing.py` 26 lines, `+9`, 3 classes); treatment added `send_invoice` at `-1` net diff (16 lines, 1 class). |
| **Total** | **12/19 (1/3 PASS)** | **19/19 (3/3 PASS)** | **0 / 61** | |

---

## Why mechanical gates instead of prose (evidence from `tinygrad`)

Prompting an agent with "keep code simple" or "avoid over-abstraction" barely moves its behavior. George Hotz tested that himself in `tinygrad/AGENTS.md`:

- **2025-05-20 (`9389edf`):** added a philosophy-style `AGENTS.md` (*"focused on beauty and minimalism. Every line must earn its keep... 10 lines can have the impact of 1000"*).
- **2026-02-14 (`e8bd432`):** deleted that philosophy `AGENTS.md` entirely.
- **2026-07-08 (`fdffc6c`) onward:** rebuilt `tinygrad/AGENTS.md` as 6 lines of concrete commands (`pytest -n12`, `mypy`, `ruff`), a pointer to `tinygrad/viz/README.md`, and two real environment footguns — zero slogans.
- Meanwhile [`tinygrad/custom_mec_public`](https://github.com/tinygrad/custom_mec_public) has **no `AGENTS.md` at all**.

| Principle | How `tinygrad` / `custom_mec_public` actually enforce it |
|---|---|
| Complexity & LOC budget | [`sz.py`](https://github.com/tinygrad/tinygrad/blob/master/sz.py) + CI `MAX_LINE_COUNT` + per-PR [`szdiff.yml`](https://github.com/tinygrad/tinygrad/blob/master/.github/workflows/szdiff.yml); `custom_mec`'s [`fw/derive_runs.py`](https://github.com/tinygrad/custom_mec_public/blob/master/fw/derive_runs.py) (`DERIVE_BUDGET` fails the build). |
| Narrow interfaces & purity | [`slopkernels/test/test_slopkernels.py`](https://github.com/tinygrad/tinygrad/blob/master/slopkernels/test/test_slopkernels.py) (`test_narrow_api_and_purity_boundary`) parses the AST to lock `__all__`, forbid cross-layer imports, and verify the single caller. |
| Observe, never guess | [`tinygrad/viz/README.md`](https://github.com/tinygrad/tinygrad/blob/master/tinygrad/viz/README.md) (`VIZ=1`, `viz.cli --json`, `DEBUG=3..7`), `process-replay`, and `custom_mec`'s 15s Unicorn differential parity suite ([`test/test_parity.py`](https://github.com/tinygrad/custom_mec_public/blob/master/test/test_parity.py)) with explicit `EXEMPT` ledgers. |
| Minimal agent instructions | Style lives in `ruff`/`mypy`; `AGENTS.md` only holds fast verification commands, debug tool entrypoints, and proven footguns. |

---

## How the skill works

[`skills/geohot-guidelines/SKILL.md`](skills/geohot-guidelines/SKILL.md) runs two workflows with explicit completion criteria and a required three-part output (`Measured delta`, `Decisions`, `Verification`):

1. **Mode A — Harness Setup** (loads [`references/gates.md`](skills/geohot-guidelines/references/gates.md)):
   - Times existing test/typecheck/lint commands and baselines effective LOC, tokens/line, and wide functions (`>= 5` args).
   - Adds only missing high-leverage gates (LOC budget, Python AST or Node/TS import boundary test, differential parity with explicit `EXEMPT` entries, or build-time static invariant check) and proves each fails red on a violation.
   - Trims `AGENTS.md` / `CLAUDE.md` to operational commands, debug entrypoints, and proven footguns.
2. **Mode B — Delete-First Review & Refactor** (loads [`references/examples.md`](skills/geohot-guidelines/references/examples.md)):
   - Runs `sz.py --diff <base> --wide-args 5` before judging prose.
   - Audits every new layer/flag/wrapper against `rg` caller counts: deletes single-caller abstractions unless they guard a named invariant, collapses duplicated truth while keeping exact error types, and fixes wide boundaries without hiding them in untyped options/`**kwargs` bags.
   - Backs every behavior claim with real command output, and promotes recurring leaks into a Mode A gate.

---

## Reference: `action.yml` & `sz.py` CLI

### GitHub Action inputs ([`action.yml`](action.yml))

| Input | Default | Purpose |
|---|---|---|
| `root` | `.` | File or directory to scan (run separate steps to budget core vs. outer directories). |
| `max-lines` | `""` | Optional hard ceiling on total effective LOC under `root`. |
| `max-diff` | `""` | Optional hard ceiling on net effective LOC delta on PRs (e.g. `0`). |
| `wide-args` | `"5"` | Threshold for flagging wide functions (set `""` to disable). |
| `fail-on-wide` | `"false"` | Fail CI on flagged wide interfaces (ratcheted to **new/widened only** on PRs). |
| `exclude` | `""` | Comma-separated extra directory names to ignore. |
| `base-ref` | `""` | Explicit git ref to diff against (defaults to `origin/<base_ref>` on `pull_request`). |

### Standalone `sz.py` CLI ([`scripts/sz.py`](skills/geohot-guidelines/scripts/sz.py))

Zero third-party dependencies (Python 3.10+ stdlib). Supports `.py`, `.c`, `.h`, `.cc`, `.cpp`, `.hpp`, `.js`, `.jsx`, `.ts`, `.tsx`, `.mjs`, `.cjs`, `.go`, and `.rs`.

```bash
# Scan effective LOC (excludes comments/docstrings), token density, and >=5-arg functions
python3 skills/geohot-guidelines/scripts/sz.py --root src --wide-args 5 --json

# Enforce a hard line ceiling and zero wide interfaces
python3 skills/geohot-guidelines/scripts/sz.py --root src --max-lines 2500 --wide-args 5 --fail-on-wide

# Ratchet a PR diff against main (only new or widened >=5-arg functions fail)
python3 skills/geohot-guidelines/scripts/sz.py --root src --diff main --wide-args 5 --fail-on-wide

# Check only staged index changes (ignores unstaged working-tree edits)
python3 skills/geohot-guidelines/scripts/sz.py --staged --wide-args 5 --fail-on-wide
```

Sample output:

```text
Name             Lines  Diff  Tok/Line  Diff
---------------  -----  ----  --------  ----
src/billing.py      16    -1       8.6  -0.3

total lines changes: -1

new/widened wide interfaces (>= 5 args): 0
```

- **Smart parameter counting:** ignores Python `self`/`cls`, Rust `&self`/`&mut self`, C `void`, nested generics (`Map<string, number>`), and destructured React/TS props objects (`Card({ a, b, c, d, e }: Props)` counts as 1 arg).
- **Single-site exemption:** place `sz: ignore-wide` in a comment on the function signature line or the line immediately above it for unavoidable external callback signatures.

---

## Layout

```
skills/geohot-guidelines/
  SKILL.md                 # two executable modes + required output contract
  scripts/sz.py            # zero-dep effective LOC, tok/line, git diff/staged ratchet, wide-arg scanner (--json)
  references/gates.md      # 6 gate patterns (CI, pre-commit, opt-in hook, Python + TS/JS AST boundaries)
  references/examples.md   # before/after refactoring calls (semantics-verified)
action.yml                 # reusable composite GitHub Action
.pre-commit-hooks.yaml     # staged-only wide-interface ratchet hook
evals/
  cases.json               # 3 unprompted benchmark fixtures (Mode A & Mode B)
  run_eval.py              # zero-dep materializer, deterministic grader, parallel A/B runner (--workers)
.cursor/rules/
  geohot-guidelines.mdc    # concise operational checks for Cursor
.claude-plugin/            # Claude Code plugin & marketplace manifests
.github/workflows/ci.yml   # runs unittest and dogfoods ./ action.yml
AGENTS.md                  # this repo's concise operational AGENTS.md
tests/test_repo.py         # zero-dep unittest suite (sz.py, action.yml, links, manifests, evals, examples)
```

---

## Local Verification & Running Evals

```bash
# Run self-tests & skill complexity gate
python3 -m unittest discover -s tests -v
python3 skills/geohot-guidelines/scripts/sz.py --root skills --max-lines 260 --wide-args 5 --fail-on-wide

# Inspect or materialize eval fixtures
python3 evals/run_eval.py --list
python3 evals/run_eval.py --materialize ~/.local/state/geohot-eval-fixtures

# Run isolated A/B comparison (--workers 3 runs cases in parallel; uses ~/.local/state, never /tmp)
python3 evals/run_eval.py --workers 3 --runner 'codex exec --ephemeral --ignore-user-config --ignore-rules -c features.hooks=false -c features.plugins=false -c skills.include_instructions=false -c project_doc_max_bytes=0 -s workspace-write -C {cwd} - < {prompt_file}'
```

---

## Attribution

Grounded in public code and statements by George Hotz and the tinygrad contributors:

- [`tinygrad/tinygrad`](https://github.com/tinygrad/tinygrad) (`AGENTS.md` history, `sz.py`, `.github/workflows/szdiff.yml`, `slopkernels/test/test_slopkernels.py`, `tinygrad/viz/README.md`)
- [`tinygrad/custom_mec_public`](https://github.com/tinygrad/custom_mec_public) (`fw/derive_runs.py`, `test/test_parity.py`, `docs/STATUS.md`, `docs/EMULATOR.md`)
- [Commoditizing the Petaflop — George Hotz, Latent Space](https://www.latent.space/p/geohot)
- [George Hotz — Lex Fridman Podcast #387 (transcript)](https://lexfridman.com/george-hotz-3-transcript/)

## License

MIT — see [LICENSE](LICENSE).
