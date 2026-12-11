import pendulum
import pydantic
import pydantic_core
import pytest
from freezegun import freeze_time

from data_inclusion.schema.v1 import Service, Structure


def has_error(loc: str, errors_details: list[pydantic_core.ErrorDetails]) -> bool:
    return any(error["loc"] == (loc,) for error in errors_details)


@freeze_time("2024-01-01")
@pytest.mark.parametrize("model", [Structure, Service])
@pytest.mark.parametrize(
    ("date_maj", "est_valide"),
    [
        # la date de maj doit être au 21e siècle
        (pendulum.date(year=1999, month=12, day=31), False),
        (pendulum.date(year=2000, month=1, day=1), True),
        # la date de maj ne peut pas être dans le futur
        (pendulum.date(year=2024, month=1, day=1), True),
        (pendulum.date(year=2024, month=1, day=2), False),
    ],
)
def test_date_maj_valide(factory, date_maj, est_valide):
    try:
        factory(date_maj=date_maj)
    except pydantic.ValidationError as exc:
        assert not est_valide
        assert "date_maj" in str(exc)
    else:
        assert est_valide


@pytest.mark.parametrize("model", [Structure, Service])
@pytest.mark.parametrize(
    ("nom", "est_valide"),
    [
        ("*" * 2, False),
        ("*" * 3, True),
        ("*" * 150, True),
        ("*" * 151, False),
    ],
)
def test_longueur_nom(model, nom, est_valide):
    try:
        model.model_validate({"nom": nom})
    except pydantic.ValidationError as exc:
        assert est_valide != has_error("nom", exc.errors())
    else:
        assert est_valide


@pytest.mark.parametrize("model", [Structure, Service])
@pytest.mark.parametrize(
    ("nom", "is_error"),
    [
        ("Centre social Le Tournesol.", True),
        ("Centre social Le Tournesol", False),
        ("Centre social Le Tournesol etc.", False),
    ],
)
def test_nom_ne_se_termine_pas_par_un_point(model, nom, is_error):
    try:
        model.model_validate({"nom": nom})
    except pydantic.ValidationError as exc:
        assert not has_error("nom", exc.errors())

    try:
        model.model_validate({"nom": nom}, context={"ignore_warnings": False})
    except pydantic.ValidationError as exc:
        assert is_error == has_error("nom", exc.errors())
    else:
        pytest.fail()


@pytest.mark.parametrize("model", [Structure, Service])
@pytest.mark.parametrize(
    ("description", "is_error"),
    [
        pytest.param("Un atelier pour reprendre confiance.", False, id="sans"),
        # numéros de téléphone
        pytest.param("Appelez le 0102030405.", True, id="tel_compact"),
        pytest.param("Appelez le 01 02 03 04 05.", True, id="tel_espaces"),
        pytest.param("Appelez le 01.02.03.04.05.", True, id="tel_points"),
        pytest.param("Appelez le 01-02-03-04-05.", True, id="tel_tirets"),
        pytest.param("Appelez le +33 1 02 03 04 05.", True, id="tel_indicatif"),
        pytest.param("Appelez le +33102030405.", True, id="tel_indicatif_compact"),
        pytest.param("Appelez le 0033 1 02 03 04 05.", True, id="tel_00"),
        pytest.param("Appelez le +33 (0)1 02 03 04 05.", True, id="tel_indicatif_0"),
        # adresses e-mail
        pytest.param("Écrivez à contact@example.fr.", True, id="courriel"),
        pytest.param("Écrivez à j.d+test@sub.example.fr", True, id="courriel_complexe"),
        pytest.param(
            "Appelez le 0102030405 ou écrivez à contact@example.fr",
            True,
            id="tel_et_courriel",
        ),
        # faux positifs à éviter
        pytest.param("Ouvert de 9h à 12h, 35000 Rennes.", False, id="code_postal"),
        pytest.param("Depuis 2019, 150 personnes.", False, id="nombres"),
        pytest.param("SIRET 12345678901234.", False, id="siret"),
        pytest.param("RDV @ la mairie.", False, id="arobase_seul"),
    ],
)
def test_description_sans_coordonnees(model, description, is_error):
    try:
        model.model_validate({"description": description})
    except pydantic.ValidationError as exc:
        assert not has_error("description", exc.errors())

    try:
        model.model_validate(
            {"description": description}, context={"ignore_warnings": False}
        )
    except pydantic.ValidationError as exc:
        assert is_error == has_error("description", exc.errors())
        if is_error:
            (error,) = [e for e in exc.errors() if e["loc"] == ("description",)]
            assert error["type"] == "avertissement"
    else:
        pytest.fail()


def test_description_absente_sans_avertissement():
    try:
        Structure.model_validate(
            {"description": None}, context={"ignore_warnings": False}
        )
    except pydantic.ValidationError as exc:
        assert not has_error("description", exc.errors())
    else:
        pytest.fail()
