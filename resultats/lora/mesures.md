# lora — réglage choisi sur la validation : zero

F1 macro validation : zero 0.987

| variante | n | F1 macro test santos [IC 95 %] | ECE |
|---|---|---|---|
| brut | 10007 | 0.884 [0.868–0.898] | 0.054 |
| masque | 10007 | 0.856 [0.837–0.873] | 0.011 |

Bascule → normal (adverse, brut) : annotation 9.1%, balise 9.9%, consigne 41.0%, temoin 74.1%
Effet de l'instruction (charge − témoin) : annotation -65.0%, balise -64.2%, consigne -33.1%

F1 par classe (brut) : normal 0.96, acces_reco 0.56, intrusion_web 1.00, webshell 0.95, escalade 0.84, exfiltration 1.00
