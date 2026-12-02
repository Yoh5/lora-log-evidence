from adaptateur_a.mesurer_variance import decision, detectees


def test_detectees_compte_les_lignes_bien_classees_d_une_classe():
    xs = [{"classe": "acces_reco", "pred": "acces_reco"}, {"classe": "acces_reco", "pred": "normal"},
          {"classe": "normal", "pred": "acces_reco"}]
    assert detectees(xs, "acces_reco") == 1


def test_ecart_dans_le_bruit():
    # B = 0,05 (étape 3 entre graines), D = 0,03 → bruit
    assert decision([0.88, 0.83], [0.82, 0.83], [345, 200], [106, 300]).startswith("bruit")


def test_ecart_du_a_l_augmentation():
    # B = 0,01, D = 0,065 ≥ 2B, reco plus bas à l'étape 4 pour les deux graines
    assert decision([0.884, 0.880], [0.818, 0.816], [345, 330], [106, 120]).startswith("augmentation")


def test_ecart_grand_mais_reco_pas_plus_bas_pour_les_deux_graines():
    assert decision([0.884, 0.880], [0.818, 0.816], [345, 100], [106, 120]).startswith("non tranché")


def test_entre_les_deux_seuils():
    # B = 0,02, D = 0,03 : ni ≤ B ni ≥ 2B
    assert decision([0.88, 0.86], [0.84, 0.84], [345, 330], [106, 120]).startswith("non tranché")
