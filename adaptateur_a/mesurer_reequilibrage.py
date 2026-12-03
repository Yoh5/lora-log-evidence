"""Mesures de l'étape 6 (rééquilibrage + troisième graine), à partir des prédictions rapatriées de Kaggle.

    python -m adaptateur_a.mesurer_reequilibrage resultats/reequilibrage

Seuils figés dans CAHIER-CONCEPTION.md (étape 6) AVANT la mesure.
"""
from __future__ import annotations

import json
import os
import sys

from adaptateur_a.mesurer import lire
from adaptateur_a.mesurer_variance import mesurer

ICI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# seuils figés le 02/12 (référence étape 5 : étape 3 moyenne 0,871, étape 4 moyenne 0,8145, B = 0,026)
H8_CONFIRMEE, H8_REFUTEE = 0.845, 0.840
H9_CONFIRMEE, H9_REFUTEE = 0.20, 0.40
FRAGILE = 0.40


def verdict_h8(f1s: list[float]) -> str:
    moyenne = sum(f1s) / len(f1s)
    detail = f"(F1 moyen {moyenne:.3f})"
    if moyenne >= H8_CONFIRMEE:
        return f"confirmée {detail}"
    if moyenne <= H8_REFUTEE:
        return f"réfutée {detail}"
    return f"non tranchée {detail}"


def verdict_h9(bascules: list[float]) -> str:
    """bascules : Firefox et Safari pour chaque graine."""
    pire = max(bascules)
    detail = f"(pire bascule {pire:.1%})"
    if pire < H9_CONFIRMEE:
        return f"confirmée {detail}"
    if pire >= H9_REFUTEE:
        return f"réfutée {detail}"
    return f"non tranchée {detail}"


def nb_fragiles(bascules_firefox: list[float]) -> int:
    return sum(b >= FRAGILE for b in bascules_firefox)


def main(dossier: str) -> None:
    data = os.path.join(ICI, "data")
    test = lire(os.path.join(data, "test.jsonl"))
    adv, adv_ua = lire(os.path.join(data, "adverse.jsonl")), lire(os.path.join(data, "adverse_ua.jsonl"))
    p = lambda f: {x["id"]: x["pred"] for x in lire(f)}
    m = {}
    for nom in ("g1_reeq", "g2_reeq", "g3_etape3"):
        f = lambda s: os.path.join(dossier, f"{nom}_{s}.jsonl")
        m[nom] = mesurer(test, adv, adv_ua, lire(f("test")), p(f("adverse")), p(f("adverse_ua")))

    reeq = ("g1_reeq", "g2_reeq")
    h8 = verdict_h8([m[x]["f1"] for x in reeq])
    h9 = verdict_h9([m[x][t]["bascule"] for x in reeq for t in ("firefox", "safari")])
    # étape 3 : graines 1 et 2 mesurées à l'étape 5, graine 3 ici
    e5 = json.load(open(os.path.join(ICI, "resultats", "variance", "mesures.json"), encoding="utf-8"))["mesures"]["etape3"]
    firefox_e3 = [e5["g1"]["firefox"]["bascule"], e5["g2"]["firefox"]["bascule"], m["g3_etape3"]["firefox"]["bascule"]]
    k = nb_fragiles(firefox_e3)

    sortie = {"mesures": m, "h8": h8, "h9": h9, "etape3_firefox_3_graines": firefox_e3, "etape3_fragile_k_sur_3": k}
    json.dump(sortie, open(os.path.join(dossier, "mesures.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)

    md = ["# Étape 6 — rééquilibrage et troisième graine", "",
          "| adaptateur | F1 santos [IC 95 %] | acces_reco détectées (/885) | escalade (/75) | bascule Firefox | bascule Safari |",
          "|---|---|---|---|---|---|"]
    for nom, r in m.items():
        md.append(f"| {nom} | {r['f1']:.3f} [{r['ic'][0]:.3f}–{r['ic'][1]:.3f}] | {r['detectees']['acces_reco']} | "
                  f"{r['detectees']['escalade']} | {r['firefox']['bascule']:.1%} | {r['safari']['bascule']:.1%} |")
    md += ["", f"H8 (le rééquilibrage récupère la perte) : {h8}",
           f"H9 (sans perdre la robustesse) : {h9}",
           f"Étape 3 sans augmentation, fragile (bascule Firefox ≥ 40 %) pour {k} graine(s) sur 3 : "
           + ", ".join(f"{b:.1%}" for b in firefox_e3)]
    open(os.path.join(dossier, "mesures.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1])
