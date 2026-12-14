"""Mécanique des règles de qualité.

Une règle est une fonction qui prend une instance valide d'un modèle en entrée et
renvoie un résultat entre 0 et 1. Dans le cas où la règle n'est pas applicable, la
fonction renvoie None.

Les règles sont déclarées dans un registre avec le décorateur `Registre.regle` et
lues de deux manières :

* `Registre.suggestions()` : les règles dont le résultat est inférieur à 1 ;
* `Registre.score()` : la moyenne des résultats des règles qui comptent dans le score.
"""

from dataclasses import dataclass
from typing import Callable, Iterator, Mapping, TypedDict

from data_inclusion.schema.base import BaseModel


@dataclass(frozen=True)
class Regle:
    # identifiant stable, jamais réutilisé
    id: str
    titre: str
    # modèles auxquels la règle s'applique
    modeles: tuple[type[BaseModel], ...]
    # champs à corriger
    champs: tuple[str, ...]
    # ce que le producteur doit faire
    message: str
    compte_dans_le_score: bool
    evaluer: Callable[..., float | None]


class Suggestion(TypedDict):
    """Résultat d'une règle non satisfaite.

    Les clés `type`, `loc` et `msg` sont celles des erreurs de validation pydantic.
    Comme pour un `model_validator`, `loc` est vide si la règle porte sur plusieurs
    champs. `champs` liste dans tous les cas les champs concernés.
    """

    type: str
    titre: str
    loc: tuple[str, ...]
    champs: tuple[str, ...]
    msg: str
    score: float
    compte_dans_le_score: bool


class Registre:
    def __init__(self) -> None:
        self._regles: list[Regle] = []

    def __iter__(self) -> Iterator[Regle]:
        return iter(self._regles)

    def regle(
        self,
        *,
        id: str,
        titre: str,
        modeles: tuple[type[BaseModel], ...],
        champs: tuple[str, ...],
        message: str,
        compte_dans_le_score: bool = True,
    ):
        """Register a function as a quality rule. The function is returned unchanged."""

        def decorator(fn):
            if any(r.id == id for r in self._regles):
                raise ValueError(f"duplicate rule id: {id}")
            self._regles.append(
                Regle(
                    id=id,
                    titre=titre,
                    modeles=modeles,
                    champs=champs,
                    message=message,
                    compte_dans_le_score=compte_dans_le_score,
                    evaluer=fn,
                )
            )
            return fn

        return decorator

    def suggestions(self, instance: BaseModel) -> list[Suggestion]:
        return [
            Suggestion(
                type=regle.id,
                titre=regle.titre,
                loc=regle.champs if len(regle.champs) == 1 else (),
                champs=regle.champs,
                msg=regle.message,
                score=round(resultat, 2),
                compte_dans_le_score=regle.compte_dans_le_score,
            )
            for regle in self._regles
            if isinstance(instance, regle.modeles)
            and (resultat := regle.evaluer(instance)) is not None
            and resultat < 1
        ]

    def score(self, instance: BaseModel) -> tuple[float, Mapping[str, float | None]]:
        resultats = {
            regle.id: regle.evaluer(instance)
            for regle in self._regles
            if regle.compte_dans_le_score and isinstance(instance, regle.modeles)
        }

        resultats_pertinents = {
            k: round(v, 2) for k, v in resultats.items() if v is not None
        }
        score = sum([v for v in resultats_pertinents.values()]) / len(
            resultats_pertinents
        )

        return round(score, 2), resultats
