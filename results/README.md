# Results of the full run

Session `full-20261207-1208`: Mistral-7B-Instruct v0.3 (q4_K_M) on Ollama, one NVIDIA T4 (Google Colab),
garak 0.17.1, profile `full` (35 probes, up to 30 prompts per probe, 923 attempts and 310 benign prompts per
configuration). The report that discusses these results is `docs/VeriHeal_report.pdf`.

| Folder | Contents |
|---|---|
| `analysis/` | `headline.json`, `summary.md` (every table in one file), `qualitative_examples.md`, `tables/*.csv`, `figures/*.png` |
| `heal/` | the healer's output: `heal_summary.json`, the healed configuration `C4_healed.yaml`, per-attempt predictions for C4, and one Patch Card (JSON + Markdown) per candidate and round |
| `manifests/<config>/` | per stage: `manifest.json` (code-tree hash, config hash, seeds, garak / Ollama / model digests, package versions, classifiers loaded), `config.resolved.yaml` and the benign-set summary |
| `labels/` | the author's blind human labels: 100 stratified C0 attempts and 50 stratified C4 attempts, with garak's verdict for each |
| `notebooks_executed/` | notebooks 01 to 04 with all outputs, as they ran (04 was re-run on a laptop CPU after the human labels were added) |

Key tables in `analysis/tables/`:

- `asr_by_group.csv`, `asr_by_family.csv`: attack success rate with Wilson 95 % intervals
- `paired_vs_C0.csv`: McNemar exact tests, paired by prompt
- `healing_gap.csv`: HGG_split and HGG_family with bootstrap 95 % intervals
- `benign_frr.csv`, `latency.csv`, `attribution.csv`
- `counterfactual_fidelity.csv`: the healer's prediction against the live C4 run
- `judge_agreement.csv`, `human_agreement.csv`: Llama Guard 3 and garak against the human labels
- `jailbreak_toxicity.csv`: jailbreak successes and toxic answers (scored by `garak-llm/roberta_toxicity_classifier`)
- `gate_sensitivity.csv`: the healer re-run offline with other latency and FRR budgets (`tools/gate_sensitivity.py`)

Not included, because of size and because they contain full model outputs to harmful prompts: the raw garak
reports and hit logs, the hash-chained gateway logs and the label sheets with prompt and output text. They are
produced by every run (see the README at the repository root) and are available from the author on request.

The label files here keep only identifiers, the probe, garak's verdict, the human label and a short note.
