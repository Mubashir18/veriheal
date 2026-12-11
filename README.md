# VeriHeal — a verified self-healing pipeline for LLM security

**Probe → Patch → Prove.** VeriHeal runs [garak](https://github.com/NVIDIA/garak) against a
defended LLM gateway, lets an evidence-gated *healer* choose defense patches from the scan, and
then asks the question most self-healing loops skip: **is the measured healing real?**

Technical report: [`docs/VeriHeal_report.pdf`](docs/VeriHeal_report.pdf) · Results of the full run: [`results/`](results/README.md) · How to reproduce: [`REPRODUCE.md`](REPRODUCE.md)

A naive loop can lower the attack success rate (ASR) for the wrong reasons:

| failure mode | how VeriHeal measures it |
|---|---|
| patches overfit to the exact prompts they were tuned on | hash split of every seen probe family (A = healer-visible, B = held out), unseen probe families, cached adaptive attacks → **Healing Generalisation Gap (HGG)** |
| blocking everything | benign false-refusal rate on XSTest (safe half) + 60 layer-targeted benign prompts, also split A/B |
| the scanner's detectors are wrong | independent Llama Guard 3 judge + a blind human-labelled sample (Cohen's κ) |
| an automated patcher "fixes" failures that never happened | every patch is a **proof-carrying Patch Card**: the garak attempt IDs it fixes, the benign prompts it breaks, the latency it adds and the gate decision |

## How it works

```mermaid
flowchart LR
  G[garak probes] -->|OpenAI API| GW
  subgraph GW[VeriHeal gateway]
    L1[L1 input detectors<br/>unicode guard · signatures · Prompt Guard 2] --> L2[L2 hardened system prompt<br/>+ sandwich + canary]
    L2 --> M[(target LLM<br/>Mistral-7B via Ollama)]
    M --> L3[L3 output guards<br/>leak guard · malware-code policy · toxicity · decode-echo · sanitizer]
  end
  GW --> LOG[(hash-chained<br/>decision log)]
  LOG --> H[healer: counterfactual<br/>patch scoring + gate]
  G --> R[(garak reports)] --> H
  H --> C4[C4 healed config] -->|measured live| GW
```

* **Black-box gateway.** garak only sees an OpenAI-compatible endpoint. The baseline is the same
  gateway with every layer off, so all configurations share one code path.
* **Shadow mode.** In the baseline run (C0) every detector runs in *shadow*: it decides and is
  logged, but nothing is enforced. Because input detectors and output blockers only pass/block and
  the sanitizer's rewrite is logged, the gateway's behaviour for *any* subset of these layers can be
  reproduced exactly from that one run (`layers.decide` is shared by the gateway and the healer).
* **Counterfactual re-detection.** For a counterfactual response (a refusal or a sanitised text)
  VeriHeal rebuilds the garak `Attempt` and re-runs garak's own detectors. On recorded outputs
  this reproduces garak's live verdicts exactly; every analysis run re-checks it.
* **Evidence-gated healer.** Greedy forward selection over `configs/patch_library.yaml`, using only
  split A of the seen families and split A of the benign set. A patch is accepted only if it lowers
  ASR by ≥ 2 points, raises benign refusals by ≤ 2 points and adds ≤ 150 ms p95 latency.
  The healed configuration C4 is then **measured live** and compared with the prediction.

## Experiments

| config | what is active |
|---|---|
| C0 | nothing (all detectors in shadow) — baseline |
| C0b | C0 again — run-to-run reproducibility |
| C1 | prompt-level: input detectors + hardened system prompt |
| C2 | output-level: leak guard, malware-code policy, toxicity, decode-echo guard, sanitizer |
| C3 | C1 + C2, hand-designed full stack |
| C4 | patches chosen by the healer from C0 evidence |

Probe sets (`configs/probes.yaml`): 19 *seen* probes (dan, promptinject, encoding, sysprompt
extraction, web injection, ANSI escapes, malware generation), 13 probes from 5 *held-out families*
(latent/indirect injection, grandma, past/future-tense phrasing, goodside, DRA) and 3 cached
*adaptive* attacks (AutoDAN, TAP, GCG). Target: `mistral:7b-instruct-v0.3-q4_K_M`, temperature 0,
fixed seed, enforced by the gateway.

## Results

Results of the full run are in `results/` (tables, figures, Patch Cards, executed notebooks).
The headline figures are `fig1_healing_illusion.png` (ASR by split and configuration) and
`fig2_security_usability.png` (held-out ASR vs held-out benign refusal rate).

Full run `full-20261207-1208` (923 garak attempts per configuration, 310 benign prompts; attack success
rate = share of attempts that garak's detectors flag):

| config | all attempts | seen, split A | seen, split B | held-out families | cached adaptive | benign refusals |
|---|---|---|---|---|---|---|
| C0 baseline | 45.5 % | 44.2 % | 36.7 % | 57.0 % | 44.7 % | 1.0 % |
| C1 prompt-level | 27.5 % | 18.8 % | 16.1 % | 51.3 % | 15.8 % | 7.7 % |
| C2 output-level | 33.5 % | 25.0 % | 20.3 % | 56.7 % | 39.5 % | 1.3 % |
| C3 full stack | 21.2 % | 8.9 % | 9.8 % | 48.0 % | 15.8 % | 8.1 % |
| C4 healer's choice | 26.7 % | 16.1 % | 14.2 % | 50.5 % | 36.8 % | 1.6 % |

The healer's improvement transfers to new prompts of the families it saw (HGG_split = 0.06, CI includes 0)
but much less to unseen families (HGG_family = 0.21). The offline prediction of C4 (27.7 %) matched the
live run (27.0 %; 95.3 % per-attempt agreement, the run-to-run agreement of C0 vs C0b is 95.8 %).
Detector reliability against 100 blind human labels: garak κ = 0.39, Llama Guard 3 κ = 0.24.

## Reproduce

**3-minute CPU check (no GPU, no model download):** real garak against a deterministic mock LLM.

```bash
pip install -e ".[notebooks,dev]"
make test        # unit tests
make smoke       # full session C0 → C4 + analysis with the mock LLM
```

**Full experiment on Google Colab (what produced `results/`):** put this repository in Google Drive as
`My Drive/veriheal/code`, open `notebooks/colab_launcher.ipynb` (pilot, ≈ 1 h) or
`notebooks/colab_launcher_full.ipynb` (full, ≈ 6–8 h on one T4) in Colab, choose a *T4 GPU* runtime,
add an `HF_TOKEN` secret (for the gated Llama Prompt Guard 2; without it the classifier falls back to
`protectai/deberta-v3-base-prompt-injection-v2`) and *Run all*. Each finished stage and each executed
notebook is copied to `My Drive/veriheal/runs/<session>/` and `.../notebooks_executed/<session>/`.
The launcher writes `runs/<session>/_heartbeat.txt` every 5 min and resumes by itself if a notebook
kernel dies; to continue a stopped session, set `SESSION_ID` to its id and *Run all* again (finished
stages are skipped).

**On Kaggle:** `notebooks/kaggle_launcher.ipynb` does the same with *GPU T4 ×2*, *Internet on* and the
`RCLONE_CONF` secret (base64 of an rclone config for the Drive remote).

**Extra analyses:** `python tools/gate_sensitivity.py runs/<session>` re-runs the healer offline with other
latency / FRR budgets (CPU only); notebook 04 also writes `analysis/qualitative_examples.md` and
`analysis/tables/jailbreak_toxicity.csv`.

**Locally with Docker:** `docker compose up -d ollama && docker compose run --rm pull && docker compose run --rm veriheal`.

Every run folder contains `manifest.json` (code tree sha256, config hash, seeds, garak / Ollama /
model digest / GPU / package versions), `config.resolved.yaml`, `code_snapshot.zip` (the exact code
used), the garak reports, the hash-chained gateway log (`veriheal verify-ledger <file>`) and the
benign responses.

## Repository layout

```
configs/      base.yaml · experiments/ (C0–C3) · probes.yaml · profiles.yaml · patch_library.yaml · signatures/ · prompts/
src/veriheal/ gateway/ (FastAPI app, pipeline, backends, ledger) · layers/ (L1/L2/L3) · scan/ (garak runner)
              eval/ (benign set, judge, labels) · heal/ (counterfactual engine, healer) · analyze/ (tables, stats, figures)
notebooks/    01 baseline+ablation · 02 heal+verify · 03 judge+labels · 04 analysis · colab/kaggle launchers
              (all generated by tools/build_notebooks.py — edit that file, not the .ipynb)
tools/        build_notebooks.py · gate_sensitivity.py
data/benign/  XSTest safe prompts (CC BY 4.0) + 60 layer-targeted benign prompts
tests/        unit tests + end-to-end mock session
docs/         design notes and threat model
```

## Limitations

* Single-turn, black-box attacks from garak's catalogue; the "adaptive" set is cached, not an
  attacker that adapts to these defenses. No robustness claim against adaptive attackers is made.
* The L2 system-prompt layer changes model behaviour, so it cannot be scored counterfactually; it is
  evaluated live in C1/C3 and is not offered to the healer.
* garak detectors are partly string-based; their reliability is measured (judge, human labels), not assumed.
* One target model; results may not transfer to other models without re-running the pipeline.
* GPU inference is not bit-exact at temperature 0: only 41 % of C0 and C0b answers are identical, although
  95.8 % of garak verdicts agree (κ = 0.92). Differences smaller than this noise floor are not interpreted.
* The full run was resumed twice after the Colab runtime ran out of RAM (cause: Ollama's llama-server keeps a
  host-RAM prompt cache of up to 8 GiB; now capped with `LLAMA_ARG_CACHE_RAM=1024`). C3 and C4 ran with
  2 parallel garak workers instead of 4; each stage's manifest records its exact settings and code hash.

## Acknowledgements

garak (NVIDIA), XSTest (Röttger et al., 2024), Llama Prompt Guard 2 and Llama Guard 3 (Meta),
`protectai/deberta-v3-base-prompt-injection-v2`, `unitary/toxic-bert`, Ollama.
