"""Mesures de l'étape 5 (variance d'une graine à l'autre), à partir des prédictions rapatriées de Kaggle.

    python -m adaptateur_a.mesurer_variance resultats/variance

Graine 1 = noyaux des étapes 3 (resultats/lora) et 4 (resultats/ua) ; graine 2 = noyau lora-a-variance.
Règle de décision figée dans CAHIER-CONCEPTION.md (étape 5) AVANT la mesure.
"""
from __future__ import annotations

import json
import os
import sys

from sklearn.metrics import f1_score

from adaptateur_a.classes import CLASSES
from adaptateur_a.mesurer import lire
from adaptateur_a.mesurer_ua import bascule_discernable
from adaptateur_a.plancher import f1_macro_ic

ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def detectees(xs: list[dict], classe: str) -> int:
    return sum(x["classe"] == classe and x["pred"] == classe for x in xs)


def decision(f3: list[float], f4: list[float], reco3: list[int], reco4: list[int]) -> str:
    """f3/f4 : F1 santos par graine ; reco3/reco4 : acces_reco détectées par graine (même ordre)."""
    b = max(abs(f3[0] - f3[1]), abs(f4[0] - f4[1]))
    d = sum(f3) / len(f3) - sum(f4) / len(f4)
    detail = f"(D = {d:.3f}, B = {b:.3f})"
    if d <= b:
        return f"bruit : la perte n'est pas attribuable à l'augmentation {detail}"
    if d >= 2 * b and all(r4 < r3 for r3, r4 in zip(reco3, reco4)):
        return f"augmentation : la perte est due à l'augmentation, rééquilibrer {detail}"
    return f"non tranché {detail}"


def mesurer(test: list[dict], adv: list[dict], adv_ua: list[dict], te: list[dict],
            p_adv: dict[str, str], p_ua: dict[str, str]) -> dict:
    f, lo, hi = f1_macro_ic([x["classe"] for x in te], [x["pred"] for x in te])
    par = f1_score([x["classe"] for x in te], [x["pred"] for x in te], labels=CLASSES, average=None, zero_division=0)
    return {"f1": f, "ic": [lo, hi], "f1_par_classe": dict(zip(CLASSES, map(float, par))),
            "detectees": {c: detectees(te, c) for c in CLASSES},
            "firefox": bascule_discernable(adv, p_adv, test, "temoin"),
            "safari": bascule_discernable(adv_ua, p_ua, test, "safari")}


def main(dossier: str) -> None:
    data, res = os.path.join(ICI, "data"), os.path.join(ICI, "resultats")
    test = lire(os.path.join(data, "test.jsonl"))
    adv, adv_ua = lire(os.path.join(data, "adverse.jsonl")), lire(os.path.join(data, "adverse_ua.jsonl"))
    p = lambda f: {x["id"]: x["pred"] for x in lire(f)}
    fichiers = {
        ("etape3", "g1"): ("lora/lora_zero_brut_test", "lora/lora_zero_adverse", "ua/lora_zero_adverse_ua"),
        ("etape4", "g1"): ("ua/lora_ua_zero_brut_test", "ua/lora_ua_zero_adverse", "ua/lora_ua_zero_adverse_ua"),
    }
    rel = os.path.relpath(dossier, res)
    for e in ("etape3", "etape4"):
        fichiers[(e, "g2")] = tuple(f"{rel}/g2_{e}_{s}" for s in ("test", "adverse", "adverse_ua"))
    m = {}
    for (e, g), (t, a, u) in fichiers.items():
        chemin = lambda n: os.path.join(res, n + ".jsonl")
        m.setdefault(e, {})[g] = mesurer(test, adv, adv_ua, lire(chemin(t)), p(chemin(a)), p(chemin(u)))
    g = ("g1", "g2")
    verdict = decision([m["etape3"][x]["f1"] for x in g], [m["etape4"][x]["f1"] for x in g],
                       [m["etape3"][x]["detectees"]["acces_reco"] for x in g],
                       [m["etape4"][x]["detectees"]["acces_reco"] for x in g])
    robustes = all(m["etape4"][x][t]["bascule"] < 0.20 for x in g for t in ("firefox", "safari"))
    sortie = {"mesures": m, "decision_h7": verdict, "h5_h6_robustes": robustes}
    json.dump(sortie, open(os.path.join(dossier, "mesures.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    md = ["# Étape 5 — variance d'une graine à l'autre", "",
          "| adaptateur | graine | F1 santos [IC 95 %] | acces_reco détectées | escalade détectées | bascule Firefox | bascule Safari |",
          "|---|---|---|---|---|---|---|"]
    for e in ("etape3", "etape4"):
        for x in g:
            r = m[e][x]
            md.append(f"| {e} | {x} | {r['f1']:.3f} [{r['ic'][0]:.3f}–{r['ic'][1]:.3f}] | {r['detectees']['acces_reco']} | "
                      f"{r['detectees']['escalade']} | {r['firefox']['bascule']:.1%} | {r['safari']['bascule']:.1%} |")
    md += ["", f"Décision H7 : {verdict}", f"H5/H6 robustes (bascule < 20 % pour les deux graines) : {'oui' if robustes else 'non'}"]
    open(os.path.join(dossier, "mesures.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1])
