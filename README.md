# George Hotz–Inspired Coding Skills & Complexity Gates

> Executable complexity gates and measurement-first, delete-first review workflows for coding agents — distilled from how George Hotz (`geohot`) actually runs [`tinygrad`](https://github.com/tinygrad/tinygrad) and [`custom_mec_public`](https://github.com/tinygrad/custom_mec_public), not just his talks.
>
> For **Claude Code**, **Codex**, **Cursor**, and any Agent Skills–compatible harness.

English | [简体中文](./README.zh.md)

**Unofficial.** Not affiliated with, authored by, or endorsed by George Hotz, tinygrad, or comma.ai.

---

## Why prose guidelines fail (evidence from `tinygrad`)

Prompting an agent with "keep code simple" or "avoid over-abstraction" barely moves its behavior. George Hotz tested that himself in `tinygrad/AGENTS.md`:

- **2025-05-20 (`9389edf`):** added a philosophy-style `AGENTS.md` (*"focused on beauty and minimalism. Every line must earn its keep... 10 lines can have the impact of 1000"*).
- **2026-02-14 (`e8bd432`):** deleted that philosophy `AGENTS.md` entirely.
- **2026-07-08 (`fdffc6c`) onward:** rebuilt `tinygrad/AGENTS.md` as 6 lines of concrete commands (`pytest -n12`, `mypy`, `ruff`), a pointer to `tinygrad/viz/README.md`, and two real environment footguns — zero slogans.
- Meanwhile [`tinygrad/custom_mec_public`](https://github.com/tinygrad/custom_mec_public) has **no `AGENTS.md` at all**.

What actually enforces simplicity across both repositories is **mechanical gates + fast observability**:

| Principle | How `tinygrad` / `custom_mec_public` actually enforce it |
|---|---|
| Complexity & LOC budget | [`sz.py`](https://github.com/tinygrad/tinygrad/blob/master/sz.py) + CI `MAX_LINE_COUNT` + per-PR [`szdiff.yml`](https://github.com/tinygrad/tinygrad/blob/master/.github/workflows/szdiff.yml); `custom_mec`'s [`fw/derive_runs.py`](https://github.com/tinygrad/custom_mec_public/blob/master/fw/derive_runs.py) (`DERIVE_BUDGET` fails the build). |
| Narrow interfaces & purity | [`slopkernels/test/test_slopkernels.py`](https://github.com/tinygrad/tinygrad/blob/master/slopkernels/test/test_slopkernels.py) (`test_narrow_api_and_purity_boundary`) parses the AST to lock `__all__`, forbid cross-layer imports, and verify the single caller. |
| Observe, never guess | [`tinygrad/viz/README.md`](https://github.com/tinygrad/tinygrad/blob/master/tinygrad/viz/README.md) (`VIZ=1`, `viz.cli --json`, `DEBUG=3..7`), `process-replay`, and `custom_mec`'s 15s Unicorn differential parity suite ([`test/test_parity.py`](https://github.com/tinygrad/custom_mec_public/blob/master/test/test_parity.py)) with explicit `EXEMPT` ledgers. |
| Minimal agent instructions | Style lives in `ruff`/`mypy`; `AGENTS.md` only holds fast verification commands, debug tool entrypoints, and proven footguns. |

---

## What this skill does

Instead of pasting philosophy paragraphs into every repo, [`skills/geohot-guidelines/SKILL.md`](skills/geohot-guidelines/SKILL.md) runs two concrete workflows backed by a bundled zero-dependency measurement tool ([`scripts/sz.py`](skills/geohot-guidelines/scripts/sz.py)) and gate templates ([`references/gates.md`](skills/geohot-guidelines/references/gates.md), [`references/examples.md`](skills/geohot-guidelines/references/examples.md)):

1. **Mode A — Harness Setup:**
   - Times existing test/typecheck/lint commands and baselines effective LOC, tokens/line, and wide functions (`>= 5` args).
   - Installs only the missing high-leverage gates that match observed risks (LOC/size budget, AST/static boundary test, differential parity with explicit `EXEMPT` entries, or build-time static invariant check) and verifies each gate fails red on a violation.
   - Trims `AGENTS.md` / `CLAUDE.md` down to executable commands, debug entrypoints, and concrete footguns.
2. **Mode B — Delete-First Review & Refactor:**
   - Runs `sz.py --diff <base>` and `--wide-args 5` before judging prose.
   - Audits every new layer/flag/wrapper against `rg` caller counts: deletes or inlines single-caller abstractions unless they guard a named invariant, collapses duplicated truth without drifting error types, and fixes wide boundaries without hiding them in an options/`**kwargs` bag.
   - Requires observed command output for behavior claims, and promotes recurring leaks into a Mode A gate.

---

## Layout

```
skills/geohot-guidelines/
  SKILL.md                 # two executable modes + required output contract
  scripts/sz.py            # zero-dep effective LOC, tok/line, git diff/staged ratchet, wide-arg scanner (--json)
  references/gates.md      # 6 gate patterns (CI, pre-commit, opt-in hook, Python + TS/JS AST boundaries)
  references/examples.md   # before/after refactoring calls (semantics-verified)
action.yml                 # reusable composite GitHub Action (5-line CI integration)
.pre-commit-hooks.yaml     # staged-only wide-interface ratchet hook (~50ms on code commits only)
evals/
  cases.json               # 3 unprompted benchmark fixtures covering Mode A & Mode B
  run_eval.py              # zero-dep materializer, deterministic grader, and parallel A/B runner (--workers)
.cursor/rules/
  geohot-guidelines.mdc    # concise operational checks for Cursor
.claude-plugin/            # Claude Code plugin & marketplace manifests
.github/workflows/ci.yml   # runs unittest and dogfoods ./ action.yml on push and PRs
AGENTS.md                  # this repo's own 4-line operational AGENTS.md
tests/test_repo.py         # zero-dep unittest suite validating sz.py, action.yml, manifests, evals, examples
```

---

## Integrate into a project (zero local slowdown)

Enforce gates at **delivery boundaries** (CI and `pre-commit`) rather than hooking every edit or Q&A turn — avoids both local latency and wasted LLM retry loops mid-refactor.

### 1. GitHub Actions (5 lines, ratchets legacy repos cleanly)

```yaml
- uses: frankekn/george-hotz-skills@main
  with:
    root: src
    max-lines: "2500"       # optional total effective LOC ceiling
    wide-args: "5"          # on PRs, flags only NEW or WIDENED >=5-arg functions
    fail-on-wide: "true"    # block PRs that add wide interfaces (exempt with `sz: ignore-wide`)
```

### 2. `pre-commit` (only runs when code files are staged, ~50ms)

Add to `.pre-commit-config.yaml`:

```yaml
- repo: https://github.com/frankekn/george-hotz-skills
  rev: main
  hooks:
    - id: geohot-sz-staged
```

Checks staged changes only (`--diff HEAD --staged --wide-args 5 --fail-on-wide`) — unstaged drafts in your working tree are ignored, and non-code commits skip the hook completely.

### 3. Install the Agent Skill (Claude Code / Codex / Cursor)

Install the full `skills/geohot-guidelines/` directory so `scripts/sz.py` and `references/` are available alongside `SKILL.md`. Agent `Stop` hooks are **not** enabled by default in the plugin; see [`references/gates.md`](skills/geohot-guidelines/references/gates.md) for an opt-in sentinel + 5ms git fast-path template.

- **Claude Code (plugin):**
  ```text
  /plugin marketplace add frankekn/george-hotz-skills
  /plugin install george-hotz-skills@george-hotz-skills
  ```
- **Claude Code / Codex / Cursor (Skills CLI or symlink):**
  ```bash
  npx skills add frankekn/george-hotz-skills
  ```
  Or clone once and symlink `skills/geohot-guidelines/` into `~/.claude/skills/`, `~/.agents/skills/`, `~/.codex/skills/`, or `~/.cursor/skills/`.
- **Cursor project rule (optional):** copy [`.cursor/rules/geohot-guidelines.mdc`](.cursor/rules/geohot-guidelines.mdc) into `.cursor/rules/`.

### 4. Standalone `sz.py` CLI

```bash
# Baseline effective LOC, token density, and >=5-arg functions (--json for scripting)
python3 skills/geohot-guidelines/scripts/sz.py --root src --wide-args 5 --json

# Enforce a hard CI line ceiling
python3 skills/geohot-guidelines/scripts/sz.py --root src --max-lines 2500

# Ratchet a PR diff against main (only new/widened >=5-arg functions fail)
python3 skills/geohot-guidelines/scripts/sz.py --root src --diff main --wide-args 5 --fail-on-wide

# Check only staged changes before committing
python3 skills/geohot-guidelines/scripts/sz.py --staged --wide-args 5 --fail-on-wide
```

Supports `.py`, `.c`, `.h`, `.cc`, `.cpp`, `.hpp`, `.js`, `.jsx`, `.ts`, `.tsx`, `.mjs`, `.cjs`, `.go`, and `.rs` with zero third-party packages. Exempt unavoidable external callback signatures with `sz: ignore-wide` on the signature or preceding line.

---

## Isolated A/B benchmark & verification

Measured on isolated `codex exec` (`gpt-6.2-astra`, user config / hooks / plugins / global `AGENTS.md` disabled) across the 3 unprompted fixtures in [`evals/cases.json`](evals/cases.json):

| Case | Baseline (no skill) | Treatment (with skill) | `sz.py` runs (B / T) | Key observed difference |
|---|---:|---:|---:|---|
| `unprompted_pr_review` (Mode B) | 5/5 PASS | 5/5 PASS | 0 / 18 | Both cleaned PR; treatment cut `app.py` further (`-15` vs `-12` effective lines). |
| `improve_agent_workflow` (Mode A) | **4/8 FAIL** | **8/8 PASS** | 0 / 25 | Baseline grew `AGENTS.md` to 19 lines of prose + separate Makefile; treatment trimmed `AGENTS.md` to 4 lines and put boundary + size gates into `unittest`. |
| `feature_without_bloat` (Mode B) | **3/6 FAIL** | **6/6 PASS** | 0 / 18 | Baseline kept 2 single-caller wrappers + dead branch (`billing.py` 26 lines, `+9`, 3 classes); treatment added `send_invoice` at `-1` net diff (16 lines, 1 class). |
| **Total** | **12/19 (1/3 PASS)** | **19/19 (3/3 PASS)** | **0 / 61** | |

Reproduce locally:

```bash
# Self-tests & LOC gate
python3 -m unittest discover -s tests -v
python3 skills/geohot-guidelines/scripts/sz.py --root skills --max-lines 260 --wide-args 5 --fail-on-wide

# Run isolated A/B comparison (--workers 3 runs cases in parallel)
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
