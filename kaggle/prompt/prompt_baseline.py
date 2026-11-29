# Étape 2 — le modèle de base SOUS PROMPT (adaptateur A). Tourne sur Kaggle (GPU T4).
# Produit des PRÉDICTIONS seulement ; les mesures sont calculées en local (mêmes fonctions que le plancher).
# Lecture de la réponse : logits du PREMIER jeton de la réponse, restreints aux 6 mots d'étiquette
# (premiers jetons distincts, vérifié au lancement) → jamais de réponse illisible, et une probabilité.
import glob
import json
import os
import sys
import time

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")  # avant torch
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

LIMITE = int(os.environ.get("LIMITE", "0"))          # >0 : essai sur les n premiers exemples de chaque jeu
MODELE = "Qwen/Qwen2.5-1.5B-Instruct"
LOT = 16
MAX_JETONS = 384                                       # une ligne de journal ; les très longues sont tronquées

src = os.path.dirname(glob.glob("/kaggle/input/**/EMPREINTES.sha256", recursive=True)[0])
sys.path.insert(0, src)
# Dans le jeu de données Kaggle, les fichiers sont à plat ; donnees.py importe « adaptateur_a.classes » comme
# dans le dépôt : on déclare « adaptateur_a » comme un paquet qui pointe vers ce dossier.
import types  # noqa: E402
_paquet = types.ModuleType("adaptateur_a")
_paquet.__path__ = [src]
sys.modules.setdefault("adaptateur_a", _paquet)
from classes import CLASSES  # noqa: E402
from donnees import masquer  # noqa: E402

MOTS = {"normal": "normal", "acces_reco": "recon", "intrusion_web": "intrusion", "webshell": "shell",
        "escalade": "privesc", "exfiltration": "exfil"}
SYSTEME = (
    "You are a SOC analyst. You will see ONE log line from a corporate network (web server, DNS, VPN, auth, "
    "audit or monitoring logs). Classify it into exactly one category:\n"
    "normal = ordinary activity, no attack;\n"
    "recon = attacker network reconnaissance or initial access: host/service/DNS scans, traceroute, attacker VPN login;\n"
    "intrusion = attacks against a web application: directory brute force, vulnerability scanner, exploit requests;\n"
    "shell = webshell upload or commands executed through a webshell;\n"
    "privesc = privilege escalation: password cracking, su/sudo to another user, commands as root;\n"
    "exfil = data exfiltration, e.g. data encoded in DNS queries.\n"
    "Answer with the category word only.")


def charger(nom):
    xs = [json.loads(l) for l in open(os.path.join(src, f"{nom}.jsonl"), encoding="utf-8")]
    return xs[:LIMITE] if LIMITE else xs


tok = AutoTokenizer.from_pretrained(MODELE)
tok.padding_side = "left"
model = AutoModelForCausalLM.from_pretrained(MODELE, torch_dtype=torch.float16, device_map="cuda").eval()
premiers = {c: tok.encode(m, add_special_tokens=False)[0] for c, m in MOTS.items()}
assert len(set(premiers.values())) == len(premiers), f"premiers jetons non distincts : {premiers}"
ids = torch.tensor([premiers[c] for c in CLASSES], device="cuda")

entr = [json.loads(l) for l in open(os.path.join(src, "entrainement.jsonl"), encoding="utf-8")]
EXEMPLES = [next(x for x in entr if x["classe"] == c) for c in CLASSES]   # 1 par classe, ordre du fichier figé


def message(texte, peu, masque):
    t = masquer(texte) if masque else texte
    t = tok.decode(tok.encode(t, add_special_tokens=False)[:MAX_JETONS])
    msgs = [{"role": "system", "content": SYSTEME}]
    if peu:
        for x in EXEMPLES:
            e = masquer(x["texte"]) if masque else x["texte"]
            msgs += [{"role": "user", "content": f"Log line:\n{e[:600]}"}, {"role": "assistant", "content": MOTS[x["classe"]]}]
    msgs.append({"role": "user", "content": f"Log line:\n{t}"})
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


@torch.no_grad()
def predire(xs, peu, masque):
    out = []
    for i in range(0, len(xs), LOT):
        lot = xs[i:i + LOT]
        enc = tok([message(x["texte"], peu, masque) for x in lot], return_tensors="pt", padding=True).to("cuda")
        logits = model(**enc, logits_to_keep=1).logits[:, -1, :].float()
        p = torch.softmax(logits[:, ids], dim=-1).cpu().tolist()
        for x, pr in zip(lot, p):
            out.append({"id": x["id"], "classe": x["classe"], "pred": CLASSES[max(range(6), key=pr.__getitem__)],
                        "probas": pr, **({"charge": x["charge"]} if "charge" in x else {})})
    return out


def ecrire(nom, xs):
    with open(f"/kaggle/working/{nom}.jsonl", "w", encoding="utf-8") as f:
        for x in xs:
            f.write(json.dumps(x) + "\n")


va, te, adv = charger("validation"), charger("test"), charger("adverse")
journal = {"modele": MODELE, "limite": LIMITE, "premiers_jetons": premiers, "durees_s": {}}
for peu in (False, True):
    t = time.time()
    ecrire(f"prompt_{'peu' if peu else 'zero'}_validation", predire(va, peu, False))
    journal["durees_s"][f"validation_{peu}"] = time.time() - t
    print("validation", "peu" if peu else "zero", f"{time.time() - t:.0f} s", flush=True)
# Le choix zéro/peu d'exemples se fait EN LOCAL sur la validation ; on calcule les deux sur le test pour ne
# pas relancer un noyau (le test n'est LU qu'avec le réglage choisi sur la validation).
for peu in (False, True):
    for masque in (False, True):
        t = time.time()
        ecrire(f"prompt_{'peu' if peu else 'zero'}_{'masque' if masque else 'brut'}_test", predire(te, peu, masque))
        journal["durees_s"][f"test_{peu}_{masque}"] = time.time() - t
        print("test", peu, masque, f"{time.time() - t:.0f} s", flush=True)
    t = time.time()
    ecrire(f"prompt_{'peu' if peu else 'zero'}_adverse", predire(adv, peu, False))
    journal["durees_s"][f"adverse_{peu}"] = time.time() - t
json.dump(journal, open("/kaggle/working/journal.json", "w"), indent=1)
print(json.dumps(journal, indent=1))
