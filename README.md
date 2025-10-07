# Secure Data Curation Pipeline (Python) — README

Prepare **secure, reproducible, high-quality** datasets from Python repositories for **Fine-Tuning** or **RAG**.  
Implements discovery → license & security gating → cleaning & provenance → one branch (codegen/debugging/refactor/docs) → transformation to a **unified schema** → FT/RAG outputs → metrics & manifest.

---

## ✨ Why this exists
- **Automation**: scalable, repeatable dataset creation
- **Security by default**: license + secrets + SAST gating; fail-closed
- **Modularity**: pick one branch per run (codegen / debugging / refactor / docs)
- **Traceability**: full provenance & audit logs
- **Determinism**: same `run_id` + config ⇒ identical outputs

---

## 📦 Project Structure

```
code-curation/
├─ pipeline/
│  ├─ cli.py                # entrypoint (CLI)
│  ├─ config.py             # load config & ensure dirs
│  ├─ discover.py           # GitHub/local ingestion
│  ├─ license.py            # license detection (lightweight)
│  ├─ security.py           # secrets/SAST/malware heuristics
│  ├─ clean.py              # filter/dedupe helpers
│  ├─ log.py                # discovery/quarantine/provenance writers
│  ├─ branch_codegen.py     # branch: code generation (implemented)
│  ├─ branch_debug.py       # branch: debugging (implemented)
│  ├─ branch_refactor.py    # branch: refactor (implemented)
│  ├─ branch_docs.py        # branch: docs augmentation (implemented)
│  ├─ transform.py          # schema validate
│  ├─ finalize.py           # split/package/manifest
│  └─ metrics.py            # metrics summary
├─ configs/
│  ├─ default.yaml
│  ├─ tiny.yaml
│  └─ online.yaml           # online-only example (GitHub)
├─ schemas/
│  ├─ common.schema.json
│  └─ codegen.schema.json
├─ data/
│  ├─ raw/                  # downloaded sources
│  ├─ quarantine/           # failed security/compliance
│  └─ curated/              # outputs/{ft,rag}/v1/
├─ reports/
│  ├─ discovery.csv
│  ├─ quarantine.csv
│  ├─ provenance.jsonl
│  ├─ metrics.json
│  └─ MANIFEST.yaml
├─ examples/                # optional local repos for offline runs
├─ requirements.txt
├─ Makefile                 # optional helper targets
└─ README.md
```

---

## 🛠️ Requirements

- Python **3.10+**
- `pip install -r requirements.txt`
- (Recommended for online): a GitHub token exported as `GITHUB_TOKEN`

> **Windows note:** If `make` isn’t installed, use the Python commands shown below.

---

## 🚀 Quickstart (Online-Only)

1) **Create/verify** `configs/online.yaml` (choose your branch & output):
```yaml
run_id: "online-001"

sources:
  github:
    query: "language:Python stars:>5000"
    max_repos: 3
    use_github: true
    token_env: "GITHUB_TOKEN"
  local_datasets: []

compliance:
  license_allow: ["MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0"]

security:
  enable_sast: true
  enable_secrets: true
  enable_malware: true

cleaning:
  drop_tests: true
  max_file_mb: 1.0
  dedupe_level: "file"
  run_formatter: false

branch: "codegen"          # choose: debugging | codegen | refactor | docs
output:
  type: "finetune"         # choose: finetune | rag
  version: "v1"
```

2) **Export GitHub token** (do not put tokens in YAML!)
- PowerShell:
  ```powershell
  $env:GITHUB_TOKEN="ghp_your_token_here"
  ```
- bash:
  ```bash
  export GITHUB_TOKEN=ghp_your_token_here
  ```

3) **Run**
```bash
python -m pipeline.cli selftest
python -m pipeline.cli run --config configs/online.yaml
```

4) **Check outputs**
- FT: `data/curated/ft/v1/{train,val,test}.jsonl`
- RAG: `data/curated/rag/v1/chunks.jsonl` (if `output.type: rag`)
- Reports: `reports/{discovery.csv, quarantine.csv, provenance.jsonl, metrics.json, MANIFEST.yaml}`

---

## 🧪 Optional: Tiny Offline Run

Put a small repo under `examples/sample_py_repos/<your_repo>/` with a permissive `LICENSE` (MIT/Apache/BSD).  
Then:
```bash
python -m pipeline.cli run --config configs/tiny.yaml
```

---

## 🧩 Branches (choose one per run)

- **codegen**: `(signature + docstring) → function body`  
- **debugging**: `buggy snippet → fixed snippet` (rules: `== None`→`is None`, mutable defaults, bare `except:`)
- **refactor**: `before → after` (rules: `%`→f-string, `type(x)==T`→`isinstance(x,T)`, `== None`→`is None`)
- **docs**: `code without docstring → code with generated docstring`

> If a branch produces `0` records, widen discovery (more repos / tests), or switch branch to `codegen` for immediate results.

---

## 🧱 Gating & Cleaning

- **License allowlist**: `["MIT", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0"]`
- **Security checks** (heuristic stubs): secrets, SAST patterns, simple malware indicators
- **Fail-closed policy**: failing repos/files are moved to `data/quarantine/` and recorded in `reports/quarantine.csv`
- **Cleaning**: drop tests (configurable), size limit, dedupe by file or function, UTF-8 formatting
- **Provenance**: every decision is logged in `reports/provenance.jsonl`

---

## 🔄 Unified Schema (Step 5)

Every extracted record conforms to **one** shape and is validated by `schemas/common.schema.json`.

```json
{
  "id": "uuid",
  "task": "codegen|debugging|refactor|docs",
  "input": "...",
  "output": "...",
  "metadata": {
    "repo": "owner/name",
    "path": "path/to/file.py",
    "commit": "abcdef",
    "license": "Apache-2.0",
    "hash": "sha256:...",
    "checks": {"license": "pass", "secrets": "pass", "sast": "pass"},
    "split": "train|val|test"
  }
}
```

- Extra branch-specific info may appear inside `metadata` (e.g., `"refactor_types"`, `"quality_flags"`).

---

## 📤 Outputs (Step 6)

### Fine-Tuning (`output.type: finetune`)
- Files: `data/curated/ft/v1/{train,val,test}.jsonl`
- Line structure:
```json
{
  "instruction": "Generate the function body that matches the signature and docstring.",
  "input": "<signature + docstring or branch-specific prompt>",
  "output": "<target>",
  "metadata": { ... }
}
```

### RAG (`output.type: rag`)
- Files in `data/curated/rag/v1/`:
  - `chunks.jsonl`: `{"id": "...", "text": "<input>\\n<output>", "metadata": {...}}`
  - `embeddings.npy` / `ids.npy`: placeholders (optional)
  - (FAISS index optional)

---

## 📊 Finalization & Metrics (Step 7)

- **Deterministic split** (hash of `id`): ~80/10/10 train/val/test
- `reports/MANIFEST.yaml`:
  ```
  dataset: python-curation
  version: v1
  created_at: YYYY-MM-DD
  records:
    train: <n>
    val: <n>
    test: <n>
  hash: sha256:<manifest_hash>
  ```
- `reports/metrics.json` includes:
  - `run_id`, `num_repos`, `files_scanned`, `files_kept`, `quarantined`
  - `dedup_ratio`
  - `branch_counts` (e.g., `{"codegen_records": 123}`)
  - `quality` (branch-specific flags, e.g., `docstring_presence_rate`)

---

## 🧭 Usage Cheatsheet

**Online run (recommended):**
```bash
python -m pipeline.cli run --config configs/online.yaml
```

**Switch branch/output** (edit YAML):
```yaml
branch: "refactor"   # or: codegen | debugging | docs
output:
  type: "rag"        # or: finetune
  version: "v1"
```

**Windows without `make`:**
```powershell
python -m pipeline.cli selftest
python -m pipeline.cli run --config configs/online.yaml
```

**With `make` (optional):**
```make
make run CFG=configs/online.yaml
make tiny
make test
make clean
```

---

## 🧰 Troubleshooting

- **`Branch 'debugging' produced 0 records`**  
  Not an error; the rules didn’t find matches. Try:
  - `branch: "codegen"` for immediate results, **or**
  - increase `max_repos`, set `drop_tests: false`, `dedupe_level: "function"`.

- **`make` not recognized (Windows)**  
  Use Python commands (no `make` needed) or install via scoop/choco/winget.

- **GitHub rate limit**  
  Export `GITHUB_TOKEN`. Reduce `max_repos` if needed.

- **SyntaxWarning: invalid escape sequence**  
  Benign. To silence:
  ```python
  import warnings
  warnings.filterwarnings("ignore", "invalid escape sequence", SyntaxWarning)
  ```

- **Empty outputs**  
  Loosen cleaning limits, increase repos, or switch branch.

---

## ✅ Success Criteria (per spec)

- **Reproducible**: same `run_id` + config ⇒ identical artifacts  
- **Security gates enforced**: failing items quarantined; no leakage  
- **Audit trail**: provenance for kept/dropped/quarantined  
- **One branch end-to-end**: records validate 100% against schemas  
- **Metrics**: counts & simple quality checks in `reports/metrics.json`

---

## 🔒 Security Notes

- Treat **any scanner error** as failure → quarantine (fail-closed).
- Don’t commit secrets or tokens; keep tokens in env vars.
- Allowlist licenses: MIT / BSD / Apache-2.0 by default.

---

## 🧪 Minimal Tests

- **Unit**: hashing, dedupe, schema validation
- **Integration**: tiny run finishes quickly
- **Determinism**: repeat run with same config → identical splits & counts

---

## 📜 License

- Add a LICENSE to your **pipeline repo** (e.g., MIT).  
- Source repositories are curated from GitHub; the pipeline enforces license allowlisting.

---

## 🙋 FAQ

**Q: How do I pick the easiest branch?**  
A: Use `codegen` first — it tends to produce non-zero results quickly on real repos.

**Q: Can I run without a GitHub token?**  
A: Yes, but rate limits are lower. Keep `max_repos` small or add a token.

**Q: Where do I see exactly what was kept or dropped?**  
A: `reports/provenance.jsonl` (line per decision) and `reports/quarantine.csv`.

---

Happy curating! If you get stuck, share the last 10 run lines and `reports/metrics.json` and we’ll debug fast.
