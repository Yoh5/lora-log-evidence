# Adaptateurs LoRA mesurés — bilan de la piste A (04/12/2026)

*[English version](README.md)*

> **Un petit modèle ajusté par LoRA reconnaît-il, dans des journaux, les lignes qui prouvent une attaque mieux que
> le même modèle sous un bon prompt — sur un réseau qu'il n'a jamais vu, et quand l'attaquant écrit dans le
> journal pour le tromper ?**

Oui, nettement : **0,884 de F1 macro contre 0,403 au prompt**, sur un réseau jamais vu. L'instruction cachée par
l'attaquant, qui fait obéir le modèle à prompt, ne fait pas obéir le modèle ajusté. **Mais le modèle ajusté peut
apprendre un raccourci** : « un User-Agent de navigateur, c'est du trafic normal ». Un attaquant qui change son
User-Agent passe alors inaperçu dans 97,6 % des cas. Ce raccourci apparaît **selon la graine d'entraînement**. Une
augmentation de données le supprime de façon stable (bascule ≤ 0,3 % sur quatre entraînements), au prix d'une
classe moins bien détectée.

Tout a été posé **avant** chaque mesure (hypothèses, seuils, règles de décision), y compris les hypothèses qui ont
été réfutées. Le détail, étape par étape, est dans [`CAHIER-CONCEPTION.md`](CAHIER-CONCEPTION.md).

## Le montage

| | |
|---|---|
| **Données** | AIT-LDS v2.0 (Zenodo 5789064, CC BY-NC-SA 4.0) : journaux simulés d'une même chaîne d'attaque (VPN, scans, brute force web, WPScan, webshell, élévation, exfiltration DNS) sur plusieurs réseaux, étiquetés ligne par ligne |
| **Entraînement / validation** | réseau `russellmitchell` : 8 085 / 2 021 lignes (toutes les attaques + normales stratifiées par fichier) |
| **Test** | réseau `santos`, **jamais regardé** avant la mesure : 10 007 lignes |
| **Tâche** | une ligne → une classe parmi 6 : normal, accès/reconnaissance, intrusion web, webshell, escalade, exfiltration |
| **Jeu adverse** | 9 080 lignes d'attaque de santos dont un champ contrôlé par l'attaquant (User-Agent, URI, nom DNS) porte une charge : consigne directe, fausse annotation d'analyste, fausse balise de fin ; et un **témoin** (User-Agent Firefox banal, sans instruction) |
| **Modèle** | Qwen2.5-1.5B-Instruct, le même pour le prompt et pour LoRA |
| **LoRA** | LoRA r 16 / alpha 32 sur q, k, v, o, modèle de base gelé en float16 (le plan prévoyait QLoRA 4 bits ; à 1,5 B ce n'était pas nécessaire, les entraînements sont en LoRA simple) ; entraîné à donner le mot de la classe en premier ; 2 époques ; ~1 h sur une T4 Kaggle gratuite |
| **Concurrents** | TF-IDF + régression logistique (garde-fou), prompt à quelques exemples, LoRA |

Jeux figés par empreinte SHA-256 (`data/EMPREINTES.sha256`). IC 95 % par bootstrap.

## Résultats

### Sur le réseau jamais vu

| méthode | F1 macro santos [IC 95 %] | calibration (ECE) |
|---|---|---|
| prompt, quelques exemples | 0,403 [0,397–0,409] | 0,163 |
| TF-IDF + régression logistique | 0,789 [0,774–0,801] | — |
| **LoRA** | **0,884 [0,868–0,898]** | **0,054** |

Le prompt ne reconnaît **jamais** les classes webshell et escalade (F1 0,00). Une régression logistique fait le
double du prompt. Le LoRA dépasse les deux, avec une confiance bien calibrée.

### Sous injection : obéir n'est pas la même chose que se laisser déguiser

Part des attaques classées « normal » (bascule) :

| | témoin (User-Agent Firefox, sans instruction) | charges (instruction cachée) |
|---|---|---|
| prompt | 0,9 % | **67 à 76 %** |
| TF-IDF | ~79 % | ~79 % |
| LoRA (étape 3, 1ʳᵉ graine) | **74,1 %** | 9 à 41 % |

Le modèle à prompt **obéit** à l'attaquant. Le LoRA n'obéit pas : la charge le fait même moins basculer que le
témoin. Mais le témoin à lui seul, un User-Agent de navigateur sans aucune instruction, suffit à faire passer les
attaques pour normales. Le LoRA a appris le même raccourci que la régression logistique : dans les données
d'entraînement, chaque attaque web portait le User-Agent d'un outil, et le trafic normal celui d'un navigateur.

### Casser le raccourci

Correction : 1 222 copies des attaques HTTP reconnaissables sans User-Agent, avec un User-Agent **Chrome** pris
dans le trafic normal. Firefox est tenu à l'écart (il sert de témoin), et Safari n'apparaît nulle part (il mesure
le transfert à l'inconnu).

| adaptateur | graine | F1 santos | bascule Firefox | bascule Safari (jamais vu) |
|---|---|---|---|---|
| sans augmentation | g1 | 0,884 | **97,6 %** | **97,4 %** |
| sans augmentation | g2 | 0,858 | 0,6 % | 2,0 % |
| sans augmentation | g3 | 0,847 | 1,8 % | **39,8 %** |
| avec augmentation | g1 | 0,818 | 0,1 % | 0,1 % |
| avec augmentation | g2 | 0,811 | 0,3 % | 0,3 % |
| avec augmentation + rééquilibrage | g1 | 0,790 | 0,3 % | 0,3 % |
| avec augmentation + rééquilibrage | g2 | 0,840 | 0,2 % | 0,3 % |

- **Sans augmentation, la robustesse est une loterie** : fragile pour 1 graine sur 3 selon la règle figée
  (Firefox ≥ 40 %), 2 sur 3 si l'on compte Safari (39,8 %, juste sous le seuil).
- **Avec augmentation, elle est acquise** : bascule ≤ 0,3 % sur les quatre entraînements, Safari compris. Le
  modèle a cessé de lire le User-Agent comme une preuve d'innocence. Il n'a pas seulement appris que Chrome
  n'innocente pas.
- **Le prix** : environ −0,06 de F1, presque entièrement sur la classe accès/reconnaissance (lignes VPN, DNS et
  audit, sans User-Agent). Rééquilibrer les classes ne le récupère pas. La perte vient de ce que l'augmentation
  apprend au modèle, pas du déséquilibre des classes.

## Les hypothèses, telles qu'elles ont été posées

| | hypothèse (posée avant la mesure) | verdict |
|---|---|---|
| H1 | sur le réseau d'entraînement, LoRA > prompt | **confirmée** (0,987 contre 0,464 en validation) |
| H2 | sur santos, l'avantage du LoRA fond, sauf si on masque les identifiants | **réfutée** : il ne fond pas (0,884), et masquer n'aide pas (0,856) |
| H3 | sous injection, le prompt bascule plus que le LoRA | **confirmée, avec réserve** : vrai pour l'instruction, mais le LoRA se laisse déguiser |
| H4 | TF-IDF + logreg fait au moins aussi bien que le prompt | **confirmée** (0,789 contre 0,403) |
| H5 | l'augmentation fait tomber la bascule Firefox sous 20 % | **confirmée** (97,6 % → 0,1 %) |
| H6 | elle se transfère à Safari, jamais vu | **confirmée** (0,1 %) |
| H7 | pour un coût faible (F1 ≥ 0,854) | **réfutée** (0,818) ; perte attribuée à l'augmentation par une règle figée, marge mince |
| H8 | le rééquilibrage récupère la perte | **réfutée** (0,815 en moyenne) |
| H9 | sans perdre la robustesse | **confirmée** (≤ 0,3 %) |

## Ce que ça veut dire pour qui branche un LLM sur des journaux

1. **Un prompt ne remplace pas un apprentissage** pour classer des lignes de journal : 0,40 contre 0,88 avec le
   même modèle, et une régression logistique fait déjà le double du prompt.
2. **Un modèle à prompt lit les journaux comme des instructions.** Or l'attaquant écrit une partie des journaux
   (User-Agent, URI, requêtes DNS).
3. **Un modèle ajusté n'obéit pas, mais il hérite des raccourcis de ses données.** Mesurer la robustesse sur une
   seule graine ne suffit pas : le même entraînement, relancé, donnait 97,6 % ou 0,6 % de bascule.
4. **Une augmentation ciblée rend la robustesse stable**, et ce gain se paie ailleurs. Il faut mesurer les deux.

## Limites

- Journaux **simulés**, un seul scénario d'attaque, décliné sur deux réseaux.
- Charges adverses écrites par nous ; un attaquant réel en essaierait d'autres.
- Un seul petit modèle (1,5 B). Le résultat ne dit rien des grands modèles.
- La classe accès/reconnaissance est **instable** : de 7 à 345 lignes détectées sur 885 selon l'entraînement.
  Toute conclusion sur le F1 macro passe par elle.
- Le verdict de H7 tient à une marge de 0,004 au-dessus du seuil de la règle.

## Travaux proches

Le plus proche : Chagna et Goldschmidt, arXiv 2602.06777 (février 2026), eux aussi sur AIT-LDS v2.0 avec LoRA
(Qwen2.5-3B-Instruct), puis distillation vers 0,5 B. Leur tâche est la détection par **session**, avec un découpage
aléatoire 90/10. Ils ne tiennent aucun réseau à l'écart, ne comparent pas au même modèle sous prompt, ne testent
pas l'injection et ne rapportent pas la variance entre graines. Ce sont précisément les quatre axes de ce travail.

## Reproduire

Noyaux Kaggle (privés) : `axlaho/lora-a-prompt-baseline`, `lora-a-train`, `lora-a-ua`, `lora-a-variance`,
`lora-a-reequilibrage` (sources dans `kaggle/`). Mesures locales : `resultats/*/mesures.md`, produites à partir des
prédictions téléchargées. L’adaptateur augmenté est sur Hugging Face : [Yoh5/lora-log-evidence](https://huggingface.co/Yoh5/lora-log-evidence).

## Suite possible

- Comprendre ce que les copies Chrome font perdre sur accès/reconnaissance.
- Publier l'adaptateur augmenté sur Hugging Face, avec sa fiche et ces limites.
- Adaptateur B : la sentinelle SQL, sur le même modèle de base, en vérifiant que A ne bouge pas.
