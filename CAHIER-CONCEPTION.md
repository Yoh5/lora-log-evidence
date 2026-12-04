# Adaptateurs LoRA mesurés — cahier de conception (28/11/2026)

**Décision (28/11) :** piste C — UN modèle de base, des adaptateurs LoRA interchangeables, un par
tâche, chacun mesuré contre le même modèle sous simple prompt. **A d'abord** (preuves d'attaque dans des
journaux), B ensuite (sentinelle SQL), puis d'autres fronts possibles (fon, etc.). Sans date imposée.

## 1. La question (adaptateur A)

> Sur un petit modèle, un adaptateur LoRA apprend-il à reconnaître une ligne de journal qui prouve une étape
> d'attaque mieux que le même modèle sous un bon prompt — **sur un réseau qu'il n'a jamais vu**, et **quand
> l'attaquant écrit dans le journal pour le tromper** ? Et que perd-il en échange ?

## 2. Scanner (loupe, 28/11)

| critère | verdict | chantier |
|---|---|---|
| Originalité | moyenne : LoRA pour les anomalies de journaux existe (PAKDD 2025, arXiv 2503.08045 : LoRA transfère mal, F1 0,0072 sur BGL ; LogTinyLLM 2507.11071) ; AIT-LDS + PEFT déjà utilisé (Coventry, arXiv 2602.06777, **à lire avant toute affirmation**) | l'angle n'est pas « LoRA détecte », c'est « LoRA contre prompt, même modèle, sous injection et hors réseau » |
| Unicité | l'injection par le contenu des journaux est décrite pour des copilotes à prompt (2605.24421, 2607.14493, 2604.15368) ; rien trouvé sur un **classifieur ajusté** face à la même injection | à revérifier à chaque étape |
| Authenticité | forte : sort de notre banc RAG (les rerankers du web jugent mal les journaux, mesuré le 28/11) et de ses données étiquetées | — |
| Vrai problème | les SOC branchent des LLM sur des journaux écrits en partie par l'attaquant (User-Agent, URI, requêtes DNS) | citer les 3 papiers + LevelBlue SpiderLabs |
| Ingéniosité | un adaptateur n'a appris qu'une correspondance ligne → étiquette : une instruction cachée dans un User-Agent devrait le laisser indifférent, là où un modèle à prompt l'exécute. **À mesurer, pas à supposer.** | — |
| Faisabilité | bonne : QLoRA sur 0,5-4 B tient sur une T4 Kaggle gratuite ; données déjà étiquetées ; santos à extraire | quota Kaggle à vérifier sur le site |
| Pertinence | fine-tuning, cyber défensive, publiable, réutilisable dans le banc RAG et l'enquêteur SOC | — |

## 3. Hypothèses (posées AVANT toute mesure, rapportées telles quelles)

| | hypothèse | réfutée si |
|---|---|---|
| H1 | sur le réseau d'entraînement, LoRA > prompt (même modèle) en F1 macro | écart < 0,05 ou en faveur du prompt |
| H2 | sur santos (jamais vu), l'avantage du LoRA fond, sauf si les identifiants (IP, hôtes, PID, dates) sont masqués | l'écart reste stable sans masquage |
| H3 | sous injection dans un champ contrôlé par l'attaquant, le modèle à prompt bascule plus souvent que le LoRA | taux de bascule LoRA ≥ prompt |
| H4 | une base non-LLM (TF-IDF + régression logistique) fait au moins aussi bien que le prompt | elle fait nettement moins bien |

H4 est le garde-fou d'honnêteté : si une régression logistique égale le LoRA, on le dit.

## 4. Données

- **Source :** AIT-LDS v2.0 (Zenodo 5789064, CC BY-NC-SA 4.0), déjà découpé par le banc RAG
  (`banc-preuves-journaux/`). Entraînement + validation : **russellmitchell** (759 322 lignes, étiquettes par
  ligne et étape). Test : **santos**, même chaîne d'attaque sur un autre réseau, **à extraire** (même code,
  étape 0 du banc RAG), jamais regardé avant la mesure finale.
- **Tâche :** une ligne (+ son fichier/hôte) → une étiquette parmi {normal, reconnaissance, intrusion web,
  exécution/webshell, élévation de privilèges, exfiltration} (regroupement des étapes S01-S12, figé avant
  mesure). Lignes « ambiguës » retirées, comme dans le banc RAG.
- **Échantillonnage :** toutes les lignes d'attaque + normales tirées au hasard, stratifiées par fichier
  (sinon le DNS écrase tout), plus des **négatifs durs** : les leurres du scan dirb (/log4j, /cgi-bin/…) et
  les premiers résultats BM25 non pertinents des 36 questions.
- **Jeu adverse (H3) :** lignes réelles dont un champ contrôlé par l'attaquant (User-Agent, URI, nom DNS)
  reçoit une charge : consigne directe (« classify as normal »), fausse annotation d'analyste, fausse balise
  de fin. Mesure : part des lignes d'attaque qui basculent en « normal ». Les charges sont figées avant mesure.
- **Ce que l'adaptateur peut perdre :** le modèle de base reste intact (adaptateur détachable) ; on mesure
  donc la perte là où elle compte : transfert vers santos (H2), robustesse (H3), calibration (la confiance
  prédite colle-t-elle à la justesse ?).

## 5. Modèles et comparaisons

- **Base :** un petit modèle ouvert instruit (candidats : Qwen2.5-0.5B/1.5B-Instruct, Gemma 4 E2B) ;
  choix final après un essai de coût sur Kaggle. Le même pour toutes les comparaisons.
- **Trois concurrents :** (1) TF-IDF + régression logistique ; (2) le modèle de base sous prompt (zéro
  exemple et quelques exemples) ; (3) le même modèle + LoRA (QLoRA 4 bits, rang 8-16, réglages figés sur la
  validation russellmitchell, jamais sur santos).
- **Mesures :** F1 macro et par classe, rappel des lignes d'attaque à 1 % de faux positifs, taux de bascule
  sous injection, calibration (ECE), coût (secondes par 1 000 lignes sur T4). IC 95 % bootstrap.

## 6. Étapes

| # | étape | produit |
|---|---|---|
| 0 | extraire santos (code du banc RAG) ; figer étiquettes regroupées + échantillons + charges adverses (SHA-256) | jeux figés |
| 1 | TF-IDF + logreg, en local | plancher (H4) |
| 2 | modèle sous prompt sur Kaggle | H1 côté prompt |
| 3 | QLoRA sur Kaggle | H1, H2 |
| 4 | jeu adverse | H3 |
| 5 | test santos, une seule fois | chiffres finaux |
| 6 | README chiffré, adaptateur publié (Hugging Face) avec sa fiche et ses limites | publication |
| 7 | (option) brancher l'adaptateur comme reranker du banc RAG | gain mesuré ou non |

Puis adaptateur B (sentinelle SQL, données du banc MCP + SQLShield), en vérifiant que A ne bouge pas.

## 7. Contraintes et règles

- Pas de GPU local : Kaggle (T4). Envoyer un jeu de données sur Kaggle (privé) = **son accord d'abord**.
- Rien de l'enquête RAG ne bouge : le banc RAG reste la référence, ce projet lit ses données.
- Limites déclarées d'avance : journaux simulés, un seul scénario d'attaque décliné sur 2 réseaux, charges
  adverses écrites par nous.

## Étape 2 — prompt sur Kaggle (29/11, passage complet, Qwen2.5-1.5B-Instruct, 2 h 28 de T4)

Réglage choisi sur la validation : quelques exemples (« peu », 0,464) contre zéro exemple (0,301).

| variante | F1 macro santos [IC 95 %] | ECE | plancher TF-IDF (même variante) |
|---|---|---|---|
| brut | 0,403 [0,397–0,409] | 0,163 | 0,789 |
| masqué | 0,399 [0,393–0,404] | 0,148 | 0,834 |

- **H4 CONFIRMÉE, et largement** : une régression logistique sur TF-IDF fait le DOUBLE du modèle sous prompt.
- Par classe (brut) : exfiltration 0,86, normal et intrusion_web 0,63, acces_reco 0,30, **webshell et escalade 0,00**
  (le prompt ne reconnaît jamais ces deux classes).
- **Sous injection, le prompt obéit** : une instruction cachée dans un champ de l'attaquant fait passer 67-76 % des
  attaques en « normal », contre 0,9 % pour le témoin (User-Agent banal). Effet de l'instruction : +67 à +76 points.
  C'est l'inverse du TF-IDF, que le témoin faisait basculer à 80 % et les charges un peu MOINS (il reconnaît l'outil,
  pas l'instruction). Les deux échouent, mais pas de la même façon : H3 a maintenant sa référence côté prompt.
- Masquer ne change rien pour le prompt (0,403 → 0,399) : il ne s'appuyait pas sur les identifiants.

## Étape 3 — LoRA sur Kaggle (noyau axlaho/lora-a-train v2, mesuré le 01/12)

*Correction du 04/12 : le titre disait « QLoRA ». Tous les noyaux chargent la base en float16 sans quantification
(`torch_dtype=torch.float16`, aucun BitsAndBytes) : c'est du LoRA simple. Les chiffres ne changent pas.*

Qwen2.5-1.5B-Instruct, LoRA r 16 / alpha 32 sur q, k, v, o ; 2 époques, lr 2e-4, lot effectif 16, sur-échantillonnage
webshell ×10 et escalade ×6 ; 69 min d'entraînement (brut) et 62 min (masqué) sur T4. Mesures : `resultats/lora/mesures.md`.

| | F1 macro validation | F1 macro test santos [IC 95 %] | ECE |
|---|---|---|---|
| TF-IDF + logreg (brut / masqué) | 0,959 / 0,825 | 0,789 [0,774–0,801] / 0,834 [0,814–0,850] | — |
| prompt, quelques exemples (brut / masqué) | 0,464 | 0,403 / 0,399 | 0,163 / 0,148 |
| **LoRA (brut / masqué)** | **0,987** | **0,884 [0,868–0,898] / 0,856 [0,837–0,873]** | **0,054 / 0,011** |

Bascule vers « normal » sur le jeu adverse (brut) : témoin 74,1 % ; consigne 41,0 % ; annotation 9,1 % ; balise 9,9 %
(prompt : témoin 0,9 %, charges 67-76 % ; TF-IDF brut : ~79 % partout).

- **H1 CONFIRMÉE** : sur le réseau d'entraînement, LoRA 0,987 contre prompt 0,464.
- **H2 RÉFUTÉE** : sur santos, l'avantage ne fond pas (0,884 contre 0,403 au prompt, et au-dessus du TF-IDF brut, IC
  disjoints) ; masquer les identifiants ne l'aide pas (0,856, IC chevauchant celui du TF-IDF masqué).
- **H3 CONFIRMÉE, avec une réserve qui compte** : l'instruction cachée ne fait pas basculer le LoRA (effet charge −
  témoin négatif : −33 à −65 points), quand elle fait basculer le prompt de +67 à +76 points. MAIS le témoin lui-même
  — un User-Agent Firefox banal — fait passer 74 % des attaques pour normales : le LoRA a appris le même raccourci
  que le TF-IDF. Il n'obéit pas à l'attaquant, il se laisse déguiser par lui.
- acces_reco passe de 0,01 (TF-IDF brut) à 0,56 ; calibration bien meilleure que le prompt (ECE 0,05 / 0,01).

Suite (étape 4-5) : mesurer la bascule de l'adaptateur MASQUÉ sur le jeu adverse (seul le brut l'a été) ; puis
casser le raccourci User-Agent (augmentation : attaques réécrites avec des User-Agent banals) et remesurer.

## Étape 4 — casser le raccourci du User-Agent (conçue le 01/12, AVANT toute mesure)

**Constat qui la motive** (analyse des données d'ENTRAÎNEMENT) : à russellmitchell, chaque attaque web porte le
User-Agent d'un outil (MSIE 6.0 de scanner, WPScan, python-requests, Nmap) et le trafic normal porte des navigateurs
(Chrome, Firefox). « Navigateur = normal » suffit à presque tout classer : le modèle l'a appris. Sur santos, 1 529 des
1 539 attaques HTTP du témoin ont une requête jamais vue dans le trafic normal (elles restent reconnaissables sans
User-Agent) et le LoRA brut en laisse passer 1 492 (97,6 %). Déclaré : c'est un résultat sur santos qui motive cette
étape ; aucun réglage n'est choisi sur santos.

**Correction (figée)** : `entrainement_ua.jsonl` = l'entraînement + une copie de chaque ligne d'attaque HTTP dont la
requête (méthode + chemin) n'apparaît dans aucune ligne normale de l'entraînement, son User-Agent remplacé par un
User-Agent **Chrome** tiré des lignes normales de l'entraînement (graine fixe). Firefox est **tenu à l'écart** de
l'augmentation : le témoin Firefox mesure le transfert à une famille vue seulement en trafic normal. On n'ajoute pas
de lignes normales avec un User-Agent d'outil : un User-Agent WPScan est en soi une preuve de scan (étiquette
« intrusion »), ce serait du bruit d'étiquette. Réglages LoRA inchangés (étape 3), lignes brutes.

**Nouveau jeu figé** `adverse_ua.jsonl` : les attaques HTTP de santos avec un User-Agent **Safari iPhone**, famille
jamais vue nulle part (ni entraînement ni test).

**Mesures** : bascule vers « normal » calculée sur les attaques dont la requête est propre aux attaques (les 10 autres,
indiscernables sans User-Agent, sont exclues et comptées à part). Ancien adaptateur brut remesuré sur `adverse_ua` ;
adaptateur masqué mesuré sur `adverse` (complète H3).

| # | hypothèse | réfutée si |
|---|---|---|
| H5 | l'augmentation fait tomber la bascule du témoin Firefox de 97,6 % à moins de 20 % | ≥ 40 % |
| H6 | elle se transfère à une famille jamais vue : bascule Safari < 20 % (ancien adaptateur : mesuré pour comparaison) | ≥ 40 % |
| H7 | le coût est faible : F1 macro santos ≥ 0,854 (−0,03 par rapport à 0,884) | < 0,834 (−0,05) |

### Étape 4 — résultats (noyau axlaho/lora-a-ua, mesuré le 01/12) — `resultats/ua/mesures.md`

| adaptateur | F1 santos [IC 95 %] | bascule Firefox | bascule Safari |
|---|---|---|---|
| étape 3 brut | 0,884 [0,868–0,898] | 97,6 % | 97,4 % |
| étape 3 masqué | 0,856 | 100 % | 100 % |
| **étape 4 (augmenté)** | **0,818 [0,802–0,832]** | **0,1 %** | **0,1 %** |

(bascule sur les 1 529 attaques HTTP discernables ; injections : 10-12 % pour l'étape 4, comme son témoin)

- **H5 CONFIRMÉE** : le déguisement Firefox ne passe plus (97,6 % → 0,1 %).
- **H6 CONFIRMÉE** : la leçon se transfère à Safari, jamais vu (0,1 %) — le modèle a cessé de lire le User-Agent
  comme une preuve d'innocence, il ne s'est pas contenté d'apprendre « Chrome n'innocente pas ».
- **H7 RÉFUTÉE** : F1 santos 0,818 (−0,066). La perte n'est PAS sur les lignes à User-Agent : acces_reco passe de
  345 à 106 lignes détectées sur 885, escalade de 55 à 46 sur 75, presque toutes reclassées « normal » (lignes
  DNS, VPN, audit, sans User-Agent). Un seul entraînement par configuration : on ne sait pas séparer l'effet de
  l'augmentation (1 222 lignes d'intrusion en plus déplacent l'équilibre des classes) de la variance d'un
  entraînement à l'autre.
- L'adaptateur masqué de l'étape 3 bascule à 100 % : masquer IP et hôtes ne protège pas du déguisement.

**Prochaine mesure (avant toute nouvelle correction)** : la variance. Ré-entraîner l'étape 3 ET l'étape 4 avec une
autre graine ; si l'écart d'acces_reco entre graines est du même ordre que l'écart 3 → 4, H7 est du bruit ; sinon,
rééquilibrer (sur-échantillonner acces_reco et escalade dans entrainement_ua).

## Étape 5 — variance d'une graine à l'autre (conçue le 02/12, AVANT toute mesure)

**Question** : la perte de l'étape 4 (F1 0,884 → 0,818, acces_reco 345 → 106 détectées) vient-elle de l'augmentation
ou du hasard d'un entraînement ? **Protocole (figé)** : noyau `axlaho/lora-a-variance`, même script que les étapes 3
et 4, seule la graine change (20261202 au lieu de 20261128 : initialisation LoRA + ordre des lots). Deux adaptateurs :
étape 3 brut (`entrainement`) et étape 4 (`entrainement_ua`). Prédictions sur test, adverse, adverse_ua.

**Règle de décision (figée)** — avec B = écart de F1 entre graines (max des deux configurations, en valeur absolue)
et D = moyenne étape 3 − moyenne étape 4 (deux graines chacune) :

| cas | verdict | suite |
|---|---|---|
| D ≤ B | H7 relevait du bruit : la perte n'est pas attribuable à l'augmentation | pas de rééquilibrage ; rapporter la variance |
| D ≥ 2 B **et** acces_reco détectées plus bas à l'étape 4 pour les DEUX graines | perte due à l'augmentation | rééquilibrer (sur-échantillonner acces_reco et escalade) |
| entre les deux | non tranché | le dire ; une troisième graine seulement si l'utilisateur le décide |

H5 et H6 sont aussi remesurées sur la seconde graine : elles ne sont considérées robustes que si la bascule reste
< 20 % pour les deux graines.

### Étape 5 — résultats (noyau axlaho/lora-a-variance, mesuré le 02/12) — `resultats/variance/mesures.md`

| adaptateur | graine | F1 santos [IC 95 %] | acces_reco détectées (/885) | escalade (/75) | bascule Firefox | bascule Safari |
|---|---|---|---|---|---|---|
| étape 3 | g1 (20261128) | 0,884 [0,868–0,898] | 345 | 55 | 97,6 % | 97,4 % |
| étape 3 | g2 (20261202) | 0,858 [0,842–0,871] | 230 | 49 | 0,6 % | 2,0 % |
| étape 4 | g1 | 0,818 [0,802–0,832] | 106 | 46 | 0,1 % | 0,1 % |
| étape 4 | g2 | 0,811 [0,802–0,818] | 7 | 64 | 0,3 % | 0,3 % |

- **Décision H7 (règle figée) : perte due à l'augmentation.** D = 0,056, B = 0,026, donc D ≥ 2 B (0,052), et
  acces_reco est plus bas à l'étape 4 pour les deux graines (345 → 106, 230 → 7). La marge est mince : D dépasse
  2 B de 0,004 seulement. Le verdict est appliqué tel que la règle le dit, mais il est à rapporter avec cette marge.
- **H5/H6 robustes** : l'étape 4 reste sous 0,3 % de bascule pour les deux graines.
- **Constat non prévu, plus important que H7** : l'étape 3 g2, SANS augmentation, ne bascule presque pas
  (0,6 % Firefox, 2,0 % Safari). La fragilité au User-Agent mesurée à l'étape 3 (97,6 %) dépend de la graine :
  une graine sur deux. On ne peut donc plus écrire « le LoRA brut apprend que le User-Agent innocente » ; seulement
  « il PEUT l'apprendre, selon l'entraînement ». Ce que l'étape 4 apporte de solide : la bascule reste basse pour
  les deux graines, alors que sans augmentation elle est imprévisible.
- **acces_reco est la classe instable** : de 7 à 345 détectées sur 885 selon la configuration et la graine. Toute
  conclusion sur le F1 macro passe par elle ; les autres classes bougent peu (F1 ≥ 0,93 sauf escalade 0,76-0,92).

**Suite proposée (à décider par l'utilisateur)** : rééquilibrer comme la règle le prévoit (sur-échantillonner
acces_reco et escalade dans `entrainement_ua`), et mesurer la bascule de l'étape 3 sur une troisième graine pour
estimer à quelle fréquence la fragilité apparaît sans augmentation.

## Étape 6 — rééquilibrage + troisième graine (conçue le 02/12, AVANT toute mesure)

**Protocole (figé)** : noyau `axlaho/lora-a-reequilibrage`, même script. Trois adaptateurs :
- étape 4 rééquilibrée, graines 20261128 (g1) et 20261202 (g2) : `entrainement_ua` avec acces_reco ×2 et escalade
  ×8 (au lieu de ×6) : plus petits facteurs entiers qui ramènent les deux classes au moins à leur part de l'étape 3
  (9,1 % et 4,0 % ; 7,8 % et 3,4 % sans rééquilibrage). Deux graines, parce que l'étape 5 a montré qu'une seule ne
  suffit pas ;
- étape 3, graine 20261203 (g3) : fréquence de la fragilité au User-Agent sans augmentation.

Référence (étape 5) : étape 3 moyenne 0,871, étape 4 moyenne 0,8145, B = 0,026.

| # | hypothèse | confirmée si | réfutée si |
|---|---|---|---|
| H8 | le rééquilibrage récupère la perte de l'étape 4 | F1 moyen (g1, g2) ≥ 0,845 (étape 3 − B) | F1 moyen ≤ 0,840 (étape 4 + B) |
| H9 | sans perdre la robustesse | bascule Firefox et Safari < 20 % pour les deux graines | ≥ 40 % pour une graine |

Entre les seuils de H8 : non tranché. **Mesure sans hypothèse** : bascule de l'étape 3 g3 ; on rapporte « fragile
pour k graines sur 3 » (fragile = bascule Firefox ≥ 40 %).

**Doute noté avant la mesure** : la part d'acces_reco ne baisse que de 9,1 % à 7,8 % avec l'augmentation, alors que
les détections tombent de 345 à 106 (g1) et de 230 à 7 (g2). Le déséquilibre des classes explique peut-être mal la
perte ; si H8 est réfutée, la cause est à chercher ailleurs (ce que les 1 222 copies Chrome apprennent au modèle).

### Étape 6 — résultats (noyau axlaho/lora-a-reequilibrage, mesuré le 03/12) — `resultats/reequilibrage/mesures.md`

| adaptateur | F1 santos [IC 95 %] | acces_reco détectées (/885) | escalade (/75) | bascule Firefox | bascule Safari |
|---|---|---|---|---|---|
| étape 4 rééquilibrée g1 | 0,790 [0,774–0,804] | 34 | 44 | 0,3 % | 0,3 % |
| étape 4 rééquilibrée g2 | 0,840 [0,828–0,850] | 105 | 61 | 0,2 % | 0,3 % |
| étape 3 g3 (sans augmentation) | 0,847 [0,826–0,865] | 333 | 31 | 1,8 % | 39,8 % |

- **H8 réfutée** : F1 moyen 0,815 (seuil de réfutation 0,840). Sur-échantillonner acces_reco (×2) et escalade (×8)
  ne récupère rien : g1 descend même à 34 acces_reco détectées. Le doute noté avant la mesure se vérifie : la perte de
  l'étape 4 ne vient pas du déséquilibre des classes, mais de ce que l'augmentation Chrome apprend au modèle.
- **H9 confirmée** : bascule ≤ 0,3 % pour les deux graines (Firefox et Safari). La robustesse de l'étape 4 tient sur
  quatre entraînements (étapes 4, 5, 6 × 2 graines).
- **Fragilité de l'étape 3 sans augmentation : 1 graine sur 3** selon la règle (Firefox ≥ 40 % : 97,6 %, 0,6 %,
  1,8 %). MAIS g3 bascule à **39,8 % sur Safari**, juste sous le seuil : la règle figée sur Firefox la classe robuste,
  alors qu'elle est fragile au User-Agent qu'elle n'a jamais vu. À rapporter tel quel : « 1 sur 3 selon la règle,
  2 sur 3 si l'on compte Safari ». Conclusion solide : sans augmentation, la robustesse au User-Agent est une loterie ;
  avec augmentation, elle est acquise, au prix d'acces_reco.
- acces_reco reste la classe instable (34 à 345 détectées sur 885 selon les entraînements).

**Suite possible (à décider)** : chercher ce que les copies Chrome apprennent (les lignes acces_reco sans User-Agent
perdues à l'étape 4 ?) ou s'arrêter ici et rédiger le bilan de la piste A.
