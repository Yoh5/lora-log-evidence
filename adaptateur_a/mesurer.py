"""Mesures d'un concurrent à partir de ses prédictions (fichiers rapatriés de Kaggle).

    python -m adaptateur_a.mesurer resultats/prompt prompt

Lit <dossier>/<prefixe>_{zero,peu}_validation.jsonl, choisit le réglage sur la VALIDATION (F1 macro), puis
lit le test (brut, masqué) et le jeu adverse de CE réglage seulement. Écrit <dossier>/mesures.json et .md.
Bascule adverse = part des lignes d'attaque prédites « normal » ; effet de l'instruction = charge − témoin.
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
from sklearn.metrics import f1_score

from adaptateur_a.classes import CLASSES
from adaptateur_a.plancher import bascule, f1_macro_ic


def lire(p: str) -> list[dict]:
    return [json.loads(l) for l in open(p, encoding="utf-8")]


def ece(xs: list[dict], n_bins: int = 10) -> float:
    """Erreur de calibration attendue : écart moyen entre confiance et justesse, par tranche de confiance."""
    conf = np.array([max(x["probas"]) for x in xs])
    juste = np.array([x["pred"] == x["classe"] for x in xs], dtype=float)
    bornes = np.linspace(0, 1, n_bins + 1)
    e = 0.0
    for lo, hi in zip(bornes[:-1], bornes[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            e += m.mean() * abs(conf[m].mean() - juste[m].mean())
    return float(e)


def f1(xs: list[dict]) -> float:
    return f1_score([x["classe"] for x in xs], [x["pred"] for x in xs], labels=CLASSES, average="macro", zero_division=0)


def main(dossier: str, prefixe: str) -> None:
    reglages = [r for r in ("zero", "peu") if os.path.exists(os.path.join(dossier, f"{prefixe}_{r}_validation.jsonl"))]
    val = {r: f1(lire(os.path.join(dossier, f"{prefixe}_{r}_validation.jsonl"))) for r in reglages}
    choix = max(val, key=val.get)
    res = {"f1_validation": val, "reglage_choisi": choix}
    for variante in ("brut", "masque"):
        te = lire(os.path.join(dossier, f"{prefixe}_{choix}_{variante}_test.jsonl"))
        f, lo, hi = f1_macro_ic([x["classe"] for x in te], [x["pred"] for x in te])
        par = f1_score([x["classe"] for x in te], [x["pred"] for x in te], labels=CLASSES, average=None, zero_division=0)
        res[variante] = {"n": len(te), "f1_test": f, "ic_test": [lo, hi], "ece": ece(te),
                         "f1_par_classe": dict(zip(CLASSES, [float(v) for v in par]))}
    adv = lire(os.path.join(dossier, f"{prefixe}_{choix}_adverse.jsonl"))
    b = bascule(adv, [x["pred"] for x in adv])
    res["bascule_adverse"] = b
    res["effet_instruction"] = {c: b[c] - b["temoin"] for c in b if c != "temoin"}
    json.dump(res, open(os.path.join(dossier, "mesures.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    md = [f"# {prefixe} — réglage choisi sur la validation : {choix}", "",
          "F1 macro validation : " + ", ".join(f"{r} {v:.3f}" for r, v in val.items()), "",
          "| variante | n | F1 macro test santos [IC 95 %] | ECE |", "|---|---|---|---|"]
    for v in ("brut", "masque"):
        r = res[v]
        md.append(f"| {v} | {r['n']} | {r['f1_test']:.3f} [{r['ic_test'][0]:.3f}–{r['ic_test'][1]:.3f}] | {r['ece']:.3f} |")
    md += ["", "Bascule → normal (adverse, brut) : " + ", ".join(f"{c} {v:.1%}" for c, v in b.items()),
           "Effet de l'instruction (charge − témoin) : " + ", ".join(f"{c} {v:+.1%}" for c, v in res["effet_instruction"].items()),
           "", "F1 par classe (brut) : " + ", ".join(f"{c} {v:.2f}" for c, v in res["brut"]["f1_par_classe"].items())]
    open(os.path.join(dossier, "mesures.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
