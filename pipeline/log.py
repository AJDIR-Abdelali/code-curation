import json, time
from pathlib import Path
from typing import Dict, Any

PROV_PATH = Path("reports/provenance.jsonl")
DISCOVERY_CSV = Path("reports/discovery.csv")
QUARANTINE_CSV = Path("reports/quarantine.csv")

def append_jsonl(path: Path, obj: Dict[str, Any]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")

def write_quarantine(row: Dict[str, Any]):
    QUARANTINE_CSV.parent.mkdir(parents=True, exist_ok=True)
    header = ["repo","path","reason","checker","evidence","ts"]
    new = False
    if not QUARANTINE_CSV.exists():
        QUARANTINE_CSV.write_text(",".join(header) + "\n", encoding="utf-8")
        new = True
    with QUARANTINE_CSV.open("a", encoding="utf-8") as f:
        f.write(",".join([str(row.get(k,"")) for k in header]) + "\n")

def write_discovery(row: Dict[str, Any]):
    DISCOVERY_CSV.parent.mkdir(parents=True, exist_ok=True)
    header = ["repo","commit","size","stars","fetched_at"]
    if not DISCOVERY_CSV.exists():
        DISCOVERY_CSV.write_text(",".join(header) + "\n", encoding="utf-8")
    with DISCOVERY_CSV.open("a", encoding="utf-8") as f:
        f.write(",".join([str(row.get(k,"")) for k in header]) + "\n")

def provenance(**kwargs):
    kwargs["ts"] = int(time.time())
    append_jsonl(PROV_PATH, kwargs)
