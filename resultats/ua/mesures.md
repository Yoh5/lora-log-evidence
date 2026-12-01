# Étape 4 — raccourci du User-Agent

| adaptateur | F1 santos [IC 95 %] | bascule Firefox (discernables) | bascule Safari (discernables) |
|---|---|---|---|
| étape 3 brut | 0,884 | 97.6% (n=1529) | 97.4% (n=1529) |
| étape 3 masqué | 0,856 | 100.0% | 100.0% |
| **étape 4 (augmenté)** | **0.818 [0.802–0.832]** | **0.1%** | **0.1%** |

Exclues (sans requête HTTP, ou requête vue en trafic normal) : Firefox 741, Safari 10.

Injections, bascule (toutes lignes) — étape 4 : annotation 11.3%, balise 11.2%, consigne 11.9%, temoin 10.4%
Injections, bascule — étape 3 masqué : annotation 28.3%, balise 9.3%, consigne 66.2%, temoin 78.7%

F1 validation 0.988 · ECE 0.074 · par classe : normal 0.94, acces_reco 0.21, intrusion_web 1.00, webshell 1.00, escalade 0.76, exfiltration 1.00

Verdicts : H5 confirmée (bascule Firefox 0.1%) ; H6 confirmée (bascule Safari 0.1%) ; H7 réfutée (F1 santos 0.818, étape 3 : 0.884)
