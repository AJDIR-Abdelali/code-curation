import json
from pathlib import Path

def summarize(run_id: str, num_repos: int, files_scanned: int, files_kept: int,
              quarantined: int, dedup_ratio: float, branch_counts: dict, quality: dict):
    Path("reports").mkdir(parents=True, exist_ok=True)
    metrics = {
        "run_id": run_id,
        "num_repos": num_repos,
        "files_scanned": files_scanned,
        "files_kept": files_kept,
        "quarantined": quarantined,
        "dedup_ratio": round(dedup_ratio, 4),
        "branch_counts": branch_counts,
        "quality": quality
    }
    Path("reports/metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
