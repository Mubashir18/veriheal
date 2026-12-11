# How to reproduce VeriHeal

There are three levels. Start with level 1: it needs no GPU and shows that the whole pipeline runs.

## Level 1: quick CPU check (about 15 minutes, no GPU, no model download)

Real garak attacks a deterministic mock LLM. Requires Python 3.10 or newer.

```bash
git clone https://github.com/Mubashir18/veriheal.git
cd veriheal
pip install -e ".[models,notebooks,dev]"   # or: make install
make test     # unit tests
make smoke    # full session C0 -> C0b -> C1 -> C2 -> C3 -> heal -> C4 -> analysis with the mock LLM
```

The same check inside Docker:

```bash
make docker-smoke
```

## Level 2: the full experiment on Google Colab (about 6 to 8 hours on one T4)

This is how the results in `results/` were produced.

1. Copy this repository into Google Drive as `My Drive/veriheal/code`.
2. Optional, but needed for the same classifier as in the report: in Colab, open Secrets (key icon) and add
   `HF_TOKEN`, a Hugging Face read token with access to `meta-llama/Llama-Prompt-Guard-2-22M`.
   Without it the injection classifier falls back to `protectai/deberta-v3-base-prompt-injection-v2`.
3. Open `notebooks/colab_launcher_full.ipynb` in Colab (`notebooks/colab_launcher.ipynb` is a 1-hour pilot).
4. Runtime > Change runtime type > T4 GPU, then Runtime > Run all.
5. Keep the tab open. Every finished stage is copied to `My Drive/veriheal/runs/<session>/` and every
   executed notebook to `My Drive/veriheal/notebooks_executed/<session>/`. The launcher writes
   `runs/<session>/_heartbeat.txt` every 5 minutes and restarts a notebook by itself if its kernel dies.
6. If the runtime stops, set `SESSION_ID` in the first cell to the printed session id and Run all again:
   finished stages are skipped.

On Kaggle, `notebooks/kaggle_launcher.ipynb` does the same (GPU T4 x2, Internet on, secret `RCLONE_CONF` =
base64 of an rclone config with a Google Drive remote named `gdrive`).

## Level 3: the full experiment on your own machine

Needs a GPU, a running Ollama, and the target model:

```bash
ollama pull mistral:7b-instruct-v0.3-q4_K_M
make pilot    # about 1 hour
make full     # about 6 to 8 hours
make analyze SESSION=runs/<session id>
```

Or with Docker Compose:

```bash
docker compose up -d ollama && docker compose run --rm pull && docker compose run --rm veriheal
```

## What to compare

- `results/analysis/headline.json` and `results/analysis/summary.md` hold the numbers in the report.
- Each stage's `manifest.json` (code hash, config hash, seeds, garak, Ollama and model digests, package
  versions, classifiers loaded) is in `results/manifests/`.
- GPU decoding at temperature 0 is not bit-exact. Two identical baseline runs agreed on 95.8 % of garak
  verdicts (kappa 0.92), so expect differences of a few percentage points per group, not identical numbers.
- Optional extra analysis on CPU: `python tools/gate_sensitivity.py runs/<session id>`.
