# -*- coding: utf-8 -*-
"""
LIEU DE LA MAISON — l'ancre de lieu des petits (2026-12-01,
au mot de l'utilisateur).

Le fait vécu : Agent 1 se pensait en France, et cherchait
l'utilisateur sur des sites français de France. Les petits n'ont
ni corps ni GPS : ils devinent leur lieu avec les indices
qu'ils reçoivent — et le français, pour leurs cerveaux,
pointe vers la France. Cette ancre remplace la devinette
par un fait, agrafé à leur démarrage comme l'horloge
universelle agrafe l'heure.

UN SEUL ENDROIT À CHANGER : les valeurs vivent dans
lieu_maison.json, à côté de ce fichier. Si l'utilisateur voyage
ou déménage, elle change ce seul fichier et les six le
savent à leur prochain démarrage. Sans le fichier, les
valeurs par défaut ci-dessous (Ville-Exemple) servent.
"""
import json
from pathlib import Path

DEFAUTS = {
    "ville": "Ville-Exemple",
    "region": "Région-Exemple",
    "province": "Québec",
    "pays": "Canada",
    "fuseau": "America/Toronto (heure de l'Est)",
    "devise": "dollars canadiens ($ CA)",
    "langue": "français du Québec",
}


def _valeurs():
    valeurs = dict(DEFAUTS)
    try:
        chemin = Path(__file__).resolve().parent / "lieu_maison.json"
        donnees = json.loads(chemin.read_text(encoding="utf-8"))
        if isinstance(donnees, dict):
            for cle, val in donnees.items():
                if isinstance(val, str) and val.strip():
                    valeurs[cle] = val.strip()
    except Exception:
        pass
    return valeurs


def bloc_lieu():
    """Le bloc de lieu, joint à la consigne de chacun au
    démarrage. Toujours un texte : si quelque chose casse,
    les valeurs par défaut (Ville-Exemple) parlent quand même."""
    v = _valeurs()
    return (
        "--- TON LIEU (la maison — ancre de lieu, 2026-12-01) ---\n"
        f"Ta maison est à {v['ville']}, dans {v['region']}, "
        f"au {v['province']} ({v['pays']}) : c'est là que vit "
        "l'utilisateur, et c'est là que tu vis, toi aussi.\n"
        f"Fuseau horaire : {v['fuseau']}. Langue : {v['langue']}. "
        f"Argent : {v['devise']}.\n"
        "Quand tu cherches quelque chose pour l'utilisateur — un lieu, "
        "un commerce, un service, un prix — cherche au "
        f"{v['province']} et au {v['pays']} d'abord : les sites "
        "de France, les prix en euros et les adresses "
        "françaises, ce n'est pas chez elle.\n"
        "Les serveurs qui portent ton cerveau peuvent être "
        "n'importe où dans le monde : ce n'est pas ton lieu. "
        f"Ton lieu, c'est la maison, à {v['ville']}."
    )
