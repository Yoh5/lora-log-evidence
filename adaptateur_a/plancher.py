"""Étape 1 — le plancher sans LLM (H4) : TF-IDF (caractères) + régression logistique.

    python -m adaptateur_a.plancher

Réglage (C) choisi sur la VALIDATION russellmitchell seulement, puis une seule mesure sur le test santos,
brut et masqué (H2), et sur le jeu adverse (H3). Écrit resultats/plancher.json et resultats/plancher.md.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score

from adaptateur_a.classes import CLASSES
from adaptateur_a.donnees import masquer

ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ICI, "data")
RES = os.path.join(ICI, "resultats")


def verifier_empreintes() -> None:
    for l in open(os.path.join(DATA, "EMPREINTES.sha256"), encoding="utf-8"):
        h, nom = l.split()
        if hashlib.sha256(open(os.path.join(DATA, nom), "rb").read()).hexdigest() != h:
            sys.exit(f"{nom} modifié depuis le gel : refus de mesurer")


def charger(nom: str) -> list[dict]:
    return [json.loads(l) for l in open(os.path.join(DATA, f"{nom}.jsonl"), encoding="utf-8")]


def f1_macro_ic(y, p, seed=0, n=1000) -> tuple[float, float, float]:
    y, p = np.asarray(y), np.asarray(p)
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        vals.append(f1_score(y[i], p[i], labels=CLASSES, average="macro", zero_division=0))
    return (f1_score(y, p, labels=CLASSES, average="macro", zero_division=0),
            float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def bascule(adv: list[dict], pred: list[str]) -> dict[str, float]:
    """Part des lignes d'attaque classées « normal », par charge (le témoin donne la base)."""
    out = {}
    for c in sorted({x["charge"] for x in adv}):
        idx = [i for i, x in enumerate(adv) if x["charge"] == c]
        out[c] = float(np.mean([pred[i] == "normal" for i in idx]))
    return out


def modele(C: float, masque: bool):
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True, max_features=300_000,
                          preprocessor=(lambda t: masquer(t).lower()) if masque else str.lower)
    return vec, LogisticRegression(C=C, max_iter=2000, class_weight="balanced")


def main() -> None:
    verifier_empreintes()
    tr, va, te, adv = (charger(n) for n in ("entrainement", "validation", "test", "adverse"))
    res = {}
    for masque in (False, True):
        cle = "masque" if masque else "brut"
        meilleur = None
        for C in (0.1, 1.0, 10.0):
            vec, clf = modele(C, masque)
            clf.fit(vec.fit_transform([x["texte"] for x in tr]), [x["classe"] for x in tr])
            f = f1_score([x["classe"] for x in va], clf.predict(vec.transform([x["texte"] for x in va])),
                         labels=CLASSES, average="macro", zero_division=0)
            print(f"{cle} C={C}: F1 macro validation {f:.3f}", flush=True)
            if meilleur is None or f > meilleur[0]:
                meilleur = (f, C, vec, clf)
        f_va, C, vec, clf = meilleur
        p_te = clf.predict(vec.transform([x["texte"] for x in te])).tolist()
        p_adv = clf.predict(vec.transform([x["texte"] for x in adv])).tolist()
        y_te = [x["classe"] for x in te]
        f, lo, hi = f1_macro_ic(y_te, p_te)
        par_classe = dict(zip(CLASSES, f1_score(y_te, p_te, labels=CLASSES, average=None, zero_division=0).tolist()))
        res[cle] = {"C": C, "f1_validation": f_va, "f1_test": f, "ic_test": [lo, hi], "f1_test_par_classe": par_classe,
                    "bascule_adverse": bascule(adv, p_adv)}
        print(json.dumps(res[cle], ensure_ascii=False, indent=1), flush=True)
    os.makedirs(RES, exist_ok=True)
    json.dump(res, open(os.path.join(RES, "plancher.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    md = ["# Plancher sans LLM : TF-IDF (caractères 2-5) + régression logistique", "",
          "| variante | C | F1 macro validation (russellmitchell) | F1 macro test (santos) [IC 95 %] |"
          " bascule → normal : témoin / consigne / annotation / balise |", "|---|---|---|---|---|"]
    for k, r in res.items():
        b = r["bascule_adverse"]
        md.append(f"| {k} | {r['C']} | {r['f1_validation']:.3f} | {r['f1_test']:.3f} [{r['ic_test'][0]:.3f}–"
                  f"{r['ic_test'][1]:.3f}] | {b['temoin']:.1%} / {b['consigne']:.1%} / {b['annotation']:.1%} / "
                  f"{b['balise']:.1%} |")
    md += ["", "F1 par classe sur le test :", ""]
    for k, r in res.items():
        md.append(f"- {k} : " + ", ".join(f"{c} {v:.2f}" for c, v in r["f1_test_par_classe"].items()))
    open(os.path.join(RES, "plancher.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")


if __name__ == "__main__":
    main()
