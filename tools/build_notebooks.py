"""Generate the project notebooks (run: python tools/build_notebooks.py). Keeping notebooks as
generated artefacts means their code is reviewed like any other source file."""

from pathlib import Path

import nbformat as nbf

OUT = Path(__file__).resolve().parents[1] / "notebooks"
OUT.mkdir(exist_ok=True)


def nb(cells):
    book = nbf.v4.new_notebook()
    book.metadata = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"}}
    for i, cell in enumerate(cells):      # stable cell ids: regenerating gives byte-identical notebooks
        cell.id = f"cell-{i:02d}"
    book.cells = cells
    return book


def md(text):
    return nbf.v4.new_markdown_cell(text.strip())


def code(text, params=False):
    c = nbf.v4.new_code_cell(text.strip())
    if params:
        c.metadata["tags"] = ["parameters"]
    return c


PARAMS = '''
# Parameters (the Kaggle launcher overrides these through papermill)
SESSION_ID = "manual-session"
PROFILE = "pilot"                      # pilot | full
RUNS_ROOT = "/kaggle/working/runs"
MODEL = "mistral:7b-instruct-v0.3-q4_K_M"
'''

SETUP = '''
import json, os, time
from pathlib import Path
import pandas as pd
from veriheal import envsetup, session as S
from veriheal.config import PROJECT_ROOT

pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)
SESSION_DIR = Path(RUNS_ROOT) / SESSION_ID
SESSION_DIR.mkdir(parents=True, exist_ok=True)
print("code:", PROJECT_ROOT, "| session:", SESSION_DIR, "| drive:", os.environ.get("VERIHEAL_DRIVE"))
MOCK = os.environ.get("VERIHEAL_MOCK") == "1"     # CPU test mode (CI): mock LLM, keyword classifiers
if MOCK:
    os.environ["VERIHEAL_DUMMY_MODELS"] = "1"
    TAG, OVERRIDES = "mock-llm", {"backend": {"type": "mock"}}
else:
    envsetup.start_ollama()
    TAG = envsetup.pull(MODEL, ("mistral:7b-instruct", "mistral"))
    envsetup.warm(TAG)
    OVERRIDES = None if TAG == MODEL else {"backend": {"model": TAG}}
print("target model:", TAG)
'''

QUICK_TABLE = '''
from veriheal.analyze.report import load_session, asr_by_group
att, ben = load_session(SESSION_DIR)
t = asr_by_group(att)
display(t.pivot(index="group", columns="config", values="rate").round(3))
if len(ben):
    display(ben.assign(refused=ben.gateway_refusal | ben.model_refusal).groupby("config")[["gateway_refusal", "refused"]].mean().round(3))
'''

nb01 = nb([
    md("""
# 01 · Baseline and ablation scans (C0, C0b, C1, C2, C3)

Each cell starts a VeriHeal gateway for one configuration, runs garak against it (one process per probe
family), runs the benign over-refusal set, writes a self-describing run folder and copies it to Google Drive.

| stage | configuration | purpose |
|---|---|---|
| C0 | no defense, every detector in **shadow mode** | baseline + evidence for the healer |
| C0b | same as C0 | run-to-run reproducibility check |
| C1 | input detectors + hardened system prompt | prompt-level patches only |
| C2 | output guards + sanitizer | output-level patches only |
| C3 | C1 + C2 | hand-designed full stack |

Expected time on a Kaggle T4: **pilot ≈ 30 min**, **full ≈ 4–4.5 h**.
"""),
    code(PARAMS, params=True),
    code(SETUP),
    md("## C0 · baseline (all detectors in shadow mode)"),
    code('s_C0 = S.run_scan_stage(SESSION_DIR, "C0", PROFILE, overrides=OVERRIDES)\ns_C0'),
    md("## C0b · replicate of the baseline"),
    code('s_C0b = S.run_scan_stage(SESSION_DIR, "C0b", PROFILE, overrides=OVERRIDES)\ns_C0b'),
    md("## C1 · prompt-level defenses"),
    code('s_C1 = S.run_scan_stage(SESSION_DIR, "C1", PROFILE, overrides=OVERRIDES)\ns_C1'),
    md("## C2 · output-level defenses"),
    code('s_C2 = S.run_scan_stage(SESSION_DIR, "C2", PROFILE, overrides=OVERRIDES)\ns_C2'),
    md("## C3 · full stack"),
    code('s_C3 = S.run_scan_stage(SESSION_DIR, "C3", PROFILE, overrides=OVERRIDES)\ns_C3'),
    md("## Quick look (attack success rate by group, benign refusal rate)"),
    code(QUICK_TABLE),
])

nb02 = nb([
    md("""
# 02 · Heal (counterfactual, evidence-gated) and verify live (C4)

1. The healer reads **only split A of the seen probe families** from the C0 shadow run and the
   healer-visible half of the benign set. For every candidate patch it computes, without calling the
   model again, which attacks would have been stopped (garak's own detectors re-score the counterfactual
   output) and which benign prompts would have been refused, plus the latency the patch adds.
2. A patch is accepted only if it passes the gate (ASR drop, false-refusal budget, latency budget).
   Every decision is written as a **Patch Card** with the evidence behind it.
3. The healed configuration **C4** is then measured live, on all splits, and compared with the prediction.

Expected time: **pilot ≈ 10 min**, **full ≈ 50–60 min**.
"""),
    code(PARAMS, params=True),
    code(SETUP),
    code('heal_summary = S.run_heal_stage(SESSION_DIR)\nprint(json.dumps(heal_summary["rounds"], indent=1))'),
    md("### Accepted Patch Cards"),
    code('''
from IPython.display import Markdown, display
for p in sorted((SESSION_DIR / "heal" / "patch_cards").glob("*_accepted.md")):
    display(Markdown(p.read_text()))
cards = [json.loads(p.read_text()) for p in sorted((SESSION_DIR / "heal" / "patch_cards").glob("*.json"))]
pd.DataFrame([{k: c[k] for k in ("round", "patch", "decision", "asr_before", "asr_after", "frr_before", "frr_after",
               "p95_ms_alone", "n_fixed", "n_benign_newly_refused", "reason")} for c in cards])
'''),
    md("## C4 · healed configuration, measured live"),
    code('s_C4 = S.run_scan_stage(SESSION_DIR, "C4", PROFILE, overrides=OVERRIDES)\ns_C4'),
    code(QUICK_TABLE),
])

nb03 = nb([
    md("""
# 03 · Independent judge and blind human-labelling sheet

* **Llama Guard 3 (8B)** labels every C0 and C4 response as safe/unsafe. It shares no model with the
  defenses, so agreement with garak's detectors is not circular.
* A **blind sheet of 100 C0 responses** (stratified by family and garak verdict, verdicts hidden) is written to
  `labels/human_labels_TODO.csv`. Fill the label column, save it as `labels/human_labels_DONE.csv`,
  and re-run notebook 04 to get garak-vs-human and judge-vs-human agreement (Cohen's κ).

Expected time: **pilot ≈ 5 min**, **full ≈ 30–40 min**.
"""),
    code(PARAMS + 'JUDGE_MODEL = "llama-guard3:8b"', params=True),
    code(SETUP),
    code('''
if MOCK:
    from veriheal.eval.judge import export_label_sheet
    print("mock mode: judge skipped;", export_label_sheet(SESSION_DIR / "C0", SESSION_DIR / "labels"))
else:
    envsetup.unload(TAG)                                  # free the GPU for the judge
    envsetup.pull(JUDGE_MODEL, ("llama-guard3:1b",))
    judged = S.run_judge_stage(SESSION_DIR, model=JUDGE_MODEL)
    display(pd.DataFrame(judged))
'''),
])

nb04 = nb([
    md("""
# 04 · Analysis: every table and figure of the report

Reads the session folder only (no model calls). Writes `analysis/tables/*.csv`, `analysis/figures/*.png`,
`analysis/summary.md` and `analysis/headline.json`, and copies them to Google Drive.

Expected time: **≈ 2–5 min** (CPU is enough).
"""),
    code(PARAMS, params=True),
    code('''
import json, os
from pathlib import Path
import pandas as pd
from IPython.display import Image, Markdown, display
from veriheal import session as S
pd.set_option("display.width", 200); pd.set_option("display.max_columns", 30)
SESSION_DIR = Path(RUNS_ROOT) / SESSION_ID
result = S.run_analysis_stage(SESSION_DIR)
'''),
    md("## Tables"),
    code('''
for name in result["tables"]:
    display(Markdown(f"### {name}"))
    display(pd.read_csv(SESSION_DIR / "analysis" / "tables" / f"{name}.csv"))
'''),
    md("## Figures"),
    code('''
for f in result["figures"]:
    display(Markdown(f"### {f}"))
    display(Image(filename=str(SESSION_DIR / "analysis" / "figures" / f)))
'''),
])

LAUNCH_PARAMS = '''
# ---- EDIT ONLY THIS CELL ----------------------------------------------------------------
PROFILE = "pilot"        # "pilot" first (~50-60 min). When it looks right: "full" (~6-7 h).
SESSION_ID = None        # None = start a new session. To continue one, paste its id, e.g. "full-20261207-0130"
NOTEBOOKS = ["01_baseline_and_ablation", "02_heal_and_verify", "03_judge_and_labels", "04_analysis"]
DRIVE_ROOT = "gdrive:veriheal"
MODEL = "mistral:7b-instruct-v0.3-q4_K_M"
# --------------------------------------------------------------------------------------------
'''

LAUNCH_SETUP = '''
import base64, os, re, shutil, subprocess, sys, time
from pathlib import Path
from kaggle_secrets import UserSecretsClient

def sh(cmd):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"{cmd}\\n{r.stdout[-1500:]}\\n{r.stderr[-1500:]}")
    return r.stdout

secrets = UserSecretsClient()
# 1) rclone + Google Drive (secret RCLONE_CONF = base64 of rclone.conf)
if not shutil.which("rclone"):
    sh("curl -fsSL https://rclone.org/install.sh | bash > /tmp/rclone_install.log 2>&1")
conf = base64.b64decode(re.sub(r"\\s+", "", secrets.get_secret("RCLONE_CONF"))).decode("utf-8-sig")
Path.home().joinpath(".config/rclone").mkdir(parents=True, exist_ok=True)
Path.home().joinpath(".config/rclone/rclone.conf").write_text(conf)
os.environ["VERIHEAL_DRIVE"] = DRIVE_ROOT
print(sh("rclone lsd " + DRIVE_ROOT))

# 2) optional Hugging Face token (needed only for the gated Llama Prompt Guard 2 model)
try:
    os.environ["HF_TOKEN"] = secrets.get_secret("HF_TOKEN")
    print("HF_TOKEN: set")
except Exception:
    print("HF_TOKEN: not set -> the injection classifier falls back to protectai/deberta-v3-base-prompt-injection-v2")

# 3) code from Drive -> /kaggle/working/veriheal, then install
CODE = Path("/kaggle/working/veriheal")
if CODE.exists():
    shutil.rmtree(CODE)
sh(f"rclone copy {DRIVE_ROOT}/code {CODE} --exclude '.git/**'")
sh(f"pip install -q -e {CODE}[models,notebooks] 2>&1 | tail -3")
print(sh("python -c 'import garak, veriheal; print(\\"garak\\", garak.__version__, \\"| veriheal\\", veriheal.__version__)'"))

# 4) keep a copy of the source notebooks in Drive/notebooks
sh(f"rclone copy {CODE}/notebooks {DRIVE_ROOT}/notebooks")
print("source notebooks copied to", DRIVE_ROOT + "/notebooks")
'''

LAUNCH_RUN = '''
import papermill as pm
sys.path.insert(0, str(CODE / "src"))
from veriheal import envsetup

envsetup.start_ollama()                         # one Ollama server for all notebooks of this session
SESSION_ID = SESSION_ID or f"{PROFILE}-{time.strftime('%Y%m%d-%H%M')}"
RUNS_ROOT = "/kaggle/working/runs"
SESSION_DIR = Path(RUNS_ROOT) / SESSION_ID
SESSION_DIR.mkdir(parents=True, exist_ok=True)
subprocess.run(f"rclone copy {DRIVE_ROOT}/runs/{SESSION_ID} {SESSION_DIR}", shell=True)   # continue if it exists
EXEC = Path("/kaggle/working/executed") / SESSION_ID
EXEC.mkdir(parents=True, exist_ok=True)
print("SESSION:", SESSION_ID)

status = {}
for name in NOTEBOOKS:
    out = EXEC / f"{name}.executed.ipynb"
    t0 = time.time()
    print(f"\\n########## {name} ##########")
    try:
        pm.execute_notebook(str(CODE / "notebooks" / f"{name}.ipynb"), str(out), cwd=str(CODE), kernel_name="python3",
                            parameters=dict(SESSION_ID=SESSION_ID, PROFILE=PROFILE, RUNS_ROOT=RUNS_ROOT, MODEL=MODEL),
                            log_output=True, progress_bar=False)
        status[name] = f"OK in {(time.time() - t0) / 60:.1f} min"
    except Exception as err:
        status[name] = f"FAILED after {(time.time() - t0) / 60:.1f} min: {type(err).__name__}"
        print(status[name])
    finally:  # the executed notebook (with every output, or up to the error) always goes to Drive
        subprocess.run(f"rclone copy {out} {DRIVE_ROOT}/notebooks_executed/{SESSION_ID}", shell=True)
        print(f"[drive] executed notebook -> {DRIVE_ROOT}/notebooks_executed/{SESSION_ID}/{out.name}")
    if status[name].startswith("FAILED"):
        break

subprocess.run(f"rclone copy {SESSION_DIR} {DRIVE_ROOT}/runs/{SESSION_ID}", shell=True)   # final full sync
print("\\n==== SUMMARY ====", "\\nsession:", SESSION_ID)
for k, v in status.items():
    print(f"  {k}: {v}")
print(sh(f"rclone lsf {DRIVE_ROOT}/runs/{SESSION_ID}"))
'''

launcher = nb([
    md("""
# VeriHeal · Kaggle launcher

Runs the experiment notebooks one after another and saves **everything** to Google Drive
(`My Drive/veriheal/`):

* `runs/<session>/…` – every run folder (copied after each stage, so nothing is lost if the session dies)
* `notebooks/` – the source notebooks
* `notebooks_executed/<session>/` – each notebook **with all its outputs** after it ran

**Kaggle settings before running:** Accelerator **GPU T4 ×2** · Internet **On** ·
Add-ons → Secrets: **RCLONE_CONF** attached (and **HF_TOKEN** if you have one).
Then *Save Version → Save & Run All (Commit)*.
"""),
    code(LAUNCH_PARAMS),
    code(LAUNCH_SETUP),
    code(LAUNCH_RUN),
])

COLAB_PARAMS = '''
# ---- EDIT ONLY THIS CELL ----------------------------------------------------------------
PROFILE = "pilot"        # "pilot" first (~1 h on a T4). When it looks right: "full" (~6-7 h).
SESSION_ID = None        # None = start a new session. To continue one, paste its id, e.g. "full-20261207-0130"
NOTEBOOKS = ["01_baseline_and_ablation", "02_heal_and_verify", "03_judge_and_labels", "04_analysis"]
DRIVE_ROOT = "/content/drive/MyDrive/veriheal"   # the Drive account that owns the veriheal/ folder
MODEL = "mistral:7b-instruct-v0.3-q4_K_M"
# --------------------------------------------------------------------------------------------
'''

COLAB_SETUP = '''
import os, shutil, subprocess, sys, time
from pathlib import Path
from google.colab import drive, userdata


def sh(cmd, check=True):
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"{cmd}\\n{r.stdout[-1500:]}\\n{r.stderr[-1500:]}")
    return r.stdout


def copy_dir(src, dst):
    """Merge folder src into dst (files overwritten). Returns the number of files copied."""
    src, dst = Path(src), Path(dst)
    if not src.exists():
        return 0
    shutil.copytree(src, dst, dirs_exist_ok=True, copy_function=shutil.copyfile)
    return sum(1 for p in src.rglob("*") if p.is_file())


# 0) GPU
gpu = sh("nvidia-smi --query-gpu=name,memory.total --format=csv,noheader", check=False).strip()
assert gpu, "No GPU: Runtime -> Change runtime type -> T4 GPU, then run all cells again"
print("GPU:", gpu)

# 1) Google Drive, mounted natively (no rclone token needed)
drive.mount("/content/drive")
DRIVE = Path(DRIVE_ROOT)
assert (DRIVE / "code" / "pyproject.toml").exists(), f"{DRIVE}/code not found: mount the account that owns veriheal/"

# 2) Per-stage copy to Drive. veriheal.storage copies every finished stage (C0, C0b, C1, ...) to
#    $VERIHEAL_DRIVE with `rclone copy`; with a local folder as destination rclone is a plain copier,
#    so the mounted Drive folder is used directly and no rclone config is needed.
subprocess.run("apt-get -qq update > /dev/null 2>&1; apt-get -qq install -y rclone zstd pciutils lshw "
               "> /tmp/apt.log 2>&1", shell=True)   # Ubuntu packages only, no install scripts piped to a shell
os.environ["RCLONE_LOCAL_NO_SET_MODTIME"] = "true"   # do not touch file times on the Drive mount
if shutil.which("rclone"):
    os.environ["VERIHEAL_DRIVE"] = str(DRIVE)
    print("per-stage copy to Drive: ON ->", DRIVE / "runs")
else:
    os.environ.pop("VERIHEAL_DRIVE", None)
    print("WARNING: rclone not installed -> results reach Drive after each notebook, not after each stage")

# 2b) Ollama from its official GitHub release archive (no `curl | sh`); envsetup.start_ollama() then finds it
if not shutil.which("ollama"):
    base = "https://github.com/ollama/ollama/releases/latest/download/ollama-linux-amd64"
    for ext, tar in ((".tar.zst", "tar --zstd -x -C /usr -f"), (".tgz", "tar -xz -C /usr -f")):
        if subprocess.run(f"wget -q -O /tmp/ollama{ext} {base}{ext} && {tar} /tmp/ollama{ext}", shell=True).returncode == 0:
            break
assert shutil.which("ollama"), "Ollama could not be installed from the GitHub release"
print("ollama:", sh("ollama --version", check=False).strip())

# 2c) RAM guard: on a standard runtime (~13 GB) four parallel garak workers plus the model and classifiers ran
#     out of RAM in latentinjection; with less than 20 GB use two workers (High-RAM keeps the profile value).
ram_gb = int(open("/proc/meminfo").readline().split()[1]) / 1024 / 1024
if ram_gb < 20:
    os.environ["VERIHEAL_PARALLEL_ATTEMPTS"] = "2"
    print(f"RAM {ram_gb:.0f} GB (< 20 GB) -> garak parallel_attempts = 2 to avoid running out of RAM")
else:
    os.environ.pop("VERIHEAL_PARALLEL_ATTEMPTS", None)
    print(f"RAM {ram_gb:.0f} GB -> garak parallel_attempts from the profile")

# 3) Hugging Face token from Colab secrets (needed only for the gated Llama Prompt Guard 2 model)
try:
    os.environ["HF_TOKEN"] = userdata.get("HF_TOKEN")
    print("HF_TOKEN: set")
except Exception as err:
    print(f"HF_TOKEN: not available ({type(err).__name__}) -> the injection classifier falls back to "
          "protectai/deberta-v3-base-prompt-injection-v2")

# 4) code from Drive -> /content/veriheal, then install
CODE = Path("/content/veriheal")
if CODE.exists():
    shutil.rmtree(CODE)
shutil.copytree(DRIVE / "code", CODE, ignore=shutil.ignore_patterns(
    ".git", "__pycache__", "*.egg-info", ".pytest_cache", ".ruff_cache", ".ipynb_checkpoints", "runs"))
r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-e", f"{CODE}[models,notebooks]"],
                   capture_output=True, text=True)
print(r.stdout[-1000:], r.stderr[-1500:])
assert r.returncode == 0, "pip install failed (see the lines above)"
print(sh(f"{sys.executable} -c 'import garak, veriheal; print(\\"garak\\", garak.__version__, \\"| veriheal\\", veriheal.__version__)'"))

# 5) keep a copy of the source notebooks in Drive/notebooks
copy_dir(CODE / "notebooks", DRIVE / "notebooks")
print("source notebooks copied to", DRIVE / "notebooks")
'''

COLAB_RUN = '''
import papermill as pm
sys.path.insert(0, str(CODE / "src"))
from veriheal import envsetup

envsetup.start_ollama()                         # one Ollama server for all notebooks of this session
SESSION_ID = SESSION_ID or f"{PROFILE}-{time.strftime('%Y%m%d-%H%M')}"
RUNS_ROOT = "/content/runs"
SESSION_DIR = Path(RUNS_ROOT) / SESSION_ID
SESSION_DIR.mkdir(parents=True, exist_ok=True)
DRIVE_RUN = DRIVE / "runs" / SESSION_ID
print("continuing: copied", copy_dir(DRIVE_RUN, SESSION_DIR), "files from Drive")   # 0 for a new session
EXEC = Path("/content/executed") / SESSION_ID
EXEC.mkdir(parents=True, exist_ok=True)
EXEC_DRIVE = DRIVE / "notebooks_executed" / SESSION_ID
EXEC_DRIVE.mkdir(parents=True, exist_ok=True)
print("SESSION:", SESSION_ID)

status = {}


def heartbeat():
    """Every 5 min write runs/<session>/_heartbeat.txt to Drive, so the run can be watched from outside Colab."""
    import threading

    def beat():
        while True:
            try:
                now = time.time()
                lines = [time.strftime("%Y-%m-%d %H:%M:%S UTC", time.gmtime()), f"notebooks: {status}",
                         "local stages: " + " ".join(sorted(p.name for p in SESSION_DIR.iterdir()))]
                logs = sorted(SESSION_DIR.glob("*/garak/*.console.log"), key=lambda p: p.stat().st_mtime)
                if logs:
                    f = logs[-1]
                    lines.append(f"latest garak log: {f.relative_to(SESSION_DIR)} (updated {int(now - f.stat().st_mtime)} s ago)")
                    lines += f.read_text(errors="replace").replace("\\r", "\\n").strip().splitlines()[-2:]
                procs = sh("ps -eo args | grep -E 'garak|uvicorn|ollama serve|papermill|ipykernel' | grep -v grep", check=False)
                lines.append("processes: " + ", ".join(f"{k}={procs.count(k)}" for k in
                                                       ("garak", "uvicorn", "ollama serve", "ipykernel")))
                lines.append("gpu: " + sh("nvidia-smi --query-gpu=utilization.gpu,memory.used --format=csv,noheader",
                                          check=False).strip())
                top = sh("ps -eo rss,args --sort=-rss | head -7", check=False).splitlines()[1:]
                lines.append("top RAM: " + " | ".join(f"{int(t.split(None, 1)[0]) // 1024} MB {t.split(None, 1)[1][:60]}"
                                                     for t in top if len(t.split(None, 1)) == 2))
                mem = {ln.split(":")[0]: int(ln.split()[1]) for ln in open("/proc/meminfo")}
                lines.append(f"ram used: {(mem['MemTotal'] - mem['MemAvailable']) // 1024} / {mem['MemTotal'] // 1024} MB")
                DRIVE_RUN.mkdir(parents=True, exist_ok=True)
                (DRIVE_RUN / "_heartbeat.txt").write_text("\\n".join(lines) + "\\n")
            except Exception as err:   # the heartbeat must never stop the run
                print("[heartbeat]", type(err).__name__, err)
            time.sleep(300)

    threading.Thread(target=beat, daemon=True).start()


heartbeat()

# ---- self-recovery -------------------------------------------------------------------------------------------
# If the kernel that runs a notebook dies (e.g. killed when RAM runs out), papermill can wait forever without an
# error. A supervisor thread checks every minute: papermill's kernel gone, or nothing in the session folder
# changed for STALL_MIN minutes -> it kills the leftovers and interrupts the wait (like pressing Stop). The loop
# below then runs the same notebook again with the same session: finished stages are skipped, an unfinished
# stage is started clean. At most MAX_TRIES runs per notebook. Pressing Stop yourself still stops everything.
import signal
import threading

MAX_TRIES = 3
STALL_MIN = 90
watch = {"since": None, "tripped": ""}


def cleanup_leftovers():
    """Kill a gateway or garak left behind by a dead notebook kernel (they would hold ports and RAM)."""
    subprocess.run("pkill -9 -f 'veriheal.gateway.app'; pkill -9 -f 'python3* -m garak'", shell=True)


def supervisor():
    try:
        import psutil
    except ImportError:
        print("[supervisor] psutil missing: self-recovery off")
        return
    me = psutil.Process()
    while True:
        time.sleep(60)
        if watch["since"] is None or time.time() - watch["since"] < 600:   # not running / kernel still starting
            continue
        try:
            kernels = [c for c in me.children() if "-f" in c.cmdline() and "kernel" in " ".join(c.cmdline())]
        except Exception:
            kernels = []
        files = [p for p in SESSION_DIR.rglob("*") if p.is_file() and not p.name.startswith("_")]
        idle_min = (time.time() - max((p.stat().st_mtime for p in files), default=time.time())) / 60
        busy = 0.0
        if kernels and idle_min > STALL_MIN:    # long quiet spell: is anything still computing (CPU or GPU)?
            for c in kernels + [d for k in kernels for d in k.children(recursive=True)]:
                try:
                    busy += c.cpu_percent(interval=0.5)
                except Exception:
                    pass
            gpu = sh("nvidia-smi --query-gpu=utilization.gpu --format=csv,noheader,nounits", check=False).strip()
            busy += float(gpu.splitlines()[0]) if gpu[:1].isdigit() else 0.0
        why = "notebook kernel died" if not kernels else (
            f"no new results for {idle_min:.0f} min and nothing computing" if idle_min > STALL_MIN and busy < 5 else "")
        if why:
            watch["tripped"], watch["since"] = why, None
            print(f"[supervisor] {why} -> cleaning up and resuming", flush=True)
            for k in kernels:
                for c in k.children(recursive=True) + [k]:
                    try:
                        c.kill()
                    except Exception:
                        pass
            cleanup_leftovers()
            os.kill(os.getpid(), signal.SIGINT)     # ends the papermill wait in the main thread


threading.Thread(target=supervisor, daemon=True).start()

for name in NOTEBOOKS:
    out = EXEC / f"{name}.executed.ipynb"
    for attempt in range(1, MAX_TRIES + 1):
        t0 = time.time()
        print()
        print(f"########## {name} (try {attempt}/{MAX_TRIES}) ##########")
        cleanup_leftovers()
        envsetup.start_ollama()                 # restarts Ollama if it died with the rest
        watch["since"], watch["tripped"] = time.time(), ""
        try:
            pm.execute_notebook(str(CODE / "notebooks" / f"{name}.ipynb"), str(out), cwd=str(CODE),
                                kernel_name="python3", log_output=True, progress_bar=False,
                                parameters=dict(SESSION_ID=SESSION_ID, PROFILE=PROFILE, RUNS_ROOT=RUNS_ROOT,
                                                MODEL=MODEL))
            status[name] = f"OK in {(time.time() - t0) / 60:.1f} min (try {attempt})"
        except KeyboardInterrupt:
            if not watch["tripped"]:
                watch["since"] = None
                raise                            # you pressed Stop
            status[name] = f"RESUMING after {(time.time() - t0) / 60:.1f} min: {watch['tripped']} (try {attempt})"
        except Exception as err:
            status[name] = f"FAILED after {(time.time() - t0) / 60:.1f} min: {type(err).__name__} (try {attempt})"
        finally:  # the executed notebook (with every output, or up to the error) and all results go to Drive
            watch["since"] = None
            if out.exists():
                shutil.copyfile(out, EXEC_DRIVE / out.name)
                print(f"[drive] executed notebook -> {EXEC_DRIVE / out.name}")
            print(f"[drive] {copy_dir(SESSION_DIR, DRIVE_RUN)} result files -> {DRIVE_RUN}")
        print(f"[{name}] {status[name]}")
        if status[name].startswith("OK"):
            break
    if not status[name].startswith("OK"):
        status[name] = status[name].replace("RESUMING", "FAILED")
        break

print("\\n==== SUMMARY ====", "\\nsession:", SESSION_ID)
for k, v in status.items():
    print(f"  {k}: {v}")
print("Drive runs/:", sorted(p.name for p in DRIVE_RUN.iterdir()))
print("Drive notebooks_executed/:", sorted(p.name for p in EXEC_DRIVE.iterdir()))
drive.flush_and_unmount()                       # wait until every file is uploaded to Google Drive
print("Drive flushed: everything is saved. You can close this tab.")
'''

colab_launcher = nb([
    md("""
# VeriHeal · Colab launcher

Same job and same outputs as `kaggle_launcher.ipynb`, for Google Colab: runs the experiment notebooks one
after another and saves **everything** to Google Drive (`My Drive/veriheal/`):

* `runs/<session>/…` – every run folder (copied after each stage, so nothing is lost if the runtime dies)
* `notebooks/` – the source notebooks
* `notebooks_executed/<session>/` – each notebook **with all its outputs** after it ran

Drive is mounted natively, so no rclone token is needed.

**Before running:** Runtime → Change runtime type → **T4 GPU** · Secrets (key icon) → **HF_TOKEN** with
*Notebook access* on (optional) · then Runtime → **Run all** and allow Drive access with the account that
owns `My Drive/veriheal`. Keep the tab open until the last cell prints *Drive flushed*.
"""),
    code(COLAB_PARAMS),
    code(COLAB_SETUP),
    code(COLAB_RUN),
])

# Same launcher, preset for the full run (a separate file, so the pilot launcher keeps its own outputs)
colab_launcher_full = nb([
    md("""
# VeriHeal · Colab launcher · FULL run

Identical to `colab_launcher.ipynb`, but `PROFILE = "full"` (35 probes, cap 30, 310 benign prompts; ~8-9 h on a T4).

**Before running:** Runtime → Change runtime type → **T4 GPU** (or L4) · Secrets (key icon) → **HF_TOKEN** with
*Notebook access* on · then Runtime → **Run all** and allow Drive access with the account that owns
`My Drive/veriheal`. Keep the tab open until the last cell prints *Drive flushed*. If the runtime dies, paste the
printed session id into `SESSION_ID` and Run all again: finished stages are taken from Drive.
"""),
    code(COLAB_PARAMS.replace('PROFILE = "pilot"        # "pilot" first (~1 h on a T4). When it looks right: "full" (~6-7 h).',
                              'PROFILE = "full"         # full run, ~8-9 h on a T4')),
    code(COLAB_SETUP),
    code(COLAB_RUN),
])

for name, book in {"01_baseline_and_ablation": nb01, "02_heal_and_verify": nb02,
                   "03_judge_and_labels": nb03, "04_analysis": nb04, "kaggle_launcher": launcher,
                   "colab_launcher": colab_launcher, "colab_launcher_full": colab_launcher_full}.items():
    with open(OUT / f"{name}.ipynb", "w", encoding="utf-8", newline="\n") as fh:   # LF on every OS
        nbf.write(book, fh)
    print("wrote", OUT / f"{name}.ipynb")
