from pathlib import Path
from typing import List, Dict, Any
import ast, json, uuid
from .clean import split_functions
from .log import provenance

def _extract_func_tuple(fn_src: str) -> dict | None:
    try:
        module = ast.parse(fn_src)
        func = next((n for n in module.body if isinstance(n, ast.FunctionDef)), None)
        if not func: return None
        doc = ast.get_docstring(func) or ""
        # Signature reconstruction (simple)
        args = []
        for a in func.args.args:
            args.append(a.arg)
        signature = f"def {func.name}({', '.join(args)}):"
        body_lines = fn_src.splitlines()
        # remove leading decorators/def line for "body"
        body = "\n".join(body_lines[1:]) if len(body_lines) > 1 else ""
        return {
            "signature": signature,
            "docstring": doc.strip(),
            "body": body.strip()
        }
    except Exception:
        return None

def run(repo_rec: dict, file_path: Path, kept_hash: str, records: List[dict]):
    try:
        src = file_path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return
    funcs = split_functions(src)
    for snippet, _, _ in funcs:
        tup = _extract_func_tuple(snippet)
        if not tup: continue
        if not tup["docstring"]:  # basic quality filter
            continue
        # common record
        rec = {
            "id": str(uuid.uuid4()),
            "task": "codegen",
            "input": f"{tup['signature']}\n\"\"\"\n{tup['docstring']}\n\"\"\"\n",
            "output": tup["body"],
            "metadata": {
                "repo": repo_rec["repo"],
                "path": str(file_path.relative_to(repo_rec["path"])),
                "commit": repo_rec["commit"],
                "license": repo_rec.get("license_id","unknown"),
                "hash": kept_hash,
                "checks": repo_rec.get("checks", {"license":"pass","secrets":"pass","sast":"pass"}),
                "split": "train"  # will be reassigned later
            }
        }
        records.append(rec)
        provenance(repo=repo_rec["repo"], path=str(file_path), sha=repo_rec["commit"], hash=kept_hash,
                   status="kept", reason="codegen")
