import os, json, hashlib, random, time
from pathlib import Path
from typing import List, Dict
from .transform import validate_records

def _det_split(key: str) -> str:
    # deterministic split via hash
    h = int(hashlib.md5(key.encode("utf-8")).hexdigest(), 16)
    p = (h % 1000) / 1000.0
    if p < 0.1: return "test"
    if p < 0.2: return "val"
    return "train"

def _ensure_dirs(out_type: str, version: str):
    base = Path(f"data/curated/{'ft' if out_type=='finetune' else 'rag'}/{version}")
    base.mkdir(parents=True, exist_ok=True)
    return base

def to_finetune(records: List[Dict], version: str):
    base = _ensure_dirs("finetune", version)
    buckets = {"train": [], "val": [], "test": []}
    # assign splits deterministically by id
    for r in records:
        r["metadata"]["split"] = _det_split(r["id"])
        buckets[r["metadata"]["split"]].append({
            "instruction": f"Generate the function body that matches the signature and docstring.",
            "input": r["input"],
            "output": r["output"],
            "metadata": r["metadata"]
        })
    for k,v in buckets.items():
        (base/f"{k}.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in v), encoding="utf-8")
    return base, {k:len(v) for k,v in buckets.items()}

def to_rag(records: List[Dict], version: str):
    base = _ensure_dirs("rag", version)
    # simple: treat "input + output" as chunk text
    chunks = []
    for r in records:
        text = r["input"] + "\n" + r["output"]
        chunks.append({"id": r["id"], "text": text, "metadata": r["metadata"]})
    (base/"chunks.jsonl").write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in chunks), encoding="utf-8")
    # stubs for embeddings/index (optional)
    (base/"embeddings.npy").write_bytes(b"")  # placeholder
    (base/"ids.npy").write_bytes(b"")
    return base, {"chunks": len(chunks)}

def emit_manifest(dataset_name: str, version: str, counts: Dict[str,int]):
    manifest = {
        "dataset": dataset_name,
        "version": version,
        "created_at": time.strftime("%Y-%m-%d"),
        "records": counts,
        "hash": hashlib.sha256(json.dumps(counts, sort_keys=True).encode()).hexdigest()
    }
    Path("reports/MANIFEST.yaml").write_text(
        "\n".join([f"{k}: {v}" if not isinstance(v, dict) else f"{k}: {json.dumps(v)}" for k,v in manifest.items()]),
        encoding="utf-8"
    )
