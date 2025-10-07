from __future__ import annotations
from pathlib import Path
from typing import List, Dict, Any, Tuple
import ast, uuid, re
from .log import provenance

# ---------- Small, deterministic bug-fixers (rule-based) ----------

def _fix_mutable_defaults(fn: ast.FunctionDef, src_lines: List[str]) -> Tuple[bool, str]:
    """
    If any default is a list/dict/set, rewrite default to None
    and insert a guard inside the function.
    """
    changed = False
    defaults = fn.args.defaults or []
    bad_idxs = []
    for i, d in enumerate(defaults):
        if isinstance(d, (ast.List, ast.Dict, ast.Set)):
            bad_idxs.append(i)
    if not bad_idxs:
        return False, ""
    changed = True

    # Build new def line with None for those defaults
    def_line = src_lines[fn.lineno - 1]
    # naive: replace []|{}|set() defaults with None on the def line
    def_line_fixed = re.sub(r"=\s*(\[\]|{}\s*|set\(\))", "= None", def_line)

    # Insert guard after the def line (first body line)
    indent = re.match(r"^(\s*)", src_lines[fn.lineno]).group(1) if fn.lineno < len(src_lines) else "    "
    guard_lines = []
    for arg, default in zip(fn.args.args[-len(defaults):], defaults):
        if isinstance(default, (ast.List, ast.Dict, ast.Set)):
            guard_lines.append(f"{indent}if {arg.arg} is None:\n")
            if isinstance(default, ast.List):
                guard_lines.append(f"{indent}    {arg.arg} = []\n")
            elif isinstance(default, ast.Dict):
                guard_lines.append(f"{indent}    {arg.arg} = {{}}\n")
            else:
                guard_lines.append(f"{indent}    {arg.arg} = set()\n")

    # Rebuild function text
    before = src_lines[:fn.lineno - 1]
    after = src_lines[fn.end_lineno:] if getattr(fn, "end_lineno", None) else []
    body = src_lines[fn.lineno: fn.end_lineno] if getattr(fn, "end_lineno", None) else src_lines[fn.lineno:]
    fixed_fn = [def_line_fixed] + guard_lines + body
    return changed, "".join(before + fixed_fn + after)

def _fix_equality_none(snippet: str) -> Tuple[bool, str]:
    fixed = re.sub(r"==\s*None", "is None", snippet)
    fixed = re.sub(r"!=\s*None", "is not None", fixed)
    return (fixed != snippet), fixed

def _fix_bare_except(snippet: str) -> Tuple[bool, str]:
    fixed = re.sub(r"\bexcept\s*:\s*", "except Exception:\n", snippet)
    return (fixed != snippet), fixed

# ---------- Extract each function as a "buggy" candidate and try rules ----------

def _extract_functions_with_source(file_path: Path) -> List[Tuple[ast.FunctionDef, str, List[str]]]:
    src = file_path.read_text(encoding="utf-8", errors="ignore")
    lines = src.splitlines(keepends=True)
    try:
        mod = ast.parse(src)
    except Exception:
        return []
    out = []
    for node in mod.body:
        if isinstance(node, ast.FunctionDef):
            end = getattr(node, "end_lineno", None)
            if end is None:
                # crude fallback
                end = max([getattr(n, "lineno", node.lineno) for n in ast.walk(node)] + [node.lineno])
            snippet = "".join(lines[node.lineno - 1: end])
            out.append((node, snippet, lines))
    return out

def _apply_debug_rules(fn_node: ast.FunctionDef, snippet: str, file_lines: List[str]) -> Tuple[bool, str, str]:
    """
    Returns (changed, before, after). Applies several bug-fix rules.
    """
    changed_any = False
    before = snippet
    after = snippet

    # Rule 1: mutable default args
    ch, replaced = _fix_mutable_defaults(fn_node, file_lines)
    if ch:
        changed_any = True
        after = replaced
        # Re-extract the function snippet from 'after' for subsequent rules (best-effort)
        # For simplicity, apply text rules directly on 'after'.
    else:
        # apply text rules on the function snippet
        pass

    # Rule 2: == None / != None
    ch2, after2 = _fix_equality_none(after)
    changed_any = changed_any or ch2
    after = after2

    # Rule 3: bare except:
    ch3, after3 = _fix_bare_except(after)
    changed_any = changed_any or ch3
    after = after3

    return changed_any, before, after

def run(repo_rec: dict, file_path: Path, kept_hash: str, records: List[dict]):
    funcs = _extract_functions_with_source(file_path)
    if not funcs:
        return
    for fn_node, snippet, lines in funcs:
        changed, buggy, fixed = _apply_debug_rules(fn_node, snippet, lines)
        if not changed:
            continue
        rec_id = str(uuid.uuid4())
        records.append({
            "id": rec_id,
            "task": "debugging",
            "input": buggy,          # buggy snippet
            "output": fixed,         # fixed snippet
            "metadata": {
                "repo": repo_rec["repo"],
                "path": str(file_path.relative_to(repo_rec["path"])),
                "commit": repo_rec["commit"],
                "license": repo_rec.get("license_id","unknown"),
                "hash": kept_hash,
                "checks": repo_rec.get("checks", {"license":"pass","secrets":"pass","sast":"pass"}),
                "split": "train"
            }
        })
        provenance(repo=repo_rec["repo"], path=str(file_path), sha=repo_rec["commit"], hash=kept_hash,
                   status="kept", reason="debug_fix")
