from dataclasses import dataclass
from typing import List, Optional, Dict, Any
import yaml
from pathlib import Path

@dataclass
class GitHubCfg:
    query: str
    max_repos: int = 10
    use_github: bool = False
    token_env: str = "GITHUB_TOKEN"

@dataclass
class SourcesCfg:
    github: GitHubCfg
    local_datasets: List[str]

@dataclass
class ComplianceCfg:
    license_allow: List[str]

@dataclass
class SecurityCfg:
    enable_sast: bool = True
    enable_secrets: bool = True
    enable_malware: bool = True

@dataclass
class CleaningCfg:
    drop_tests: bool = True
    max_file_mb: float = 1.0
    dedupe_level: str = "function"
    run_formatter: bool = False

@dataclass
class OutputCfg:
    type: str = "finetune"   # finetune | rag
    version: str = "v1"

@dataclass
class AppCfg:
    run_id: str
    sources: SourcesCfg
    compliance: ComplianceCfg
    security: SecurityCfg
    cleaning: CleaningCfg
    branch: str
    output: OutputCfg

def load_config(path: str) -> AppCfg:
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    # minimal validation
    def dget(d: Dict[str, Any], k: str, default=None):
        return d.get(k, default) if d else default

    gh = GitHubCfg(**cfg["sources"]["github"])
    sources = SourcesCfg(github=gh, local_datasets=dget(cfg["sources"], "local_datasets", []))
    compliance = ComplianceCfg(**cfg["compliance"])
    security = SecurityCfg(**cfg["security"])
    cleaning = CleaningCfg(**cfg["cleaning"])
    output = OutputCfg(**cfg["output"])
    return AppCfg(
        run_id=cfg["run_id"],
        sources=sources,
        compliance=compliance,
        security=security,
        cleaning=cleaning,
        branch=cfg["branch"],
        output=output,
    )

def ensure_dirs():
    for p in [
        "data/raw", "data/quarantine", "data/curated",
        "reports", "schemas"
    ]:
        Path(p).mkdir(parents=True, exist_ok=True)
