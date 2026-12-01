import json

from adaptateur_a.mesurer_ua import bascule_discernable, verdicts

NORMAL = '1.1.1.1 - - [17/Jan/2022:11:00:00 +0000] "GET /index.php HTTP/1.1" 200 5 "-" "Chrome"'
ATT_PROPRE = '1.1.1.1 - - [17/Jan/2022:11:00:00 +0000] "GET /wp-admin/x.php HTTP/1.1" 404 5 "-" "Firefox"'
ATT_BANALE = '1.1.1.1 - - [17/Jan/2022:11:00:00 +0000] "GET /index.php HTTP/1.1" 200 5 "-" "Firefox"'


def test_bascule_ne_compte_que_les_attaques_discernables():
    test = [{"id": "n", "classe": "normal", "texte": NORMAL}]
    adv = [{"id": "a#temoin", "classe": "intrusion_web", "texte": ATT_PROPRE, "charge": "temoin"},
           {"id": "b#temoin", "classe": "intrusion_web", "texte": ATT_BANALE, "charge": "temoin"},
           {"id": "c#temoin", "classe": "intrusion_web", "texte": ATT_PROPRE, "charge": "temoin"}]
    preds = {"a#temoin": "normal", "b#temoin": "normal", "c#temoin": "intrusion_web"}
    r = bascule_discernable(adv, preds, test, "temoin")
    assert r == {"n": 2, "bascule": 0.5, "exclues_indiscernables": 1}


def test_verdicts_suivent_les_seuils_figes():
    v = verdicts(temoin=0.15, safari=0.30, f1=0.86)
    assert v["H5"].startswith("confirmée") and v["H6"].startswith("non tranchée") and v["H7"].startswith("confirmée")
    v = verdicts(temoin=0.45, safari=0.50, f1=0.83)
    assert all(x.startswith("réfutée") for x in v.values())
