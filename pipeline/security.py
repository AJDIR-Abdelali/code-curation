import re
from typing import Tuple

# Simple heuristics (replace with Bandit/semgrep in production)
SECRET_PATTERNS = [
    re.compile(r"AKIA[0-9A-Z]{16}"),            # AWS key
    re.compile(r"(?i)api[_-]?key\s*=\s*['\"][A-Za-z0-9_\-]{16,}"),
    re.compile(r"(?i)secret\s*=\s*['\"][^'\"]{6,}"),
    re.compile(r"-----BEGIN (RSA|DSA|EC) PRIVATE KEY-----"),
]
SAST_PATTERNS = [
    re.compile(r"\beval\("),
    re.compile(r"\bexec\("),
    re.compile(r"os\.system\("),
    re.compile(r"subprocess\.Popen\("),
]
MALWARE_PATTERNS = [
    re.compile(r"base64\.b64decode\([^)]{0,80}\)"),
    re.compile(r"import\s+socket;.*connect", re.DOTALL),
]

def check_secrets(text: str) -> bool:
    if text is None: return False
    for rx in SECRET_PATTERNS:
        if rx.search(text): return True
    return False

def check_sast(text: str) -> bool:
    if text is None: return False
    for rx in SAST_PATTERNS:
        if rx.search(text): return True
    return False

def check_malware(text: str) -> bool:
    if text is None: return False
    for rx in MALWARE_PATTERNS:
        if rx.search(text): return True
    return False

def run_all(text: str, enable_sast=True, enable_secrets=True, enable_malware=True) -> Tuple[str, str]:
    reasons = []
    if enable_secrets and check_secrets(text): reasons.append("secrets")
    if enable_sast and check_sast(text): reasons.append("sast")
    if enable_malware and check_malware(text): reasons.append("malware")
    if reasons:
        return "fail", ",".join(reasons)
    return "pass", ""
