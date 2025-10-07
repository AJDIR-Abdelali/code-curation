import re
from typing import Dict

KNOWN = {
    "apache": "Apache-2.0",
    "mit": "MIT",
    "bsd": "BSD-3-Clause",
    "bsd-2": "BSD-2-Clause",
    "bsd 3": "BSD-3-Clause",
}

def detect_license(license_text: str) -> str | None:
    t = (license_text or "").lower()
    if "apache license" in t:
        return "Apache-2.0"
    if "mit license" in t or re.search(r"\bpermission\s+is\s+hereby\s+granted\b", t):
        return "MIT"
    if "bsd license" in t or "redistribution and use" in t:
        # naive, default to BSD-3-Clause
        return "BSD-3-Clause"
    return None

def allowed(license_id: str | None, allow_list: list[str]) -> bool:
    if not license_id: return False
    return license_id in set(allow_list)
