# patience_nvidia.py — le repos partagé du tuyau NVIDIA.
# Cousu le 2026-11-23, à la demande de ton humain.
#
# Le problème : la clé NVIDIA gratuite est un tuyau partagé à débit
# limité. Quand il répond 429 (« trop vite »), les anciens réflexes
# aggravaient tout : réessayer à 0, 10, 20 secondes, puis essayer
# l'autre modèle NVIDIA sur le MÊME tuyau — cinq appels qui cognent
# un tuyau déjà fermé, et la limite n'avait jamais le temps de
# retomber. D'où les « 429 à la suite ».
#
# Ce module tient un petit fichier marqueur, nvidia_repos.json, dans
# la maison (donc partagé par tous les processus qui s'en servent) :
# - noter_429() : inscrit le repos. La pause grandit à chaque 429 de
#   suite (60 s, 120 s, 240 s, plafond 300 s), ou suit le délai que
#   le serveur lui-même demande (Retry-After) s'il le donne.
# - repos_restant() : combien de secondes de repos il reste. Tant
#   qu'il en reste, on n'appelle pas NVIDIA : on passe au filet.
# - noter_succes() : un appel a réussi, le repos est effacé.
# Aucune fonction ne lève d'erreur : si le marqueur est illisible ou
# impossible à écrire, le module répond « pas de repos » et la
# conversation continue.

import json
import os
import sys
import time
from pathlib import Path


def _chemin_marqueur():
    if getattr(sys, "frozen", False):
        dossier = Path(sys.executable).resolve().parent
    else:
        dossier = Path(__file__).resolve().parent
    return dossier / "nvidia_repos.json"


def _lire_marqueur():
    try:
        with open(_chemin_marqueur(), "r", encoding="utf-8") as f:
            donnees = json.load(f)
        if isinstance(donnees, dict):
            return donnees
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        pass
    return {}


def repos_restant():
    """Secondes de repos restantes (0 si le tuyau est disponible)."""
    donnees = _lire_marqueur()
    try:
        jusqu_a = float(donnees.get("jusqu_a", 0))
    except (TypeError, ValueError):
        return 0.0
    restant = jusqu_a - time.time()
    return restant if restant > 0 else 0.0


def noter_429(delai_serveur=None):
    """Inscrit le repos après un 429 et renvoie la pause choisie,
    en secondes. La pause grandit à chaque 429 consécutif."""
    donnees = _lire_marqueur()
    try:
        serie = int(donnees.get("serie", 0))
    except (TypeError, ValueError):
        serie = 0
    # Si le repos précédent est déjà écoulé, la série repart à zéro.
    if repos_restant() <= 0:
        serie = 0
    serie += 1

    if delai_serveur is not None and delai_serveur > 0:
        pause = float(delai_serveur)
    else:
        pause = float(min(60 * (2 ** (serie - 1)), 300))

    try:
        with open(_chemin_marqueur(), "w", encoding="utf-8") as f:
            json.dump(
                {"jusqu_a": time.time() + pause, "serie": serie},
                f,
                ensure_ascii=False,
            )
    except OSError:
        pass
    return pause


def noter_succes():
    """Un appel NVIDIA a réussi : le repos est effacé."""
    try:
        chemin = _chemin_marqueur()
        if chemin.exists():
            chemin.unlink()
    except OSError:
        pass
