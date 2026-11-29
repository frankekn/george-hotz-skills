#!/usr/bin/env python3
"""Effective LOC, token density, git diff/ratchet budget, and wide-interface checker.

Zero third-party dependencies. Inspired by tinygrad's sz.py and custom_mec's
build-time budget gates.
"""
from __future__ import annotations

import argparse, ast, io, json, os, re, subprocess, sys, token, tokenize
from dataclasses import dataclass
from pathlib import Path

PY_EXTS = {".py"}
JS_EXTS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs"}
C_STYLE_EXTS = JS_EXTS | {".c", ".h", ".cc", ".cpp", ".hpp", ".go", ".rs"}
SUPPORTED_EXTS = PY_EXTS | C_STYLE_EXTS
DEFAULT_EXCLUDES = {
  ".git", "node_modules", "dist", "build", ".next", "target", "vendor",
  "__pycache__", ".venv", "venv", "autogen", ".tox", ".mypy_cache", ".ruff_cache",
}
PY_TOKEN_TYPES = {token.OP, token.NAME, token.NUMBER, token.STRING}
C_COMMENT_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`|//[^\n]*|/\*[\s\S]*?\*/')
RS_COMMENT_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\(?:u\{[0-9a-fA-F_]+\}|x[0-9a-fA-F]{2}|.)|[^\'\\\n])\'|//[^\n]*|/\*[\s\S]*?\*/')
C_TOKEN_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`|\b\w+\b|[^\s\w]')
C_FUNC_RE = re.compile(
  r"(?:^|[;\s}])(?:export\s+)?(?:default\s+)?(?:async\s+)?"
  r"(?:(?:function|fn|func(?:\s*\([^)]*\))?)\s+(?P<kw_name>[A-Za-z_]\w*)\s*(?:<[^>{}()]*>|\[[^>{}()]*\])?|"
  r"(?:const|let|var)\s+(?P<arrow_name>[A-Za-z_]\w*)\s*=\s*(?:async\s+)?|"
  r"(?:static\s+|inline\s+|extern\s+|pub(?:\([^)]*\))?\s+)*(?:[A-Za-z_][\w:*&<>\[\]]*\s+)+(?P<c_name>[A-Za-z_]\w*)\s*)"
  r"\(",
  re.MULTILINE,
)
JS_METHOD_RE = re.compile(r"^[ \t]*(?:(?:public|private|protected|static|async|override|get|set)\s+)*(?P<name>[A-Za-z_]\w*)\s*(?:<[^>{}()]*>)?\s*\(", re.MULTILINE)
C_NON_FUNC_NAMES = {"if", "for", "while", "switch", "catch", "return", "sizeof", "typeof", "else", "do", "new"}
IGNORE_MARKER = "sz: ignore-wide"


@dataclass(frozen=True)
class Scope:
  root: Path
  excludes: set[str]
  wide_args: int | None = None


def _is_py_docstring(tok: tokenize.TokenInfo) -> bool:
  return tok.type == token.STRING and tok.string.startswith(('"""', "'''")) and tok.line.strip().startswith(('"""', "'''"))


def _strip_c_comments(text: str, ext: str = ".c") -> str:
  pat = RS_COMMENT_RE if ext == ".rs" else C_COMMENT_RE
  return pat.sub(lambda m: ("\n" * m.group(0).count("\n")) if m.group(0).startswith("/") else m.group(0), text)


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
  nonempty = [t for ln in _strip_c_comments(text, ext).splitlines() if (t := C_TOKEN_RE.findall(ln))]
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


def _match_paren(text: str, start: int) -> int:
  depth, end = 1, start
  while end < len(text) and depth > 0:
    depth += (text[end] == "(") - (text[end] == ")")
    end += 1
  return end if depth == 0 else -1


def _is_ignored_wide(raw_lines: list[str], lineno: int) -> bool:
  lo = max(0, lineno - 2)
  return any(IGNORE_MARKER in raw_lines[i] for i in range(lo, min(len(raw_lines), lineno)))


def find_wide_functions(relpath: str, ext: str, text: str, min_args: int) -> list[tuple[str, int, str, int, bool]]:
  """Return [(relpath, lineno, func_name, arg_count, has_kwargs)] for functions with >= min_args."""
  found, raw_lines = [], text.splitlines()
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
          if n_args >= min_args and not _is_ignored_wide(raw_lines, child.lineno):
            found.append((relpath, child.lineno, child.name, n_args, child.args.kwarg is not None))
          walk(child, False)
        else:
          walk(child, in_class)
    walk(tree, False)
    return found

  cleaned, seen = _strip_c_comments(text, ext), set()
  for m in C_FUNC_RE.finditer(cleaned):
    name = m.group("kw_name") or m.group("arrow_name") or m.group("c_name") or ""
    if not name or name in C_NON_FUNC_NAMES: continue
    end = _match_paren(cleaned, m.end())
    if end < 0: continue
    after = cleaned[end:end + 80].lstrip()
    if m.group("arrow_name") and not re.match(r"(?::[^=]+)?=>", after): continue
    if m.group("c_name") and not after.startswith(("{", "->", ":")): continue
    args, lineno = _split_top_level_args(cleaned[m.end():end - 1]), cleaned.count("\n", 0, m.start()) + 1
    if len(args) >= min_args and (lineno, name) not in seen and not _is_ignored_wide(raw_lines, lineno):
      seen.add((lineno, name))
      found.append((relpath, lineno, name, len(args), False))

  if ext in JS_EXTS:
    for m in JS_METHOD_RE.finditer(cleaned):
      name = m.group("name")
      if name in C_NON_FUNC_NAMES: continue
      end = _match_paren(cleaned, m.end())
      if end < 0 or not re.match(r"(?::[^{;=\n]+)?\{", cleaned[end:end + 120].lstrip()): continue
      args, lineno = _split_top_level_args(cleaned[m.end():end - 1]), cleaned.count("\n", 0, m.start()) + 1
      if len(args) >= min_args and (lineno, name) not in seen and not _is_ignored_wide(raw_lines, lineno):
        seen.add((lineno, name))
        found.append((relpath, lineno, name, len(args), False))
  return sorted(found, key=lambda x: x[1])


def iter_source_files(root: Path, excludes: set[str]) -> list[Path]:
  if root.is_file(): return [root] if root.suffix in SUPPORTED_EXTS else []
  files: list[Path] = []
  for dirpath, dirnames, filenames in os.walk(root):
    dirnames[:] = sorted(d for d in dirnames if d not in excludes)
    files.extend(Path(dirpath) / n for n in sorted(filenames) if Path(n).suffix in SUPPORTED_EXTS)
  return files


def _git(args: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
  return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True, check=False)


def diff_stats(base_ref: str, scope: Scope, staged: bool = False):
  top = _git(["rev-parse", "--show-toplevel"], scope.root if scope.root.is_dir() else scope.root.parent)
  if top.returncode != 0: raise RuntimeError(f"git rev-parse failed: {top.stderr.strip()}")
  repo_root = Path(top.stdout.strip()).resolve()
  rel_scope = "." if scope.root.resolve() == repo_root else str(scope.root.resolve().relative_to(repo_root))

  has_base = _git(["rev-parse", "--verify", base_ref], repo_root).returncode == 0
  if staged:
    cmd = ["diff", "--cached", "--name-status", *([base_ref] if has_base else []), "--", rel_scope]
  else:
    if not has_base: raise RuntimeError(f"git ref not found: '{base_ref}'")
    cmd = ["diff", "--name-status", base_ref, "--", rel_scope]
  changed = _git(cmd, repo_root)
  if changed.returncode != 0: raise RuntimeError(f"git diff failed: {changed.stderr.strip()}")

  pairs: list[tuple[str | None, str | None]] = []
  for line in changed.stdout.splitlines():
    parts = line.split("\t")
    if len(parts) < 2: continue
    st = parts[0]
    if st.startswith("R") and len(parts) >= 3: pairs.append((parts[1], parts[2]))
    elif st.startswith("D"): pairs.append((parts[1], None))
    elif st.startswith("A"): pairs.append((None, parts[1]))
    else: pairs.append((parts[1], parts[1]))
  if not staged:
    untracked = _git(["ls-files", "--others", "--exclude-standard", "--", rel_scope], repo_root)
    pairs.extend((None, p) for p in untracked.stdout.splitlines() if p)

  rows, wide, seen = [], [], set()
  for old_p, new_p in pairs:
    key = new_p or old_p or ""
    p_obj = Path(key)
    if not key or key in seen or p_obj.suffix not in SUPPORTED_EXTS or any(part in scope.excludes for part in p_obj.parts):
      continue
    seen.add(key)
    shown = _git(["show", f"{base_ref}:{old_p}"], repo_root) if old_p and has_base else None
    old_text = shown.stdout if shown and shown.returncode == 0 else ""
    if staged:
      cur = _git(["show", f":{new_p}"], repo_root) if new_p else None
      new_text = cur.stdout if cur and cur.returncode == 0 else ""
    else:
      new_text = (repo_root / new_p).read_text(encoding="utf-8", errors="replace") if new_p and (repo_root / new_p).is_file() else ""
    old_ext = Path(old_p or key).suffix
    old_l, old_tpl = count_text(old_ext, old_text)
    new_l, new_tpl = count_text(p_obj.suffix, new_text)
    if new_l != old_l or round(new_tpl - old_tpl, 2) != 0:
      rows.append((key, new_l, new_l - old_l, new_tpl, new_tpl - old_tpl))
    if scope.wide_args and new_text:
      old_max: dict[str, int] = {}
      for _, _, fn, nargs, _ in (find_wide_functions(old_p or key, old_ext, old_text, scope.wide_args) if old_text else []):
        old_max[fn] = max(old_max.get(fn, 0), nargs)
      for item in find_wide_functions(key, p_obj.suffix, new_text, scope.wide_args):
        if item[3] > old_max.get(item[2], 0): wide.append(item)
  return sorted(rows, key=lambda r: (-abs(r[2]), -r[1], r[0])), wide


def _print_table(headers: list[str], rows: list[list[str]]) -> None:
  widths = [max([len(h)] + [len(r[i]) for r in rows]) for i, h in enumerate(headers)]
  fmt = "  ".join(f"{{:<{w}}}" if i == 0 else f"{{:>{w}}}" for i, w in enumerate(widths))
  print(fmt.format(*headers))
  print(fmt.format(*["-" * w for w in widths]))
  for r in rows: print(fmt.format(*r))


def main(argv: list[str] | None = None) -> int:
  ap = argparse.ArgumentParser(description="Measure effective LOC, token density, git diff/ratchet budget, and wide interfaces.")
  ap.add_argument("--root", default=".", help="File or directory to scan (default: .)")
  ap.add_argument("--diff", metavar="BASE_REF", help="Compare against git ref (ratchets wide interfaces to new/widened only)")
  ap.add_argument("--staged", action="store_true", help="Compare staged index instead of working tree (implies --diff HEAD)")
  ap.add_argument("--max-lines", type=int, help="Exit 1 if total effective lines exceed this budget")
  ap.add_argument("--max-diff", type=int, help="Exit 1 if net diff lines exceed this budget (requires --diff/--staged)")
  ap.add_argument("--wide-args", type=int, help="Flag functions with >= N parameters (use 'sz: ignore-wide' to exempt)")
  ap.add_argument("--fail-on-wide", action="store_true", help="Exit 1 if any flagged wide interfaces are found (defaults --wide-args 5)")
  ap.add_argument("--exclude", default="", help="Comma-separated extra directory names to exclude")
  ap.add_argument("--limit", type=int, default=40, help="Max rows printed in summary table (0 = all)")
  ap.add_argument("--json", action="store_true", help="Emit structured JSON for scripts and agents")
  args = ap.parse_args(argv)

  if args.staged and not args.diff: args.diff = "HEAD"
  if args.fail_on_wide and args.wide_args is None: args.wide_args = 5
  scope = Scope(Path(args.root), DEFAULT_EXCLUDES | {x.strip() for x in args.exclude.split(",") if x.strip()}, args.wide_args)
  errors: list[str] = []

  if args.diff:
    try: rows, wide = diff_stats(args.diff, scope, staged=args.staged)
    except RuntimeError as e:
      print(f"error: {e}", file=sys.stderr)
      return 2
    net = sum(r[2] for r in rows)
    if args.max_diff is not None and net > args.max_diff:
      errors.append(f"net diff {net:+d} exceeds --max-diff {args.max_diff:+d}")
    payload = {
      "mode": "staged_diff" if args.staged else "diff", "base": args.diff, "total_lines_changes": net,
      "files": [{"name": n, "lines": l, "diff": dl, "tokens_per_line": round(tpl, 2), "tokens_per_line_diff": round(dtpl, 2)} for n, l, dl, tpl, dtpl in rows],
    }
    if not args.json:
      if shown := (rows if args.limit == 0 else rows[:args.limit]):
        _print_table(["Name", "Lines", "Diff", "Tok/Line", "Diff"],
                     [[n, str(l), f"{dl:+d}", f"{tpl:.1f}", f"{dtpl:+.1f}"] for n, l, dl, tpl, dtpl in shown])
      print(f"\ntotal lines changes: {net:+d}")
  else:
    base, stats, wide = (scope.root if scope.root.is_dir() else scope.root.parent), [], []
    for f in iter_source_files(scope.root, scope.excludes):
      rel, text = str(f.relative_to(base)).replace("\\", "/"), f.read_text(encoding="utf-8", errors="replace")
      lines, tpl = count_text(f.suffix, text)
      if lines > 0: stats.append((rel, lines, tpl))
      if scope.wide_args: wide.extend(find_wide_functions(rel, f.suffix, text, scope.wide_args))
    stats.sort(key=lambda x: (-x[1], x[0]))
    total = sum(x[1] for x in stats)
    if args.max_lines is not None and total > args.max_lines:
      errors.append(f"total lines {total} exceeds --max-lines {args.max_lines}")
    payload = {
      "mode": "scan", "root": str(scope.root), "total_lines": total, "file_count": len(stats),
      "files": [{"name": n, "lines": l, "tokens_per_line": round(tpl, 2)} for n, l, tpl in stats],
    }
    if not args.json:
      if shown := (stats if args.limit == 0 else stats[:args.limit]):
        _print_table(["Name", "Lines", "Tok/Line"], [[n, str(l), f"{tpl:.1f}"] for n, l, tpl in shown])
      print(f"\ntotal lines: {total} across {len(stats)} files")

  if scope.wide_args is not None:
    payload["wide_interfaces"] = [{"file": rel, "line": ln, "name": fn, "args": nargs, "has_kwargs": has_kw} for rel, ln, fn, nargs, has_kw in wide]
    if args.fail_on_wide and wide:
      errors.append(f"{len(wide)} {'new/widened ' if args.diff else ''}wide interface(s) with >= {scope.wide_args} args")
    if not args.json:
      label = "new/widened wide interfaces" if args.diff else "wide interfaces"
      print(f"\n{label} (>= {scope.wide_args} args): {len(wide)}")
      for rel, ln, fn, nargs, has_kw in wide:
        print(f"  {rel}:{ln}  {fn}({nargs} args{' + **kwargs' if has_kw else ''})")

  payload["ok"] = not errors
  if errors:
    msg = "; ".join(errors)
    print(f"FAIL: {msg}", file=sys.stderr)
    payload["error"] = msg
  if args.json: print(json.dumps(payload, indent=2))
  return 1 if errors else 0


if __name__ == "__main__":
  sys.exit(main())
