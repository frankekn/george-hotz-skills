#!/usr/bin/env python3
"""Effective LOC, token density, git diff budget, and wide-interface checker.

Zero third-party dependencies. Inspired by tinygrad's sz.py and custom_mec's
build-time budget gates.
"""
from __future__ import annotations

import argparse, ast, io, os, re, subprocess, sys, token, tokenize
from pathlib import Path

PY_EXTS = {".py"}
C_STYLE_EXTS = {".c", ".h", ".cc", ".cpp", ".hpp", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs"}
SUPPORTED_EXTS = PY_EXTS | C_STYLE_EXTS
DEFAULT_EXCLUDES = {
  ".git", "node_modules", "dist", "build", ".next", "target", "vendor",
  "__pycache__", ".venv", "venv", "autogen", ".tox", ".mypy_cache", ".ruff_cache",
}
PY_TOKEN_TYPES = {token.OP, token.NAME, token.NUMBER, token.STRING}
C_COMMENT_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*[\s\S]*?\*/')
C_TOKEN_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|`(?:\\.|[^`\\])*`|\b\w+\b|[^\s\w]')
C_FUNC_RE = re.compile(
  r"(?:^|[;\s}])(?:export\s+)?(?:default\s+)?(?:async\s+)?"
  r"(?:(?:function|fn|func)\s+(?P<kw_name>[A-Za-z_]\w*)\s*(?:<[^>{}()]*>)?|"
  r"(?:const|let|var)\s+(?P<arrow_name>[A-Za-z_]\w*)\s*=\s*(?:async\s+)?|"
  r"(?:static\s+|inline\s+|extern\s+|pub(?:\([^)]*\))?\s+)*(?:[A-Za-z_][\w:*&<>\[\]]*\s+)+(?P<c_name>[A-Za-z_]\w*)\s*)"
  r"\(",
  re.MULTILINE,
)
C_NON_FUNC_NAMES = {"if", "for", "while", "switch", "catch", "return", "sizeof", "typeof"}


def _is_py_docstring(tok: tokenize.TokenInfo) -> bool:
  return tok.type == token.STRING and tok.string.startswith(('"""', "'''")) and tok.line.strip().startswith(('"""', "'''"))


def _strip_c_comments(text: str) -> str:
  return C_COMMENT_RE.sub(lambda m: ("\n" * m.group(0).count("\n")) if m.group(0).startswith("/") else m.group(0), text)


def count_text(ext: str, text: str) -> tuple[int, float]:
  """Return (effective_lines, tokens_per_line) for supported source text."""
  if not text.strip(): return 0, 0.0
  if ext in PY_EXTS:
    try:
      toks = [t for t in tokenize.generate_tokens(io.StringIO(text).readline) if t.type in PY_TOKEN_TYPES and not _is_py_docstring(t)]
    except (tokenize.TokenError, IndentationError):
      lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
      return len(lines), (sum(len(C_TOKEN_RE.findall(ln)) for ln in lines) / len(lines)) if lines else 0.0
    line_nums = {ln for t in toks for ln in range(t.start[0], t.end[0] + 1)}
    return len(line_nums), (len(toks) / len(line_nums)) if line_nums else 0.0
  tok_lines = [C_TOKEN_RE.findall(ln) for ln in _strip_c_comments(text).splitlines()]
  nonempty = [t for t in tok_lines if t]
  return len(nonempty), (sum(len(t) for t in nonempty) / len(nonempty)) if nonempty else 0.0


def _split_top_level_args(param_str: str) -> list[str]:
  args, depth, cur = [], 0, []
  deltas = {"(": 1, "[": 1, "{": 1, "<": 1, ")": -1, "]": -1, "}": -1, ">": -1}
  for ch in param_str:
    if ch in deltas:
      depth = max(0, depth + deltas[ch])
      cur.append(ch)
    elif ch == "," and depth == 0:
      if part := "".join(cur).strip(): args.append(part)
      cur = []
    else:
      cur.append(ch)
  if tail := "".join(cur).strip(): args.append(tail)
  return [a for a in args if a not in {"void", "self", "&self", "&mut self"}]


def find_wide_functions(relpath: str, ext: str, text: str, min_args: int) -> list[tuple[str, int, str, int, bool]]:
  """Return [(relpath, lineno, func_name, arg_count, has_kwargs)] for functions with >= min_args."""
  found: list[tuple[str, int, str, int, bool]] = []
  if ext in PY_EXTS:
    try: tree = ast.parse(text)
    except SyntaxError: return found
    def walk(node: ast.AST, in_class: bool) -> None:
      for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.ClassDef):
          walk(child, True)
        elif isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
          pos = list(child.args.posonlyargs) + list(child.args.args)
          if in_class and pos and pos[0].arg in {"self", "cls"}: pos = pos[1:]
          n_args = len(pos) + len(child.args.kwonlyargs)
          if n_args >= min_args: found.append((relpath, child.lineno, child.name, n_args, child.args.kwarg is not None))
          walk(child, False)
        else:
          walk(child, in_class)
    walk(tree, False)
    return found

  cleaned = _strip_c_comments(text)
  for m in C_FUNC_RE.finditer(cleaned):
    name = m.group("kw_name") or m.group("arrow_name") or m.group("c_name") or ""
    if not name or name in C_NON_FUNC_NAMES: continue
    start, depth, end = m.end(), 1, m.end()
    while end < len(cleaned) and depth > 0:
      depth += (cleaned[end] == "(") - (cleaned[end] == ")")
      end += 1
    if depth != 0: continue
    after = cleaned[end:end + 80].lstrip()
    if m.group("arrow_name") and not re.match(r"(?::[^=]+)?=>", after): continue
    if m.group("c_name") and not after.startswith(("{", "->", ":")): continue
    args = _split_top_level_args(cleaned[start:end - 1])
    if len(args) >= min_args:
      found.append((relpath, cleaned.count("\n", 0, m.start()) + 1, name, len(args), False))
  return found


def iter_source_files(root: Path, excludes: set[str]) -> list[Path]:
  if root.is_file(): return [root] if root.suffix in SUPPORTED_EXTS else []
  files: list[Path] = []
  for dirpath, dirnames, filenames in os.walk(root):
    dirnames[:] = sorted(d for d in dirnames if d not in excludes)
    files.extend(Path(dirpath) / n for n in sorted(filenames) if Path(n).suffix in SUPPORTED_EXTS)
  return files


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
  return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, check=False)


def diff_stats(base_ref: str, root: Path, excludes: set[str], wide_args: int | None):
  top = _git(["rev-parse", "--show-toplevel"], root if root.is_dir() else root.parent)
  if top.returncode != 0: raise RuntimeError(f"git rev-parse failed: {top.stderr.strip()}")
  repo_root = Path(top.stdout.strip()).resolve()
  rel_scope = "." if root.resolve() == repo_root else str(root.resolve().relative_to(repo_root))

  changed = _git(["diff", "--name-status", base_ref, "--", rel_scope], repo_root)
  if changed.returncode != 0: raise RuntimeError(f"git diff failed for ref '{base_ref}': {changed.stderr.strip()}")
  untracked = _git(["ls-files", "--others", "--exclude-standard", "--", rel_scope], repo_root)

  pairs: list[tuple[str | None, str | None]] = []
  for line in changed.stdout.splitlines():
    parts = line.split("\t")
    if len(parts) < 2: continue
    st = parts[0]
    if st.startswith("R") and len(parts) >= 3: pairs.append((parts[1], parts[2]))
    elif st.startswith("D"): pairs.append((parts[1], None))
    elif st.startswith("A"): pairs.append((None, parts[1]))
    else: pairs.append((parts[1], parts[1]))
  pairs.extend((None, p) for p in untracked.stdout.splitlines() if p)

  rows, wide, seen = [], [], set()
  for old_p, new_p in pairs:
    key = new_p or old_p or ""
    p_obj = Path(key)
    if not key or key in seen or p_obj.suffix not in SUPPORTED_EXTS or any(part in excludes for part in p_obj.parts):
      continue
    seen.add(key)
    shown = _git(["show", f"{base_ref}:{old_p}"], repo_root) if old_p else None
    old_text = shown.stdout if shown and shown.returncode == 0 else ""
    new_text = (repo_root / new_p).read_text(encoding="utf-8", errors="replace") if new_p and (repo_root / new_p).is_file() else ""
    old_l, old_tpl = count_text(Path(old_p or key).suffix, old_text)
    new_l, new_tpl = count_text(p_obj.suffix, new_text)
    if new_l != old_l or round(new_tpl - old_tpl, 2) != 0:
      rows.append((key, new_l, new_l - old_l, new_tpl, new_tpl - old_tpl))
    if wide_args and new_text: wide.extend(find_wide_functions(key, p_obj.suffix, new_text, wide_args))
  return sorted(rows, key=lambda r: (-abs(r[2]), -r[1], r[0])), wide


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
  widths = [max([len(h)] + [len(r[i]) for r in rows]) for i, h in enumerate(headers)]
  fmt = "  ".join(f"{{:<{w}}}" if i == 0 else f"{{:>{w}}}" for i, w in enumerate(widths))
  print(fmt.format(*headers))
  print(fmt.format(*["-" * w for w in widths]))
  for r in rows: print(fmt.format(*r))


def main(argv: list[str] | None = None) -> int:
  ap = argparse.ArgumentParser(description="Measure effective LOC, token density, git diff budget, and wide interfaces.")
  ap.add_argument("--root", default=".", help="File or directory to scan (default: .)")
  ap.add_argument("--diff", metavar="BASE_REF", help="Compare working tree against git ref (e.g. main, HEAD~1)")
  ap.add_argument("--max-lines", type=int, help="Exit 1 if total effective lines exceed this budget")
  ap.add_argument("--max-diff", type=int, help="Exit 1 if net diff lines exceed this budget (requires --diff)")
  ap.add_argument("--wide-args", type=int, help="Flag functions with >= N parameters")
  ap.add_argument("--exclude", default="", help="Comma-separated extra directory names to exclude")
  ap.add_argument("--limit", type=int, default=40, help="Max rows printed in summary table (0 = all)")
  args = ap.parse_args(argv)

  root = Path(args.root)
  excludes = DEFAULT_EXCLUDES | {x.strip() for x in args.exclude.split(",") if x.strip()}
  exit_code = 0

  if args.diff:
    try: rows, wide = diff_stats(args.diff, root, excludes, args.wide_args)
    except RuntimeError as e:
      print(f"error: {e}", file=sys.stderr)
      return 2
    if shown := (rows if args.limit == 0 else rows[:args.limit]):
      _print_table(["Name", "Lines", "Diff", "Tok/Line", "Diff"],
                   [[n, str(l), f"{dl:+d}", f"{tpl:.1f}", f"{dtpl:+.1f}"] for n, l, dl, tpl, dtpl in shown])
    net = sum(r[2] for r in rows)
    print(f"\ntotal lines changes: {net:+d}")
    if args.max_diff is not None and net > args.max_diff:
      print(f"FAIL: net diff {net:+d} exceeds --max-diff {args.max_diff:+d}", file=sys.stderr)
      exit_code = 1
  else:
    base = root if root.is_dir() else root.parent
    stats, wide = [], []
    for f in iter_source_files(root, excludes):
      rel, text = str(f.relative_to(base)).replace("\\", "/"), f.read_text(encoding="utf-8", errors="replace")
      lines, tpl = count_text(f.suffix, text)
      if lines > 0: stats.append((rel, lines, tpl))
      if args.wide_args: wide.extend(find_wide_functions(rel, f.suffix, text, args.wide_args))
    stats.sort(key=lambda x: (-x[1], x[0]))
    if shown := (stats if args.limit == 0 else stats[:args.limit]):
      _print_table(["Name", "Lines", "Tok/Line"], [[n, str(l), f"{tpl:.1f}"] for n, l, tpl in shown])
    total = sum(x[1] for x in stats)
    print(f"\ntotal lines: {total} across {len(stats)} files")
    if args.max_lines is not None and total > args.max_lines:
      print(f"FAIL: total lines {total} exceeds --max-lines {args.max_lines}", file=sys.stderr)
      exit_code = 1

  if args.wide_args is not None:
    print(f"\nwide interfaces (>= {args.wide_args} args): {len(wide)}")
    for rel, ln, fn, nargs, has_kw in wide:
      print(f"  {rel}:{ln}  {fn}({nargs} args{' + **kwargs' if has_kw else ''})")
  return exit_code


if __name__ == "__main__":
  sys.exit(main())
