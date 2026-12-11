import re
from contextlib import contextmanager

import pydantic
import pydantic_core

# adresse e-mail potentielle, ex. "contact@example.fr"
COURRIEL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")

# numéro de téléphone français potentiel à 10 chiffres, avec ou sans indicatif,
# ex. "0102030405", "01 02 03 04 05", "01.02.03.04.05", "+33 1 02 03 04 05"
TELEPHONE_PATTERN = re.compile(
    r"""
    (?<![\d+])                                  # pas au milieu d’un nombre
    (?:(?:\+|00)33[\s.-]?(?:\(0\)[\s.-]?)?|0)   # indicatif ou 0 initial
    [1-9]
    (?:[\s.-]?\d{2}){4}
    (?!\d)
    """,
    re.VERBOSE,
)


def contient_un_courriel(value: str) -> bool:
    return COURRIEL_PATTERN.search(value) is not None


def contient_un_telephone(value: str) -> bool:
    return TELEPHONE_PATTERN.search(value) is not None


def description_sans_coordonnees(value: str | None) -> None:
    if value is None:
        return

    coordonnees = []
    if contient_un_telephone(value):
        coordonnees.append("un numéro de téléphone")
    if contient_un_courriel(value):
        coordonnees.append("une adresse e-mail")

    if coordonnees:
        raise ValueError(
            f"La description semble contenir {' et '.join(coordonnees)}. "
            "Utiliser de préférence les champs `telephone` et `courriel`."
        )


@contextmanager
def avertissement(info: pydantic.ValidationInfo):
    ignore_warnings = info.context is None or info.context.get("ignore_warnings", True)

    try:
        yield
    except ValueError as exc:
        if ignore_warnings:
            return
        raise pydantic_core.PydanticCustomError("avertissement", str(exc))
