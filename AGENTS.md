# Notes

- Run all tests: `python3 -m unittest discover -s tests -v`
- Check script LOC & wide-interface gate: `python3 skills/geohot-guidelines/scripts/sz.py --root skills --max-lines 260 --wide-args 5`
- Single source of truth: `skills/geohot-guidelines/` owns the skill, scripts, and references. Do not duplicate prose guidelines into extra root copies.
- Any change to `skills/`, `.claude-plugin/`, or `.cursor/rules/` must pass the unittest suite (manifest sync, link integrity, skill size budget, and example parity).
