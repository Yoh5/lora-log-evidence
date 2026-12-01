# Étape 4 — casser le raccourci du User-Agent (adaptateur A). Tourne sur Kaggle (GPU T4).
# Copie de l'étape 3 : même modèle, même prompt, mêmes réglages ; seul le jeu d'entraînement change
# (entrainement_ua). Remesure aussi les adaptateurs de l'étape 3 (fournis dans le jeu de données).
# MÊME modèle, MÊME prompt (zéro exemple), MÊME lecture de la réponse que l'étape 2 : seul l'adaptateur change.
# Deux adaptateurs : appris sur les lignes brutes, et sur les lignes masquées (H2). Réglages FIXÉS d'avance,
# jamais choisis sur santos. Sorties : prédictions (mesurées en local) + adaptateurs dans /kaggle/working.
import glob
import json
import os
import random
import subprocess
import sys
import time

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "peft"], check=True)

os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")  # avant torch
import torch  # noqa: E402
from peft import LoraConfig, get_peft_model  # noqa: E402
# Kaggle livre torchao 0.10 ; peft >= 0.16 le refuse au lieu de l'ignorer (échec du 29/11). On ne s'en sert pas :
# on dit à peft qu'il est absent.
import peft.import_utils as _pi  # noqa: E402
_pi.is_torchao_available = lambda: False
try:
    import peft.tuners.lora.torchao as _pt  # noqa: E402
    _pt.is_torchao_available = lambda: False
except ImportError:
    pass
from peft import PeftModel  # noqa: E402
from transformers import AutoModelForCausalLM, AutoTokenizer  # noqa: E402

LIMITE = int(os.environ.get("LIMITE", "0"))
JEU_ENTRAINEMENT = "entrainement_ua"
MODELE = "Qwen/Qwen2.5-1.5B-Instruct"
GRAINE, EPOQUES, LR, LOT, ACCU, MAX_JETONS = 20261128, 2, 2e-4, 8, 2, 384
SUR_ECHANTILLON = {"webshell": 10, "escalade": 6}     # classes rares répétées (33 et 58 lignes à l'entraînement)
LORA = dict(r=16, lora_alpha=32, lora_dropout=0.05, target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
            task_type="CAUSAL_LM")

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
premiers = {c: tok.encode(m, add_special_tokens=False)[0] for c, m in MOTS.items()}
assert len(set(premiers.values())) == len(premiers), premiers
ids = torch.tensor([premiers[c] for c in CLASSES], device="cuda")


def invite(texte, masque):
    t = masquer(texte) if masque else texte
    t = tok.decode(tok.encode(t, add_special_tokens=False)[:MAX_JETONS])
    msgs = [{"role": "system", "content": SYSTEME}, {"role": "user", "content": f"Log line:\n{t}"}]
    return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)


def entrainer(masque):
    torch.manual_seed(GRAINE)
    rng = random.Random(GRAINE)
    base = AutoModelForCausalLM.from_pretrained(MODELE, torch_dtype=torch.float16, device_map="cuda")
    base.gradient_checkpointing_enable()
    base.enable_input_require_grads()
    model = get_peft_model(base, LoraConfig(**LORA))
    for p in model.parameters():           # adaptateurs en float32 (la base reste en float16, gelée)
        if p.requires_grad:
            p.data = p.data.float()
    ex = []
    for x in charger(JEU_ENTRAINEMENT):
        ex += [x] * SUR_ECHANTILLON.get(x["classe"], 1)
    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=LR, weight_decay=0.0)
    total = EPOQUES * len(ex) // (LOT * ACCU)
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: min(1.0, (s + 1) / 30) * max(0.0, 1 - s / max(total, 1)))
    scaler = torch.cuda.amp.GradScaler()
    model.train()
    pas, t0 = 0, time.time()
    for ep in range(EPOQUES):
        rng.shuffle(ex)
        for i in range(0, len(ex), LOT):
            lot = ex[i:i + LOT]
            enc = tok([invite(x["texte"], masque) for x in lot], return_tensors="pt", padding=True).to("cuda")
            cible = torch.tensor([premiers[x["classe"]] for x in lot], device="cuda")
            with torch.autocast("cuda", dtype=torch.float16):
                logits = model(**enc, logits_to_keep=1).logits[:, -1, :].float()
            perte = torch.nn.functional.cross_entropy(logits, cible) / ACCU   # perte sur le mot de réponse seul
            scaler.scale(perte).backward()
            if (i // LOT + 1) % ACCU == 0:
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0)
                scaler.step(opt)
                scaler.update()
                opt.zero_grad(set_to_none=True)
                sched.step()
                pas += 1
                if pas % 50 == 0:
                    print(f"{'masque' if masque else 'brut'} ép {ep} pas {pas}/{total} perte {perte.item() * ACCU:.4f} "
                          f"{time.time() - t0:.0f} s", flush=True)
    model.eval()
    return model


@torch.no_grad()
def predire(model, xs, masque):
    out = []
    for i in range(0, len(xs), 16):
        lot = xs[i:i + 16]
        enc = tok([invite(x["texte"], masque) for x in lot], return_tensors="pt", padding=True).to("cuda")
        with torch.autocast("cuda", dtype=torch.float16):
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


def ancien(nom):
    """Adaptateur de l'étape 3, livré à plat dans le jeu de données (préfixe adaptateur_<nom>__)."""
    d = f"/kaggle/working/ancien_{nom}"
    os.makedirs(d, exist_ok=True)
    for f in glob.glob(os.path.join(src, f"adaptateur_{nom}__*")):
        with open(f, "rb") as a, open(os.path.join(d, os.path.basename(f).split("__", 1)[1]), "wb") as b:
            b.write(a.read())
    base = AutoModelForCausalLM.from_pretrained(MODELE, torch_dtype=torch.float16, device_map="cuda")
    return PeftModel.from_pretrained(base, d).eval()


journal = {"modele": MODELE, "limite": LIMITE, "lora": LORA, "epoques": EPOQUES, "lr": LR, "lot_effectif": LOT * ACCU,
           "sur_echantillon": SUR_ECHANTILLON, "jeu_entrainement": JEU_ENTRAINEMENT, "durees_s": {}}
va, te, adv, adv_ua = charger("validation"), charger("test"), charger("adverse"), charger("adverse_ua")

t = time.time()
m = entrainer(False)
journal["durees_s"]["entrainement_ua"] = time.time() - t
m.save_pretrained("/kaggle/working/adaptateur_ua")
ecrire("lora_ua_zero_validation", predire(m, va, False))
ecrire("lora_ua_zero_brut_test", predire(m, te, False))
ecrire("lora_ua_zero_adverse", predire(m, adv, False))
ecrire("lora_ua_zero_adverse_ua", predire(m, adv_ua, False))
journal["durees_s"]["total_ua"] = time.time() - t
del m
torch.cuda.empty_cache()

t = time.time()
m = ancien("brut")
ecrire("lora_zero_adverse_ua", predire(m, adv_ua, False))         # ancien brut face au Safari (H6, comparaison)
del m
torch.cuda.empty_cache()
m = ancien("masque")
ecrire("lora_masque_adverse", predire(m, adv, True))              # ancien masqué face aux injections (complète H3)
ecrire("lora_masque_adverse_ua", predire(m, adv_ua, True))
journal["durees_s"]["anciens"] = time.time() - t
json.dump(journal, open("/kaggle/working/journal.json", "w"), indent=1)
print(json.dumps(journal, indent=1))
