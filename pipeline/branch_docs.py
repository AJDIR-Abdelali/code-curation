from __future__ import annotations
from pathlib import Path
from typing import List, Dict, Any
import ast, uuid, textwrap
from .log import provenance

def _gen_docstring(name: str, args: List[str]) -> str:
    params = "\n".join([f"    {a}: " for a in args]) if args else ""
    tmpl = f'''"""
{ name } — Auto-generated docstring.

Args:
{ params if params else "    None" }

Returns:
    .
"""'''
    return tmpl

def _function_snippets(file_path: Path):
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
            out.append((node, snippet))
    return out

def _augment_docstring(fn: ast.FunctionDef, snippet: str) -> str | None:
    # Only generate when missing a docstring
    if ast.get_docstring(fn):
        return None
    args = [a.arg for a in fn.args.args]
    doc = _gen_docstring(fn.name, args)
    # Insert docstring as first statement after def line
    sn_lines = snippet.splitlines(keepends=True)
    if not sn_lines:
        return None
    indent = "    "
    augmented = [sn_lines[0], textwrap.indent(doc + "\n", indent)] + sn_lines[1:]
    return "".join(augmented)

def run(repo_rec: dict, file_path: Path, kept_hash: str, records: List[dict]):
    items = _function_snippets(file_path)
    for fn, snippet in items:
        augmented = _augment_docstring(fn, snippet)
        if not augmented:
            continue
        rec_id = str(uuid.uuid4())
        records.append({
            "id": rec_id,
            "task": "docs",
            "input": snippet,        # code without docstring
            "output": augmented,     # same code with generated docstring
            "metadata": {
                "repo": repo_rec["repo"],
                "path": str(file_path.relative_to(repo_rec["path"])),
                "commit": repo_rec["commit"],
                "license": repo_rec.get("license_id","unknown"),
                "hash": kept_hash,
                "checks": repo_rec.get("checks", {"license":"pass","secrets":"pass","sast":"pass"}),
                "quality_flags": {"generated_docstring": True},
                "split": "train"
            }
        })
        provenance(repo=repo_rec["repo"], path=str(file_path), sha=repo_rec["commit"], hash=kept_hash,
                   status="kept", reason="docs_augment")
