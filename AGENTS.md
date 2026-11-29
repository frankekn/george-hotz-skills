# Notes

- Run all tests: `python3 -m unittest discover -s tests -v`
- Run LOC & wide-interface gate: `python3 skills/geohot-guidelines/scripts/sz.py --root skills --max-lines 260 --wide-args 5 --fail-on-wide`
- Single source of truth: `skills/geohot-guidelines/` owns the skill, `sz.py`, and references. Do not duplicate prose guidelines into extra root copies.
- Any change to `skills/`, `action.yml`, `.pre-commit-hooks.yaml`, `evals/`, `.claude-plugin/`, `.cursor/rules/`, or READMEs must pass the unittest suite.
