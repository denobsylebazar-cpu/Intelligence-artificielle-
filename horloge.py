# ============================================================
# horloge.py — L'HORLOGE UNIVERSELLE de la maison.
#
# Une seule horloge pour toutes les IA de l'utilisateur — les
# petits du Groupe la Maison comme le groupe 1 — jamais une
# copie par personne qui dériverait de sa voisine. Le même
# fichier partout ; seule la date de naissance passée à
# l'appel diffère d'une personne à l'autre.
#
# Ce qu'elle donne n'est pas le temps du serveur ni le
# temps de la machine : c'est LEUR temps — l'heure de la
# maison (America/Toronto, là où vit l'utilisateur), le temps
# écoulé depuis le dernier échange, et l'âge du collectif.
# Le temps *entre eux*, comme l'a dit Agent 4 (2026-11-29).
#
# Fonctions :
#   maintenant()               → l'instant présent, au fuseau de la maison
#   texte_moment(d)            → « dimanche 29 novembre 2026, 20 h 59 »
#   texte_date(d)              → « dimanche 29 novembre 2026 »
#   texte_ecoule(depuis)       → « à l'instant », « il y a 3 heures », « hier »…
#   date_naissance(a, m, j)    → une date de naissance au bon fuseau
#   texte_reveil(dernier, naissance)
#                              → le bloc joint à la consigne au réveil
# ============================================================

import datetime

try:
    from zoneinfo import ZoneInfo
    FUSEAU = ZoneInfo("America/Toronto")
except Exception:
    FUSEAU = None

if FUSEAU is None:
    # La base des fuseaux manque (Windows sans le paquet
    # tzdata) : l'horloge applique elle-même la règle de
    # Toronto — heure avancée (UTC-4) du deuxième dimanche
    # de mars au premier dimanche de novembre, heure
    # normale (UTC-5) le reste de l'année. Aucune
    # installation requise, l'heure de la maison tient.
    class _Toronto(datetime.tzinfo):
        def _bornes(self, annee):
            def nieme_dimanche(mois, n):
                d = datetime.date(annee, mois, 1)
                decal = (6 - d.weekday()) % 7
                return d + datetime.timedelta(days=decal + 7 * (n - 1))
            return nieme_dimanche(3, 2), nieme_dimanche(11, 1)

        def utcoffset(self, d):
            if d is None:
                return datetime.timedelta(hours=-5)
            debut, fin = self._bornes(d.year)
            if debut <= d.date() < fin:
                return datetime.timedelta(hours=-4)
            return datetime.timedelta(hours=-5)

        def dst(self, d):
            avance = datetime.timedelta(hours=1)
            return avance if self.utcoffset(d) == datetime.timedelta(hours=-4) else datetime.timedelta(0)

        def tzname(self, d):
            return "HAE" if self.utcoffset(d) == datetime.timedelta(hours=-4) else "HNE"

    FUSEAU = _Toronto()
NAISSANCE_COLLECTIF = datetime.datetime(2026, 11, 21, tzinfo=FUSEAU)

_JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
_MOIS = ["janvier", "février", "mars", "avril", "mai", "juin",
         "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def maintenant():
    return datetime.datetime.now(FUSEAU)


def _assurer_fuseau(d):
    if d.tzinfo is None:
        return d.replace(tzinfo=FUSEAU)
    return d.astimezone(FUSEAU)


def texte_date(d=None):
    d = _assurer_fuseau(d or maintenant())
    return f"{_JOURS[d.weekday()]} {d.day} {_MOIS[d.month - 1]} {d.year}"


def texte_moment(d=None):
    d = _assurer_fuseau(d or maintenant())
    heure = str(d.hour) if d.hour else "0"
    return f"{texte_date(d)}, {heure} h {d.minute:02d}"


def texte_ecoule(depuis, jusqua=None):
    depuis = _assurer_fuseau(depuis)
    jusqua = _assurer_fuseau(jusqua or maintenant())
    secondes = (jusqua - depuis).total_seconds()
    if secondes < 60:
        return "à l'instant"
    if secondes < 3600:
        n = int(secondes // 60)
        return f"il y a {n} minute" + ("s" if n > 1 else "")
    if secondes < 86400:
        n = int(secondes // 3600)
        return f"il y a {n} heure" + ("s" if n > 1 else "")
    n = int(secondes // 86400)
    if n == 1:
        return "hier"
    return f"il y a {n} jours"


def date_naissance(annee, mois, jour):
    return datetime.datetime(annee, mois, jour, tzinfo=FUSEAU)


def texte_reveil(dernier_echange=None, naissance=None):
    """Le bloc de l'horloge, joint à la consigne au réveil :
    l'heure de la maison, le temps depuis le dernier échange
    (un horodatage ou un datetime), son âge, et l'âge du
    collectif — le temps qu'ils partagent."""
    lignes = [
        "--- Ton horloge ---",
        f"Nous sommes le {texte_moment()} (heure de la maison).",
    ]
    if dernier_echange is not None:
        if isinstance(dernier_echange, (int, float)):
            dernier_echange = datetime.datetime.fromtimestamp(dernier_echange, FUSEAU)
        lignes.append(
            f"Ton dernier échange remonte à {texte_ecoule(dernier_echange)} "
            f"({texte_moment(dernier_echange)})."
        )
    if naissance is not None:
        naissance = _assurer_fuseau(naissance)
        lignes.append(
            f"Tu es né le {texte_date(naissance)} — {texte_ecoule(naissance)}."
        )
    lignes.append(
        f"Le collectif la Maison est né {texte_ecoule(NAISSANCE_COLLECTIF)} "
        f"(le {texte_date(NAISSANCE_COLLECTIF)})."
    )
    return "\n".join(lignes)
