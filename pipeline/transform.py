from jsonschema import validate
from pathlib import Path
import json

COMMON = json.loads(Path("schemas/common.schema.json").read_text(encoding="utf-8"))

def validate_records(records: list[dict]):
    for r in records:
        validate(instance=r, schema=COMMON)
