from pathlib import Path
from typing import Iterable, Dict, Any, List, Tuple
import hashlib, io, ast, os

def is_python_file(p: Path) -> bool:
    return p.suffix == ".py" and p.is_file()

def too_large(p: Path, max_mb: float) -> bool:
    return p.stat().st_size > max_mb * 1024 * 1024

def should_drop_tests(p: Path) -> bool:
    parts = [s.lower() for s in p.parts]
    return any(x in parts for x in ("tests","test")) or p.name.startswith("test_")

def fast_hash_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def iter_python_files(root: Path) -> Iterable[Path]:
    for p in root.rglob("*.py"):
        if p.is_file():
            yield p

def split_functions(src: str) -> List[Tuple[str, int, int]]:
    """
    Return list of (code, start_lineno, end_lineno) for top-level functions.
    """
    out = []
    try:
        tree = ast.parse(src)
    except Exception:
        return out
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            start = node.lineno
            end = getattr(node, "end_lineno", None)
            if end is None:
                # crude fallback
                end = max([getattr(n, "lineno", start) for n in ast.walk(node)] + [start])
            lines = src.splitlines(keepends=True)
            snippet = "".join(lines[start-1:end])
            out.append((snippet, start, end))
    return out
