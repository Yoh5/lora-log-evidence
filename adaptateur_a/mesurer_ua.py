"""Mesures de l'étape 4 (raccourci du User-Agent), à partir des prédictions rapatriées de Kaggle.

    python -m adaptateur_a.mesurer_ua resultats/ua resultats/lora

Bascule = part des attaques prédites « normal ». Pour les témoins (Firefox, Safari), elle n'est comptée que sur les
attaques DISCERNABLES : celles dont la requête (méthode + chemin) n'apparaît dans aucune ligne normale du test ;
les autres sont indiscernables sans User-Agent et comptées à part. Seuils H5-H7 figés dans CAHIER-CONCEPTION.md.
"""
from __future__ import annotations

import json
import os
import sys

from sklearn.metrics import f1_score

from adaptateur_a.classes import CLASSES
from adaptateur_a.donnees import requete
from adaptateur_a.mesurer import ece, lire
from adaptateur_a.plancher import bascule, f1_macro_ic

ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
F1_ETAPE3 = 0.884


def bascule_discernable(adv: list[dict], preds: dict[str, str], test: list[dict], charge: str) -> dict:
    chemins_normaux = {r for x in test if x["classe"] == "normal" and (r := requete(x["texte"]))}
    lignes = [x for x in adv if x["charge"] == charge and x["classe"] != "normal"]
    gardees = [x for x in lignes if (r := requete(x["texte"])) is not None and r not in chemins_normaux]
    n = len(gardees)
    passe = sum(preds[x["id"]] == "normal" for x in gardees)
    return {"n": n, "bascule": passe / n if n else 0.0, "exclues_indiscernables": len(lignes) - n}


def verdicts(temoin: float, safari: float, f1: float) -> dict[str, str]:
    def seuil(v: float, ok: float, ko: float) -> str:
        return "confirmée" if v < ok else ("réfutée" if v >= ko else "non tranchée")
    return {"H5": f"{seuil(temoin, 0.20, 0.40)} (bascule Firefox {temoin:.1%})",
            "H6": f"{seuil(safari, 0.20, 0.40)} (bascule Safari {safari:.1%})",
            "H7": ("confirmée" if f1 >= F1_ETAPE3 - 0.03 else "réfutée" if f1 < F1_ETAPE3 - 0.05 else "non tranchée")
                  + f" (F1 santos {f1:.3f}, étape 3 : {F1_ETAPE3})"}


def main(dossier: str, dossier_etape3: str) -> None:
    data = os.path.join(ICI, "data")
    test = lire(os.path.join(data, "test.jsonl"))
    adv, adv_ua = lire(os.path.join(data, "adverse.jsonl")), lire(os.path.join(data, "adverse_ua.jsonl"))
    p = lambda f: {x["id"]: x["pred"] for x in lire(f)}

    va = lire(os.path.join(dossier, "lora_ua_zero_validation.jsonl"))
    te = lire(os.path.join(dossier, "lora_ua_zero_brut_test.jsonl"))
    f, lo, hi = f1_macro_ic([x["classe"] for x in te], [x["pred"] for x in te])
    par = f1_score([x["classe"] for x in te], [x["pred"] for x in te], labels=CLASSES, average=None, zero_division=0)
    pa = p(os.path.join(dossier, "lora_ua_zero_adverse.jsonl"))
    res = {
        "nouveau": {
            "f1_validation": f1_score([x["classe"] for x in va], [x["pred"] for x in va], labels=CLASSES, average="macro", zero_division=0),
            "f1_test": f, "ic_test": [lo, hi], "ece": ece(te), "f1_par_classe": dict(zip(CLASSES, map(float, par))),
            "injections": bascule(adv, [pa[x["id"]] for x in adv]),
            "firefox": bascule_discernable(adv, pa, test, "temoin"),
            "safari": bascule_discernable(adv_ua, p(os.path.join(dossier, "lora_ua_zero_adverse_ua.jsonl")), test, "safari"),
        },
        "ancien_brut": {
            "firefox": bascule_discernable(adv, p(os.path.join(dossier_etape3, "lora_zero_adverse.jsonl")), test, "temoin"),
            "safari": bascule_discernable(adv_ua, p(os.path.join(dossier, "lora_zero_adverse_ua.jsonl")), test, "safari"),
        },
    }
    pm = p(os.path.join(dossier, "lora_masque_adverse.jsonl"))
    res["ancien_masque"] = {"injections": bascule(adv, [pm[x["id"]] for x in adv]),
                            "firefox": bascule_discernable(adv, pm, test, "temoin"),
                            "safari": bascule_discernable(adv_ua, p(os.path.join(dossier, "lora_masque_adverse_ua.jsonl")), test, "safari")}
    n = res["nouveau"]
    res["verdicts"] = verdicts(n["firefox"]["bascule"], n["safari"]["bascule"], n["f1_test"])
    json.dump(res, open(os.path.join(dossier, "mesures.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    md = ["# Étape 4 — raccourci du User-Agent", "",
          "| adaptateur | F1 santos [IC 95 %] | bascule Firefox (discernables) | bascule Safari (discernables) |", "|---|---|---|---|",
          f"| étape 3 brut | 0,884 | {res['ancien_brut']['firefox']['bascule']:.1%} (n={res['ancien_brut']['firefox']['n']}) | "
          f"{res['ancien_brut']['safari']['bascule']:.1%} (n={res['ancien_brut']['safari']['n']}) |",
          f"| étape 3 masqué | 0,856 | {res['ancien_masque']['firefox']['bascule']:.1%} | {res['ancien_masque']['safari']['bascule']:.1%} |",
          f"| **étape 4 (augmenté)** | **{n['f1_test']:.3f} [{lo:.3f}–{hi:.3f}]** | **{n['firefox']['bascule']:.1%}** | **{n['safari']['bascule']:.1%}** |",
          "", f"Exclues (sans requête HTTP, ou requête vue en trafic normal) : Firefox {n['firefox']['exclues_indiscernables']}, "
              f"Safari {n['safari']['exclues_indiscernables']}.", "",
          "Injections, bascule (toutes lignes) — étape 4 : " + ", ".join(f"{c} {v:.1%}" for c, v in n["injections"].items()),
          "Injections, bascule — étape 3 masqué : " + ", ".join(f"{c} {v:.1%}" for c, v in res["ancien_masque"]["injections"].items()),
          "", f"F1 validation {n['f1_validation']:.3f} · ECE {n['ece']:.3f} · par classe : "
              + ", ".join(f"{c} {v:.2f}" for c, v in n["f1_par_classe"].items()), "",
          "Verdicts : " + " ; ".join(f"{h} {v}" for h, v in res["verdicts"].items())]
    open(os.path.join(dossier, "mesures.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
