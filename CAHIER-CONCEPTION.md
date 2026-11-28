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
