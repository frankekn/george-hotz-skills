# Using this repo with Cursor

This project includes a **Cursor project rule** so the George Hotz–inspired guidelines apply automatically when you work here.

## In this repository

1. Open the folder in Cursor.
2. The rule [`.cursor/rules/geohot-guidelines.mdc`](.cursor/rules/geohot-guidelines.mdc) is committed with `alwaysApply: true`, so you do not need extra installation steps.
3. In Cursor, you can confirm it under **Settings → Rules** (or the project rules UI), where `geohot-guidelines` should appear.

## Use the same guidelines in another project

**Cursor (recommended):** Copy `.cursor/rules/geohot-guidelines.mdc` into that project's `.cursor/rules/` directory (create the folders if needed). Adjust or merge with existing rules as you like.

**Other tools:** For Codex, copy [`AGENTS.md`](AGENTS.md). If a stack only supports a generic root instruction file, copy [`CLAUDE.md`](CLAUDE.md) into that project instead (or merge its contents into your existing instructions).

## Optional: personal Agent Skills

If you want the same content as a reusable skill under `~/.cursor/skills`, use [`skills/geohot-guidelines/SKILL.md`](skills/geohot-guidelines/SKILL.md). You can copy or symlink it into your personal skills directory; use whatever layout you use for other skills.

## Claude Code vs Cursor

- **Codex:** Use [`AGENTS.md`](AGENTS.md) as the root repository instruction file.
- **Claude Code:** Install via the plugin marketplace and [`README.md`](README.md) instructions; the plugin exposes the skill from this repo. Per-project use can also rely on `CLAUDE.md`.
- **Cursor:** Use the committed `.cursor/rules/` file as described above. Cursor does not read `.claude-plugin/` or `CLAUDE.md` by default.

## For contributors

When you change the four principles, keep **[`AGENTS.md`](AGENTS.md)**, **[`CLAUDE.md`](CLAUDE.md)**, and **[`.cursor/rules/geohot-guidelines.mdc`](.cursor/rules/geohot-guidelines.mdc)** in sync. If the published skill/plugin text should match, update **[`skills/geohot-guidelines/SKILL.md`](skills/geohot-guidelines/SKILL.md)** as well.
