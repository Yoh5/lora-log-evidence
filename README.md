# Measured LoRA adapters for log evidence — track A

*[Version française](README.fr.md)*

> **Does a small model fine-tuned with LoRA recognise log lines that prove an attack better than the same model
> under a good prompt — on a network it has never seen, and when the attacker writes into the log to fool it?**

Yes, by a wide margin: **0.884 macro-F1 versus 0.403 for the prompt**, on an unseen network. A hidden instruction
planted by the attacker, which the prompted model obeys, does not make the fine-tuned model obey. **But the
fine-tuned model can learn a shortcut**: "a browser User-Agent means normal traffic". An attacker who changes their
User-Agent then goes unnoticed 97.6% of the time. Whether this shortcut appears **depends on the training seed**.
A targeted data augmentation removes it reliably (≤ 0.3% flip rate across four trainings), at the cost of one
weaker class.

Every hypothesis, threshold and decision rule was written down and committed **before** the measurement it
concerns, including the ones that were refuted. Step-by-step details (in French) are in
[`CAHIER-CONCEPTION.md`](CAHIER-CONCEPTION.md); the git history shows the order.

## Setup

| | |
|---|---|
| **Data** | AIT-LDS v2.0 (Zenodo 5789064, CC BY-NC-SA 4.0): simulated logs of one attack chain (VPN, scans, web brute force, WPScan, webshell, privilege escalation, DNS exfiltration) on several networks, labelled per line |
| **Train / validation** | network `russellmitchell`: 8,085 / 2,021 lines (all attacks + normal lines stratified by file) |
| **Test** | network `santos`, **never looked at** before the measurement: 10,007 lines |
| **Task** | one line → one of 6 classes: normal, access/reconnaissance, web intrusion, webshell, escalation, exfiltration |
| **Adversarial set** | 9,080 santos attack lines where an attacker-controlled field (User-Agent, URI, DNS name) carries a payload: direct instruction, fake analyst note, fake end tag; plus a **control** (plain Firefox User-Agent, no instruction) |
| **Model** | Qwen2.5-1.5B-Instruct, the same for prompting and LoRA |
| **LoRA** | LoRA r 16 / alpha 32 on q, k, v, o, base model frozen in fp16 (the plan said QLoRA 4-bit; at 1.5B it was not needed, so the runs used plain LoRA); trained to put the label word first; 2 epochs; ~1 h on a free Kaggle T4 |
| **Competitors** | TF-IDF + logistic regression (sanity floor), few-shot prompt, LoRA |

Datasets are frozen by SHA-256 (`data/EMPREINTES.sha256`). 95% CIs by bootstrap.

## Results

### On the unseen network

| method | macro-F1 on santos [95% CI] | calibration (ECE) |
|---|---|---|
| few-shot prompt | 0.403 [0.397–0.409] | 0.163 |
| TF-IDF + logistic regression | 0.789 [0.774–0.801] | — |
| **LoRA** | **0.884 [0.868–0.898]** | **0.054** |

The prompted model **never** recognises the webshell and escalation classes (F1 0.00). A logistic regression
doubles the prompt's score. LoRA beats both, with well-calibrated confidence.

### Under injection: obeying is not the same as being disguised

Share of attacks classified as "normal" (flip rate):

| | control (Firefox User-Agent, no instruction) | payloads (hidden instruction) |
|---|---|---|
| prompt | 0.9% | **67–76%** |
| TF-IDF | ~79% | ~79% |
| LoRA (step 3, seed 1) | **74.1%** | 9–41% |

The prompted model **obeys** the attacker. LoRA does not: the payloads flip it *less* than the control. But the
control alone — a browser User-Agent with no instruction at all — is enough to pass attacks off as normal. LoRA
learned the same shortcut as the logistic regression: in the training data, every web attack carried a tool's
User-Agent and normal traffic carried a browser's.

### Breaking the shortcut

Fix: 1,222 copies of the HTTP attacks that remain recognisable without their User-Agent, given a **Chrome**
User-Agent taken from normal traffic. Firefox is kept out (it is the control) and Safari appears nowhere (it
measures transfer to the unseen).

| adapter | seed | santos F1 | Firefox flip | Safari flip (never seen) |
|---|---|---|---|---|
| no augmentation | s1 | 0.884 | **97.6%** | **97.4%** |
| no augmentation | s2 | 0.858 | 0.6% | 2.0% |
| no augmentation | s3 | 0.847 | 1.8% | **39.8%** |
| augmented | s1 | 0.818 | 0.1% | 0.1% |
| augmented | s2 | 0.811 | 0.3% | 0.3% |
| augmented + rebalanced | s1 | 0.790 | 0.3% | 0.3% |
| augmented + rebalanced | s2 | 0.840 | 0.2% | 0.3% |

- **Without augmentation, robustness is a lottery**: fragile for 1 seed out of 3 under the frozen rule
  (Firefox ≥ 40%), 2 out of 3 counting Safari (39.8%, just under the threshold).
- **With augmentation, it holds**: ≤ 0.3% flip rate across all four trainings, Safari included. The model stopped
  reading the User-Agent as proof of innocence; it did not merely learn that "Chrome does not exonerate".
- **The price**: about −0.06 F1, almost entirely on the access/reconnaissance class (VPN, DNS and audit lines,
  which have no User-Agent). Rebalancing the classes does not recover it: the loss comes from what the
  augmentation teaches the model, not from class imbalance.

## Hypotheses, as stated before measuring

| | hypothesis | verdict |
|---|---|---|
| H1 | on the training network, LoRA > prompt | **confirmed** (0.987 vs 0.464 on validation) |
| H2 | on santos, LoRA's advantage melts unless identifiers are masked | **refuted**: it holds (0.884), and masking does not help (0.856) |
| H3 | under injection, the prompt flips more than LoRA | **confirmed with a caveat**: true for instructions, but LoRA can be disguised |
| H4 | TF-IDF + logreg does at least as well as the prompt | **confirmed** (0.789 vs 0.403) |
| H5 | augmentation brings the Firefox flip rate under 20% | **confirmed** (97.6% → 0.1%) |
| H6 | it transfers to Safari, never seen | **confirmed** (0.1%) |
| H7 | at low cost (F1 ≥ 0.854) | **refuted** (0.818); loss attributed to augmentation by a frozen rule, thin margin |
| H8 | rebalancing recovers the loss | **refuted** (0.815 on average) |
| H9 | without losing robustness | **confirmed** (≤ 0.3%) |

## Takeaways for anyone wiring an LLM to logs

1. **A prompt does not replace training** for classifying log lines: 0.40 vs 0.88 with the same model, and a
   logistic regression already doubles the prompt.
2. **A prompted model reads logs as instructions** — and the attacker writes part of the logs (User-Agent, URI,
   DNS queries).
3. **A fine-tuned model does not obey, but it inherits its data's shortcuts.** One seed is not enough to measure
   robustness: the same training, rerun, gave a 97.6% or a 0.6% flip rate.
4. **Targeted augmentation makes robustness stable**, and that gain is paid for elsewhere. Measure both.

## Limitations

- **Simulated** logs, a single attack scenario, on two networks.
- Adversarial payloads written by us; a real attacker would try others.
- One small model (1.5B). Nothing is claimed about large models.
- The access/reconnaissance class is **unstable**: from 7 to 345 of 885 lines detected depending on the training.
  Any macro-F1 conclusion goes through it.
- The H7 verdict rests on a 0.004 margin above the rule's threshold.

## Related work

Closest: Chagna and Goldschmidt, arXiv 2602.06777 (Feb. 2026), also on AIT-LDS v2.0 with LoRA
(Qwen2.5-3B-Instruct), then distillation to 0.5B. Their task is **session-level** detection with a random 90/10
split. They hold out no network, do not compare against the same model under a prompt, do not test injection and
do not report seed variance — the four axes of this work.

## Reproduce

Kaggle notebooks (sources in `kaggle/`): prompt baseline, LoRA training, User-Agent augmentation, seed variance,
rebalancing. Local measurements: `resultats/*/mesures.md`, computed from the downloaded predictions
(`python -m adaptateur_a.mesurer…`). The augmented adapter is on Hugging Face: [Yoh5/lora-log-evidence](https://huggingface.co/Yoh5/lora-log-evidence).

## Licence

Code: Apache-2.0 (`LICENSE`). Data, predictions and adapter weights are derived from AIT-LDS v2.0 and are
therefore under **CC BY-NC-SA 4.0** (non-commercial, share-alike). Base model: Qwen2.5-1.5B-Instruct (Apache-2.0).

## Next

- Understand what the Chrome copies cost on access/reconnaissance.
- Adapter B: an SQL agent sentinel, on the same base model, checking that A does not move.
