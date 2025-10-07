import argparse, json, os, shutil
from pathlib import Path
from tqdm import tqdm

from .config import load_config, ensure_dirs
from .discover import discover
from .license import detect_license, allowed
from .security import run_all
from .clean import iter_python_files, is_python_file, too_large, should_drop_tests, fast_hash_bytes, split_functions
from .log import provenance, write_quarantine
from . import branch_codegen
from .transform import validate_records
from .finalize import to_finetune, to_rag, emit_manifest
from .metrics import summarize
from . import branch_codegen, branch_debug, branch_refactor, branch_docs


def _read_text(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return ""

def step_run(cfg_path: str):
    cfg = load_config(cfg_path)
    ensure_dirs()

    # Step 1: Entry & Discovery
    repos = discover(cfg, cfg.run_id)
    assert len(repos) >= 1, "No repositories discovered. Add local_datasets or enable GitHub."

    # License tag on repo records
    for r in repos:
        r["license_id"] = detect_license(r.get("license_text","")) or "UNKNOWN"

    # Step 2: License & Security gating
    kept_roots = []
    quarantined_files = 0
    for r in repos:
        repo_ok = allowed(r["license_id"], cfg.compliance.license_allow)
        for p in iter_python_files(Path(r["path"])):
            code = _read_text(p)
            status, reasons = run_all(
                code,
                enable_sast=cfg.security.enable_sast,
                enable_secrets=cfg.security.enable_secrets,
                enable_malware=cfg.security.enable_malware
            )
            if (not repo_ok) or status == "fail":
                write_quarantine({
                    "repo": r["repo"],
                    "path": str(p),
                    "reason": "license" if not repo_ok else reasons,
                    "checker": "gate",
                    "evidence": r.get("license_id","UNKNOWN"),
                    "ts": ""
                })
                quarantined_files += 1
                provenance(repo=r["repo"], path=str(p), sha=r["commit"], hash="", status="quarantined",
                           reason="license" if not repo_ok else reasons)
            else:
                kept_roots.append((r, p))

    # Step 3: Cleaning & Provenance + Dedupe
    seen_hashes = set()
    kept_files = []
    for r,p in kept_roots:
        if cfg.cleaning.drop_tests and should_drop_tests(p):
            provenance(repo=r["repo"], path=str(p), sha=r["commit"], hash="", status="dropped", reason="tests")
            continue
        if cfg.cleaning.max_file_mb and too_large(p, cfg.cleaning.max_file_mb):
            provenance(repo=r["repo"], path=str(p), sha=r["commit"], hash="", status="dropped", reason="size")
            continue
        b = p.read_bytes()
        if cfg.cleaning.dedupe_level == "file":
            h = fast_hash_bytes(b)
            if h in seen_hashes:
                provenance(repo=r["repo"], path=str(p), sha=r["commit"], hash=h, status="dropped", reason="dedupe_file")
                continue
            seen_hashes.add(h)
            kept_files.append((r,p,h))
        else:
            # function-level dedupe: hash each function; keep file if any novel function
            from .clean import split_functions
            src = b.decode("utf-8", errors="ignore")
            funcs = split_functions(src)
            novel = False
            for snippet,_,_ in funcs:
                h = fast_hash_bytes(snippet.encode("utf-8"))
                if h not in seen_hashes:
                    seen_hashes.add(h); novel = True
            if not novel:
                provenance(repo=r["repo"], path=str(p), sha=r["commit"], hash="", status="dropped", reason="dedupe_func")
                continue
            # store file-level hash too (for metadata)
            fh = fast_hash_bytes(b)
            kept_files.append((r,p,fh))
            provenance(repo=r["repo"], path=str(p), sha=r["commit"], hash=fh, status="kept", reason="novel_functions")

    dedup_ratio = 1.0 - (len(kept_files) / max(1, len(kept_roots)))

    # Step 4 — Branch (choose & extract records)
    # ------------------------------------------------------------
    # Make sure you have these imports at the top of the file:
    # from . import branch_codegen, branch_debug, branch_refactor, branch_docs

    records: list[dict] = []

    branch_map = {
        "codegen":   branch_codegen.run,
        "debugging": branch_debug.run,
        "refactor":  branch_refactor.run,
        "docs":      branch_docs.run,
    }

    branch_name = (cfg.branch or "").strip().lower()
    if branch_name not in branch_map:
        raise ValueError(f"Unknown branch: {cfg.branch}. Choose one of: {', '.join(branch_map.keys())}")

    for (r, p, h) in tqdm(kept_files, desc=f"{branch_name} extract"):
        branch_map[branch_name](r, p, h, records)

    # Basic quality metrics per branch (ensure 'quality' is always defined)
    if branch_name == "codegen":
        # Ratio of produced examples to files kept (rough proxy for docstring availability)
        denom = max(1, len(kept_files))
        quality = {"docstring_presence_rate": round(len(records) / denom, 4)}
    elif branch_name == "docs":
        quality = {"docs_augmented": len(records)}
    elif branch_name == "debugging":
        quality = {"debug_fixes": len(records)}
    elif branch_name == "refactor":
        quality = {"refactors": len(records)}
    else:
        quality = {"records": len(records)}

    if not records:
        print(f"WARNING: Branch '{branch_name}' produced 0 records after gating/cleaning.")


    # Step 5: Transform (validate against schema)
    validate_records(records)

    # Step 6: Output
    if cfg.output.type == "finetune":
        out_base, counts = to_finetune(records, cfg.output.version)
    else:
        out_base, counts = to_rag(records, cfg.output.version)

    # Step 7: Finalization & Metrics
    emit_manifest("python-curation", cfg.output.version, counts)
    summarize(
        run_id=cfg.run_id,
        num_repos=len(repos),
        files_scanned=len(kept_roots),
        files_kept=len(kept_files),
        quarantined=quarantined_files,
        dedup_ratio=dedup_ratio,
        branch_counts={"codegen_records": len(records)},
        quality=quality
    )

    print("\n✅ DONE")
    print(f"- Curated output: {out_base}")
    print("- Reports: reports/{discovery.csv, quarantine.csv, provenance.jsonl, metrics.json, MANIFEST.yaml}")

def step_clean():
    for p in ["data/curated","data/quarantine"]:
        shutil.rmtree(p, ignore_errors=True)
    # keep raw + reports for auditing, comment out next lines if you want fully clean runs
    # shutil.rmtree("data/raw", ignore_errors=True)
    # shutil.rmtree("reports", ignore_errors=True)
    print("Workspace cleaned.")

def step_selftest():
    # minimal smoke checks: required paths & schemas
    assert Path("schemas/common.schema.json").exists(), "Missing common schema."
    print("Selftest OK.")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")

    r = sub.add_parser("run")
    r.add_argument("--config", required=True)

    sub.add_parser("clean")
    sub.add_parser("selftest")

    args = ap.parse_args()
    if args.cmd == "run":
        step_run(args.config)
    elif args.cmd == "clean":
        step_clean()
    elif args.cmd == "selftest":
        step_selftest()
    else:
        ap.print_help()

if __name__ == "__main__":
    main()
