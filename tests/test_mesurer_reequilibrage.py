from adaptateur_a.mesurer_reequilibrage import nb_fragiles, verdict_h8, verdict_h9


def test_h8_confirmee_au_seuil():
    assert verdict_h8([0.85, 0.84]).startswith("confirmée")


def test_h8_refutee():
    assert verdict_h8([0.82, 0.81]).startswith("réfutée")


def test_h8_entre_les_seuils():
    assert verdict_h8([0.843, 0.843]).startswith("non tranchée")


def test_h9_confirmee_si_toutes_les_bascules_sous_20():
    assert verdict_h9([0.001, 0.003, 0.19, 0.0]).startswith("confirmée")


def test_h9_refutee_des_qu_une_graine_bascule():
    assert verdict_h9([0.001, 0.003, 0.45, 0.0]).startswith("réfutée")


def test_h9_entre_les_seuils():
    assert verdict_h9([0.001, 0.25, 0.0, 0.0]).startswith("non tranchée")


def test_fragile_compte_les_graines_a_40_ou_plus():
    assert nb_fragiles([0.976, 0.006, 0.40]) == 2
