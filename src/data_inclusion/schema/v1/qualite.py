"""Règles de qualité des structures et des services.

Une règle renvoie un résultat entre 0 et 1, ou None si elle n'est pas applicable.
Par exemple, la règle "adresse_bien_definie" ne s'applique que si le service propose
un mode d'accueil en présentiel ou une orientation bénéficiaire en présentiel.
"""

import pendulum

from data_inclusion.schema import validation
from data_inclusion.schema.regles import Registre
from data_inclusion.schema.v1 import (
    Frais,
    ModeAccueil,
    ModeMobilisation,
    Service,
    Structure,
)

regles = Registre()
suggestions = regles.suggestions
score = regles.score


@regles.regle(
    id="001",
    titre="Adresse bien définie",
    modeles=(Service,),
    champs=("adresse",),
    message=(
        "Renseigner l'adresse : le service est proposé en présentiel "
        "ou nécessite de se présenter."
    ),
)
def adresse_bien_definie(service: Service) -> float | None:
    critere_applicable = (
        service.modes_accueil and ModeAccueil.EN_PRESENTIEL in service.modes_accueil
    ) or (
        service.modes_mobilisation
        and ModeMobilisation.SE_PRESENTER in service.modes_mobilisation
    )

    if critere_applicable:
        return 1.0 if service.adresse else 0.0

    return None


@regles.regle(
    id="002",
    titre="Modes de mobilisation bien définis",
    modeles=(Service,),
    champs=("modes_mobilisation", "mobilisable_par"),
    message=(
        "Renseigner les modes de mobilisation "
        "et les personnes pouvant mobiliser le service."
    ),
)
def modes_mobilisation_bien_definis(service: Service) -> float:
    match service:
        case Service(modes_mobilisation=None, mobilisable_par=None):
            return 0.0
        case Service(modes_mobilisation=modes_mobilisation, mobilisable_par=None) if (
            modes_mobilisation is not None
        ):
            return 0.5
        case Service(modes_mobilisation=None, mobilisable_par=mobilisable_par) if (
            mobilisable_par is not None
        ):
            return 0.5
        case Service(
            modes_mobilisation=modes_mobilisation, mobilisable_par=mobilisable_par
        ) if modes_mobilisation is not None and mobilisable_par is not None:
            return 1.0
        case _:
            raise ValueError()


@regles.regle(
    id="003",
    titre="Au moins un public",
    modeles=(Service,),
    champs=("publics",),
    message="Renseigner au moins un public.",
)
def au_moins_un_public(service: Service) -> float:
    return 1.0 if service.publics else 0.0


@regles.regle(
    id="004",
    titre="Thématiques bien définies",
    modeles=(Service,),
    champs=("thematiques",),
    message=(
        "Renseigner au moins une thématique, "
        "en se limitant à 4 catégories de thématiques."
    ),
)
def thematiques_bien_definies(service: Service) -> float:
    # jusqu'à ce nombre de catégories, le service est considéré comme bien ciblé
    NB_CATEGORIES_IDEAL = 4
    # à partir de ce nombre de catégories, le service est considéré comme fourre-tout
    NB_CATEGORIES_EXCESSIF = 8

    if not service.thematiques:
        return 0.0

    nb_categories = len(
        {thematique.value.split("--")[0] for thematique in service.thematiques}
    )

    if nb_categories <= NB_CATEGORIES_IDEAL:
        return 1.0
    elif nb_categories < NB_CATEGORIES_EXCESSIF:
        # simple interpolation linéaire entre 0 et 1
        return (NB_CATEGORIES_EXCESSIF - nb_categories) / (
            NB_CATEGORIES_EXCESSIF - NB_CATEGORIES_IDEAL
        )
    else:
        return 0.0


@regles.regle(
    id="005",
    titre="Au moins un moyen de contact",
    modeles=(Service,),
    champs=("courriel", "lien_mobilisation", "telephone"),
    message=(
        "Renseigner au moins un moyen de contact : "
        "courriel, téléphone ou lien de mobilisation."
    ),
)
def au_moins_un_moyen_de_contact(service: Service) -> float:
    return (
        1.0
        if any(
            (
                service.courriel,
                service.lien_mobilisation,
                service.telephone,
            )
        )
        else 0.0
    )


@regles.regle(
    id="006",
    titre="Courriel bien défini",
    modeles=(Service,),
    champs=("courriel",),
    message="Renseigner le courriel : le service se mobilise par courriel.",
)
def courriel_bien_defini(service: Service) -> float | None:
    critere_applicable = (
        service.modes_mobilisation
        and ModeMobilisation.ENVOYER_UN_COURRIEL in service.modes_mobilisation
    )

    if critere_applicable:
        return 1.0 if service.courriel else 0.0

    return None


@regles.regle(
    id="007",
    titre="Date de mise à jour récente",
    modeles=(Service,),
    champs=("date_maj",),
    message=(
        "Vérifier et mettre à jour le service : "
        "la dernière modification date de plus de 6 mois."
    ),
)
def date_maj_recente(service: Service) -> float | None:
    SIX_MOIS = pendulum.duration(months=6)
    DEUX_ANS = pendulum.duration(years=2)

    if service.source in ["agefiph", "france-travail"]:
        return None

    if service.date_maj is None:
        return 0.0

    age = pendulum.instance(service.date_maj).diff(pendulum.now())

    if age < SIX_MOIS:
        return 1.0
    elif SIX_MOIS < age < DEUX_ANS:
        # simple interpolation linéaire entre 0 et 1
        return (DEUX_ANS - age) / (DEUX_ANS - SIX_MOIS)
    else:
        return 0.0


@regles.regle(
    id="008",
    titre="Frais bien définis",
    modeles=(Service,),
    champs=("frais", "frais_precisions"),
    message="Renseigner les frais et, si le service est payant, les préciser.",
)
def frais_bien_definis(service: Service) -> float:
    match service:
        case Service(frais=None):
            return 0.0
        case Service(frais=Frais.PAYANT, frais_precisions=None):
            return 0.5
        case Service(frais=Frais.PAYANT, frais_precisions=frais_precisions) if (
            frais_precisions
        ):
            return 1.0
        case Service(frais=Frais.GRATUIT):
            return 1.0
        case _:
            raise ValueError(service)


@regles.regle(
    id="009",
    titre="Description bien définie",
    modeles=(Service,),
    champs=("description",),
    message="Viser une description entre 200 et 2000 caractères.",
)
def description_bien_definie(service: Service) -> float:
    TRES_COURTE = range(1, 50)
    COURTE = range(50, 200)
    IDEALE = range(200, 2000)
    LONGUE = range(2000, 10001)

    if len(service.description) in TRES_COURTE:
        return 0.0
    elif len(service.description) in COURTE:
        return 0.5
    elif len(service.description) in IDEALE:
        return 1.0
    elif len(service.description) in LONGUE:
        return 0.5
    else:
        raise ValueError(service)


@regles.regle(
    id="010",
    titre="Téléphone bien défini",
    modeles=(Service,),
    champs=("telephone",),
    message="Renseigner le téléphone : le service se mobilise par téléphone.",
)
def telephone_bien_defini(service: Service) -> float | None:
    critere_applicable = (
        service.modes_mobilisation
        and ModeMobilisation.TELEPHONER in service.modes_mobilisation
    )
    if critere_applicable:
        return 1.0 if service.telephone else 0.0

    return None


@regles.regle(
    id="011",
    titre="Nom sans point final",
    modeles=(Service, Structure),
    champs=("nom",),
    message="Retirer le point à la fin du nom.",
    compte_dans_le_score=False,
)
def nom_sans_point_final(instance: Service | Structure) -> float:
    if instance.nom.endswith(".") and not instance.nom.endswith("etc."):
        return 0.0
    return 1.0


@regles.regle(
    id="012",
    titre="Description sans numéro de téléphone",
    modeles=(Service, Structure),
    champs=("description",),
    message="Déplacer le numéro de téléphone dans le champ `telephone`.",
    compte_dans_le_score=False,
)
def description_sans_telephone(instance: Service | Structure) -> float | None:
    if instance.description is None:
        return None
    return 0.0 if validation.contient_un_telephone(instance.description) else 1.0


@regles.regle(
    id="013",
    titre="Description sans adresse e-mail",
    modeles=(Service, Structure),
    champs=("description",),
    message="Déplacer l'adresse e-mail dans le champ `courriel`.",
    compte_dans_le_score=False,
)
def description_sans_courriel(instance: Service | Structure) -> float | None:
    if instance.description is None:
        return None
    return 0.0 if validation.contient_un_courriel(instance.description) else 1.0
