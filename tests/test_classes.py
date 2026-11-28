import pytest

from adaptateur_a.classes import CLASSES, classe


def test_la_plus_specifique_gagne():
    assert classe(["attacker", "attacker_http", "foothold", "dirb"]) == "intrusion_web"
    assert classe(["foothold", "webshell_cmd"]) == "webshell"
    assert classe(["attacker", "dnsteal", "dnsteal-received"]) == "exfiltration"


def test_sans_etiquette_normal_et_inconnue_refusee():
    assert classe([]) == "normal"
    with pytest.raises(ValueError):
        classe(["nouvelle_etape"])


def test_six_classes():
    assert len(CLASSES) == 6 and CLASSES[0] == "normal"
