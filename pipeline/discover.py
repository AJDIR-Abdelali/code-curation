import os, re, tarfile, io, hashlib
from pathlib import Path
from typing import List, Dict, Any
from slugify import slugify
import requests
from .log import write_discovery

def sha(text: bytes) -> str:
    import hashlib
    return hashlib.sha256(text).hexdigest()

def _save_repo_tarball(owner: str, name: str, sha_ref: str, out_dir: Path, token: str | None):
    url = f"https://api.github.com/repos/{owner}/{name}/tarball/{sha_ref}"
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    r = requests.get(url, headers=headers, timeout=60)
    r.raise_for_status()
    tar_bytes = io.BytesIO(r.content)
    with tarfile.open(fileobj=tar_bytes, mode="r:gz") as tar:
        tar.extractall(out_dir)

def _best_license_text(repo_path: Path) -> str:
    for f in ["LICENSE","LICENSE.txt","COPYING","COPYRIGHT"]:
        p = next(repo_path.rglob(f), None)
        if p and p.exists():
            try:
                return p.read_text(encoding="utf-8", errors="ignore")[:2000]
            except:
                pass
    return ""

def discover(cfg, run_id: str) -> List[Dict[str, Any]]:
    raw_dir = Path("data/raw")/run_id
    raw_dir.mkdir(parents=True, exist_ok=True)
    discovered: List[Dict[str, Any]] = []

    # Local datasets first (fast + deterministic)
    for base in cfg.sources.local_datasets:
        basep = Path(base)
        if not basep.exists():
            continue
        for repo in basep.iterdir():
            if not repo.is_dir(): continue
            rec = {
                "repo": f"local/{repo.name}",
                "commit": "local",
                "size": sum(1 for _ in repo.rglob("*") if _.is_file()),
                "stars": 0,
                "path": str((raw_dir/repo.name).resolve())
            }
            # copy tree
            dest = raw_dir / repo.name
            if not dest.exists():
                import shutil; shutil.copytree(repo, dest)
            write_discovery({**rec, "fetched_at":"local"})
            rec["license_text"] = _best_license_text(dest)
            discovered.append(rec)

    # Optional GitHub (unauthenticated OK but limited)
    if cfg.sources.github.use_github and cfg.sources.github.max_repos > 0:
        token = os.getenv(cfg.sources.github.token_env, None)
        q = cfg.sources.github.query
        n = cfg.sources.github.max_repos
        url = "https://api.github.com/search/repositories"
        params = {"q": q, "sort":"stars","order":"desc","per_page": min(10,n)}
        r = requests.get(url, params=params, timeout=60, headers={"Accept":"application/vnd.github+json"})
        r.raise_for_status()
        items = r.json().get("items", [])[:n]
        for it in items:
            owner, name = it["owner"]["login"], it["name"]
            default_branch = it["default_branch"]
            # fetch commit sha of default
            c = requests.get(f"https://api.github.com/repos/{owner}/{name}/commits/{default_branch}", timeout=60)
            c.raise_for_status()
            sha_ref = c.json()["sha"]
            repo_slug = slugify(f"{owner}-{name}-{sha_ref[:7]}")
            dest = raw_dir / repo_slug
            dest.mkdir(parents=True, exist_ok=True)
            _save_repo_tarball(owner, name, sha_ref, dest, token)
            rec = {
                "repo": f"{owner}/{name}",
                "commit": sha_ref,
                "size": it.get("size",0),
                "stars": it.get("stargazers_count",0),
                "path": str(dest.resolve())
            }
            write_discovery({**rec, "fetched_at":"github"})
            rec["license_text"] = _best_license_text(dest)
            discovered.append(rec)

    return discovered
