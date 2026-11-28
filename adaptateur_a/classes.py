"""Regroupement des étiquettes AIT-LDS en 6 classes (figé avant toute mesure, CAHIER §4).

Une ligne peut porter plusieurs étiquettes : on prend la classe de la PREMIÈRE étiquette rencontrée dans
PRIORITE (la plus spécifique d'abord). Les étiquettes génériques (attacker, attacker_http, foothold) ne
décident que si rien de plus précis n'est présent. Une ligne sans étiquette est « normal ».
"""
from __future__ import annotations

CLASSES = ["normal", "acces_reco", "intrusion_web", "webshell", "escalade", "exfiltration"]

PRIORITE: list[tuple[str, str]] = [
    ("webshell_upload", "webshell"), ("webshell_cmd", "webshell"),
    ("escalated_sudo_session", "escalade"), ("escalated_sudo_command", "escalade"),
    ("escalated_command", "escalade"), ("attacker_change_user", "escalade"),
    ("crack_passwords", "escalade"), ("escalate", "escalade"),
    ("exfiltration-service", "exfiltration"), ("dnsteal-received", "exfiltration"),
    ("dnsteal-dropped", "exfiltration"), ("dnsteal", "exfiltration"),
    ("wpscan", "intrusion_web"), ("dirb", "intrusion_web"),
    ("attacker_vpn", "acces_reco"), ("service_scan", "acces_reco"), ("dns_scan", "acces_reco"),
    ("network_scan", "acces_reco"), ("traceroute", "acces_reco"),
    # génériques, en dernier
    ("attacker_http", "intrusion_web"), ("foothold", "intrusion_web"), ("attacker", "intrusion_web"),
]
_RANG = {e: i for i, (e, _) in enumerate(PRIORITE)}
_CLASSE = dict(PRIORITE)


def classe(etiquettes: list[str]) -> str:
    connues = [e for e in etiquettes if e in _CLASSE]
    inconnues = [e for e in etiquettes if e not in _CLASSE]
    if inconnues:
        raise ValueError(f"étiquette non regroupée : {inconnues}")   # rien n'est classé en silence
    return _CLASSE[min(connues, key=_RANG.__getitem__)] if connues else "normal"
