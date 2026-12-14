from unittest.mock import ANY

import pendulum
import pytest
from freezegun import freeze_time

from data_inclusion.schema.v1 import (
    Frais,
    ModeAccueil,
    ModeMobilisation,
    PersonneMobilisatrice,
    Public,
    Service,
    Structure,
    Thematique,
    qualite,
)

from .factories import service_factory, structure_factory

# les règles qui comptent dans le score de qualité d'un service
REGLES_DU_SCORE = [
    regle
    for regle in qualite.regles
    if regle.compte_dans_le_score and Service in regle.modeles
]


@pytest.mark.parametrize(
    ("service", "attendu"),
    [
        pytest.param(
            service_factory(
                adresse=None,
            ),
            None,
            id="sans_adresse_ok",
        ),
        pytest.param(
            service_factory(
                adresse=None,
                modes_mobilisation=[ModeMobilisation.SE_PRESENTER],
            ),
            0.0,
            id="se_presenter_sans_adresse",
        ),
        pytest.param(
            service_factory(
                adresse=None,
                modes_accueil=[
                    ModeAccueil.EN_PRESENTIEL,
                ],
            ),
            0.0,
            id="en_presentiel_sans_adresse",
        ),
        pytest.param(
            service_factory(
                adresse="1 rue de la paix",
                modes_mobilisation=[ModeMobilisation.SE_PRESENTER],
            ),
            1.0,
            id="se_presenter_avec_adresse",
        ),
        pytest.param(
            service_factory(
                adresse="1 rue de la paix",
                modes_accueil=[
                    ModeAccueil.EN_PRESENTIEL,
                ],
            ),
            1.0,
            id="en_presentiel_avec_adresse",
        ),
    ],
)
def test_critere_adresse_bien_definie(service: Service, attendu: float):
    assert qualite.adresse_bien_definie(service) == attendu


@pytest.mark.parametrize(
    ("service", "attendu"),
    [
        pytest.param(
            service_factory(
                telephone=None,
            ),
            None,
            id="sans_telephone_ok",
        ),
        pytest.param(
            service_factory(
                telephone=None,
                modes_mobilisation=[ModeMobilisation.TELEPHONER],
            ),
            0.0,
            id="telephoner_sans_telephone",
        ),
        pytest.param(
            service_factory(
                telephone="3615",
                modes_mobilisation=[ModeMobilisation.TELEPHONER],
            ),
            1.0,
            id="telephoner_avec_telephone",
        ),
    ],
)
def test_critere_telephone_bien_defini(service: Service, attendu: float):
    assert qualite.telephone_bien_defini(service) == attendu


@pytest.mark.parametrize(
    ("service", "attendu"),
    [
        pytest.param(
            service_factory(
                courriel=None,
            ),
            None,
            id="sans_telephone_ok",
        ),
        pytest.param(
            service_factory(
                courriel=None,
                modes_mobilisation=[ModeMobilisation.ENVOYER_UN_COURRIEL],
            ),
            0.0,
            id="envoyer_un_mail_sans_courriel",
        ),
        pytest.param(
            service_factory(
                courriel="lorem@ipsum.dolor",
                modes_mobilisation=[ModeMobilisation.ENVOYER_UN_COURRIEL],
            ),
            1.0,
            id="envoyer_un_mail_avec_courriel",
        ),
    ],
)
def test_critere_courriel_bien_defini(service: Service, attendu: float):
    assert qualite.courriel_bien_defini(service) == attendu


@freeze_time("2024-01-01")
@pytest.mark.parametrize(
    ("age", "attendu"),
    [
        pytest.param(pendulum.Duration(), 1.0, id="aujourdhui"),
        pytest.param(pendulum.Duration(months=6), 1.0, id="6_mois"),
        pytest.param(pendulum.Duration(months=15), 0.5, id="entre_6_mois_et_2_ans"),
        pytest.param(pendulum.Duration(years=2), 0.0, id="2_ans"),
    ],
)
def test_critere_date_maj_recente(age: pendulum.Duration, attendu: float):
    service = service_factory(date_maj=pendulum.today() - age)

    assert qualite.date_maj_recente(service) == pytest.approx(attendu, rel=0.01)


@freeze_time("2024-01-01")
@pytest.mark.parametrize(
    ("source", "attendu"),
    [
        ("agefiph", None),
        ("france-travail", None),
        ("foobar", pytest.approx(0.0)),
    ],
)
def test_critere_date_maj_recente_sources(source, attendu):
    service = service_factory(date_maj="2021-01-01", source=source)
    assert qualite.date_maj_recente(service) == attendu


@pytest.mark.parametrize(
    ("nb_categories", "attendu"),
    [
        (1, 1.0),
        (4, 1.0),
        (5, 0.75),
        (6, 0.5),
        (7, 0.25),
        (8, 0.0),
        (16, 0.0),
    ],
)
def test_critere_thematiques_bien_definies_categories(
    nb_categories: int, attendu: float
):
    # une thématique par catégorie
    thematiques = list(
        {
            thematique.value.split("--")[0]: thematique for thematique in Thematique
        }.values()
    )[:nb_categories]
    service = service_factory(thematiques=thematiques)

    assert qualite.thematiques_bien_definies(service) == attendu


@pytest.mark.parametrize(
    ("thematiques", "attendu"),
    [
        pytest.param(None, 0.0, id="nul"),
        pytest.param([], 0.0, id="vide"),
        pytest.param([Thematique.SANTE__ADDICTIONS], 1.0, id="thematique_definie"),
        pytest.param(
            [
                thematique
                for thematique in Thematique
                if thematique.value.startswith("sante--")
            ],
            1.0,
            id="plusieurs_thematiques_dans_une_seule_categorie",
        ),
    ],
)
def test_critere_thematiques_bien_definies(
    thematiques: list[Thematique] | None, attendu: float
):
    service = service_factory(thematiques=thematiques)

    assert qualite.thematiques_bien_definies(service) == attendu


@pytest.mark.parametrize(
    ("publics", "attendu"),
    [
        pytest.param(None, 0.0, id="nul"),
        pytest.param([Public.FEMMES], 1.0, id="public_defini"),
    ],
)
def test_critere_au_moins_un_public(publics: list[Public], attendu: float):
    service = service_factory(publics=publics)

    assert qualite.au_moins_un_public(service) == attendu


@pytest.mark.parametrize(
    ("service", "attendu"),
    [
        pytest.param(
            service_factory(
                modes_mobilisation=None,
                mobilisable_par=None,
            ),
            0.0,
            id="nuls",
        ),
        pytest.param(
            service_factory(
                modes_mobilisation=None,
                mobilisable_par=[PersonneMobilisatrice.PROFESSIONNELS],
            ),
            0.5,
            id="sans_modes_mobilisation",
        ),
        pytest.param(
            service_factory(
                modes_mobilisation=[ModeMobilisation.TELEPHONER],
                mobilisable_par=None,
            ),
            0.5,
            id="sans_personnes_mobilisatrices",
        ),
        pytest.param(
            service_factory(
                modes_mobilisation=[ModeMobilisation.TELEPHONER],
                mobilisable_par=[PersonneMobilisatrice.PROFESSIONNELS],
            ),
            1.0,
            id="complets",
        ),
    ],
)
def test_critere_modes_mobilisation_bien_definis(service: Service, attendu: float):
    assert qualite.modes_mobilisation_bien_definis(service) == attendu


@pytest.mark.parametrize(
    ("service", "attendu"),
    [
        pytest.param(
            service_factory(
                courriel=None,
                lien_mobilisation=None,
                telephone=None,
            ),
            0.0,
            id="aucunes_coordonnees",
        ),
        pytest.param(
            service_factory(
                courriel=None,
                lien_mobilisation=None,
                telephone="3615",
            ),
            1.0,
            id="telephone_defini",
        ),
        pytest.param(
            service_factory(
                courriel="lorem@ipsum.dolor",
                lien_mobilisation=None,
                telephone=None,
            ),
            1.0,
            id="courriel_defini",
        ),
        pytest.param(
            service_factory(
                courriel=None,
                lien_mobilisation="https://foo.bar",
                telephone=None,
            ),
            1.0,
            id="lien_mobilisation_defini",
        ),
    ],
)
def test_critere_au_moins_un_moyen_de_contact(service: Service, attendu: float):
    assert qualite.au_moins_un_moyen_de_contact(service) == attendu


@pytest.mark.parametrize(
    ("longueur_description", "attendu"),
    [
        (49, 0.0),
        (50, 0.5),
        (199, 0.5),
        (200, 1.0),
        (1999, 1.0),
        (2000, 0.5),
        (10000, 0.5),
    ],
)
def test_critere_description_bien_definie(longueur_description: int, attendu: float):
    service = service_factory(description="." * longueur_description)
    assert qualite.description_bien_definie(service) == attendu


@pytest.mark.parametrize(
    ("service", "attendu"),
    [
        pytest.param(
            service_factory(frais=None),
            0.0,
            id="frais_non_definis",
        ),
        pytest.param(
            service_factory(frais=Frais.PAYANT, frais_precisions=None),
            0.5,
            id="avec_frais_sans_precisions",
        ),
        pytest.param(
            service_factory(frais=Frais.PAYANT, frais_precisions="lorem ipsum"),
            1.0,
            id="avec_frais_et_precisions",
        ),
        pytest.param(
            service_factory(frais=Frais.GRATUIT),
            1.0,
            id="sans_frais",
        ),
    ],
)
def test_critere_frais_bien_definis(service: Service, attendu: float):
    assert qualite.frais_bien_definis(service) == attendu


@pytest.mark.parametrize(
    ("service", "attendu"),
    [
        pytest.param(
            service_factory(
                date_maj=pendulum.today(),
                thematiques=[Thematique.SANTE__ADDICTIONS],
                frais=Frais.GRATUIT,
                publics=[Public.FEMMES],
                telephone="3615",
                modes_mobilisation=[ModeMobilisation.TELEPHONER],
                mobilisable_par=[PersonneMobilisatrice.PROFESSIONNELS],
                description="." * 500,
            ),
            1.0,
            id="service_parfait",
        ),
        pytest.param(
            service_factory(
                adresse="1 rue de la paix",
                telephone="3615",
                courriel="lorem@ipsum.dolor",
                frais=Frais.PAYANT,
                frais_precisions="lorem ipsum",
                description="." * 500,
                modes_accueil=[ModeAccueil.EN_PRESENTIEL],
                modes_mobilisation=[
                    ModeMobilisation.TELEPHONER,
                    ModeMobilisation.ENVOYER_UN_COURRIEL,
                ],
                mobilisable_par=[PersonneMobilisatrice.PROFESSIONNELS],
                date_maj=pendulum.today() - pendulum.Duration(years=3),
                thematiques=[Thematique.SANTE__ADDICTIONS],
                publics=[Public.FEMMES],
            ),
            round((len(REGLES_DU_SCORE) - 1) / len(REGLES_DU_SCORE), 2),
            id="service_presque_parfait_sans_date_maj",
        ),
        pytest.param(
            service_factory(
                date_maj=pendulum.today() - pendulum.Duration(years=3),
                description="." * 10,
            ),
            0.0,
            id="service_faisandé",
        ),
    ],
)
def test_score(service: Service, attendu: float):
    # le score est la moyenne des critères applicables

    score, details = qualite.score(service)

    assert score == pytest.approx(attendu, abs=0.01)
    assert details == {
        "001": ANY,  # adresse_bien_definie
        "002": ANY,  # modes_mobilisation_bien_definis
        "003": ANY,  # au_moins_un_public
        "004": ANY,  # thematiques_bien_definies
        "005": ANY,  # au_moins_un_moyen_de_contact
        "006": ANY,  # courriel_bien_defini
        "007": ANY,  # date_maj_recente
        "008": ANY,  # frais_bien_definis
        "009": ANY,  # description_bien_definie
        "010": ANY,  # telephone_bien_defini
    }


def suggestion_ids(instance) -> list[str]:
    return [suggestion["type"] for suggestion in qualite.suggestions(instance)]


@pytest.mark.parametrize("factory", [service_factory, structure_factory])
@pytest.mark.parametrize(
    ("nom", "attendu"),
    [
        ("Centre social Le Tournesol.", True),
        ("Centre social Le Tournesol", False),
        ("Centre social Le Tournesol etc.", False),
    ],
)
def test_suggestion_nom_sans_point_final(factory, nom, attendu):
    assert ("011" in suggestion_ids(factory(nom=nom))) == attendu


@pytest.mark.parametrize("factory", [service_factory, structure_factory])
@pytest.mark.parametrize(
    ("description", "telephone", "courriel"),
    [
        pytest.param("Un atelier pour reprendre confiance.", False, False, id="sans"),
        # numéros de téléphone
        pytest.param("Appelez le 0102030405.", True, False, id="tel_compact"),
        pytest.param("Appelez le 01 02 03 04 05.", True, False, id="tel_espaces"),
        pytest.param("Appelez le 01.02.03.04.05.", True, False, id="tel_points"),
        pytest.param("Appelez le 01-02-03-04-05.", True, False, id="tel_tirets"),
        pytest.param("Appelez le +33 1 02 03 04 05.", True, False, id="tel_indicatif"),
        pytest.param(
            "Appelez le +33102030405.", True, False, id="tel_indicatif_compact"
        ),
        pytest.param("Appelez le 0033 1 02 03 04 05.", True, False, id="tel_00"),
        pytest.param(
            "Appelez le +33 (0)1 02 03 04 05.", True, False, id="tel_indicatif_0"
        ),
        # adresses e-mail
        pytest.param("Écrivez à contact@example.fr.", False, True, id="courriel"),
        pytest.param(
            "Écrivez à j.d+test@sub.example.fr", False, True, id="courriel_complexe"
        ),
        pytest.param(
            "Appelez le 0102030405 ou écrivez à contact@example.fr",
            True,
            True,
            id="tel_et_courriel",
        ),
        # faux positifs à éviter
        pytest.param(
            "Ouvert de 9h à 12h, 35000 Rennes.", False, False, id="code_postal"
        ),
        pytest.param("Depuis 2019, 150 personnes.", False, False, id="nombres"),
        pytest.param("SIRET 12345678901234.", False, False, id="siret"),
        pytest.param("RDV @ la mairie.", False, False, id="arobase_seul"),
    ],
)
def test_suggestion_description_sans_coordonnees(
    factory, description, telephone, courriel
):
    ids = suggestion_ids(factory(description=description))

    assert ("012" in ids) == telephone
    assert ("013" in ids) == courriel


def test_suggestion_description_absente():
    ids = suggestion_ids(structure_factory(description=None))

    assert "012" not in ids
    assert "013" not in ids


def test_suggestions_structure():
    # seules les règles applicables aux structures sont évaluées
    structure = structure_factory(
        nom="Centre social.", description="Appelez le 0102030405."
    )

    assert qualite.suggestions(structure) == [
        {
            "type": "011",
            "titre": "Nom sans point final",
            "loc": ("nom",),
            "champs": ("nom",),
            "msg": "Retirer le point à la fin du nom.",
            "score": 0.0,
            "compte_dans_le_score": False,
        },
        {
            "type": "012",
            "titre": "Description sans numéro de téléphone",
            "loc": ("description",),
            "champs": ("description",),
            "msg": "Déplacer le numéro de téléphone dans le champ `telephone`.",
            "score": 0.0,
            "compte_dans_le_score": False,
        },
    ]


@freeze_time("2024-01-01")
def test_suggestions_service():
    service = service_factory(
        date_maj=pendulum.today() - pendulum.Duration(months=15),
        thematiques=[Thematique.SANTE__ADDICTIONS],
        frais=Frais.GRATUIT,
        publics=[Public.FEMMES],
        telephone="3615",
        modes_mobilisation=[ModeMobilisation.TELEPHONER],
        mobilisable_par=[PersonneMobilisatrice.PROFESSIONNELS],
        description="." * 500,
    )

    # une règle partiellement satisfaite fait l'objet d'une suggestion
    assert qualite.suggestions(service) == [
        {
            "type": "007",
            "titre": "Date de mise à jour récente",
            "loc": ("date_maj",),
            "champs": ("date_maj",),
            "msg": ANY,
            "score": pytest.approx(0.5, abs=0.01),
            "compte_dans_le_score": True,
        },
    ]


def test_suggestion_sur_plusieurs_champs():
    # comme pour un `model_validator` pydantic, `loc` est vide
    (suggestion,) = [
        suggestion
        for suggestion in qualite.suggestions(service_factory(frais=None))
        if suggestion["type"] == "008"
    ]

    assert suggestion["loc"] == ()
    assert suggestion["champs"] == ("frais", "frais_precisions")


def test_les_suggestions_ne_changent_pas_le_score():
    service = service_factory(
        nom="Atelier.",
        description="Appelez le 0102030405 ou écrivez à contact@example.fr." * 5,
    )
    reference = service_factory(nom="Atelier", description="." * 300)

    assert suggestion_ids(service)[-3:] == ["011", "012", "013"]
    assert qualite.score(service) == qualite.score(reference)


def test_regle_id_unique():
    with pytest.raises(ValueError, match="duplicate rule id"):
        qualite.regles.regle(
            id="001",
            titre="Doublon",
            modeles=(Structure,),
            champs=("nom",),
            message="Doublon.",
        )(lambda instance: 1.0)
