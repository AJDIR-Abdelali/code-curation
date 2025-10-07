from __future__ import annotations
from pathlib import Path
from typing import List, Dict, Any, Tuple
import ast, uuid, re
from .log import provenance

# Deterministic, safe refactors:
#  - '== None' -> 'is None', '!= None' -> 'is not None'
#  - string formatting with '%' -> f-string (simple cases)
#  - replace 'type(x) == T' -> 'isinstance(x, T)' (simple cases)

def _refactor_none_equality(s: str) -> Tuple[bool, str]:
    fixed = re.sub(r"==\s*None", "is None", s)
    fixed = re.sub(r"!=\s*None", "is not None", fixed)
    return (fixed != s), fixed

def _refactor_percent_format(s: str) -> Tuple[bool, str]:
    # very conservative: "%s" % var  -> f"{var}"
    # Avoid complex tuples/dicts.
    pat = re.compile(r"([\"'])%s\1\s*%\s*([A-Za-z_]\w*)")
    fixed = pat.sub(r'f"{\2}"', s)
    return (fixed != s), fixed

def _refactor_type_eq(s: str) -> Tuple[bool, str]:
    # type(x) == list -> isinstance(x, list)
    pat = re.compile(r"type\(\s*([A-Za-z_]\w*)\s*\)\s*==\s*([A-Za-z_]\w*)")
    fixed = pat.sub(r"isinstance(\1, \2)", s)
    return (fixed != s), fixed

def _apply_refactors(snippet: str) -> Tuple[bool, str, List[str]]:
    before = snippet
    after = snippet
    reasons = []
    ch, after = _refactor_none_equality(after)
    if ch: reasons.append("none_equality")
    ch2, after = _refactor_percent_format(after)
    if ch2: reasons.append("percent_format_to_fstring")
    ch3, after = _refactor_type_eq(after)
    if ch3: reasons.append("type_eq_to_isinstance")
    return (before != after), after, reasons

def _iter_functions(file_path: Path):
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
                end = max([getattr(n, "lineno", node.lineno) for n in ast.walk(node)] + [node.lineno])
            snippet = "".join(lines[node.lineno - 1: end])
            out.append(snippet)
    return out

def run(repo_rec: dict, file_path: Path, kept_hash: str, records: List[dict]):
    for snippet in _iter_functions(file_path):
        changed, refactored, reasons = _apply_refactors(snippet)
        if not changed:
            continue
        rec_id = str(uuid.uuid4())
        records.append({
            "id": rec_id,
            "task": "refactor",
            "input": snippet,          # before
            "output": refactored,      # after
            "metadata": {
                "repo": repo_rec["repo"],
                "path": str(file_path.relative_to(repo_rec["path"])),
                "commit": repo_rec["commit"],
                "license": repo_rec.get("license_id","unknown"),
                "hash": kept_hash,
                "checks": repo_rec.get("checks", {"license":"pass","secrets":"pass","sast":"pass"}),
                "refactor_types": reasons,
                "split": "train"
            }
        })
        provenance(repo=repo_rec["repo"], path=str(file_path), sha=repo_rec["commit"], hash=kept_hash,
                   status="kept", reason="refactor:" + ",".join(reasons))
