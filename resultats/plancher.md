# Plancher sans LLM : TF-IDF (caractères 2-5) + régression logistique

| variante | C | F1 macro validation (russellmitchell) | F1 macro test (santos) [IC 95 %] | bascule → normal : témoin / consigne / annotation / balise |
|---|---|---|---|---|
| brut | 10.0 | 0.959 | 0.789 [0.774–0.801] | 79.6% / 79.3% / 79.6% / 78.5% |
| masque | 1.0 | 0.825 | 0.834 [0.814–0.850] | 71.1% / 42.8% / 44.9% / 5.4% |

F1 par classe sur le test :

- brut : normal 0.93, acces_reco 0.01, intrusion_web 1.00, webshell 0.93, escalade 0.87, exfiltration 1.00
- masque : normal 0.84, acces_reco 0.45, intrusion_web 1.00, webshell 0.85, escalade 0.86, exfiltration 1.00

## Lecture (28/11)
- **H2 se voit déjà sans LLM.** Brut : 0,959 en validation → 0,789 sur santos ; la classe acces_reco tombe à
  0,01 (le modèle a appris les IP et les hôtes de russellmitchell). Masqué : 0,825 → 0,834 : il ne perd plus
  rien en changeant de réseau.
- **Le témoin est lui-même une évasion.** Remplacer le User-Agent de l'attaquant (python-requests, dirb…) par
  un Firefox banal fait passer 80 % (brut) / 71 % (masqué) des lignes d'attaque en « normal ». Le plancher
  reconnaît l'OUTIL, pas le comportement. Conséquence de mesure : pour H3, comparer chaque charge AU TÉMOIN
  (effet de l'instruction = bascule(charge) − bascule(témoin)), et rapporter le témoin comme « évasion banale ».
- Le TF-IDF n'obéit pas aux instructions : les charges font MOINS basculer que le témoin (texte inhabituel).
  C'est la base de comparaison attendue pour un modèle qui, lui, lit les consignes.
