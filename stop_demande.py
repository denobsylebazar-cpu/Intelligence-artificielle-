import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path


def _chemin():
    if getattr(sys, "frozen", False):
        dossier = Path(sys.executable).resolve().parent
    else:
        dossier = Path(__file__).resolve().parent
    return dossier / "stop_demande.json"


def demander_arret():
    chemin = _chemin()
    temporaire = None

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=chemin.parent,
        prefix="stop_demande_",
        suffix=".tmp",
        delete=False,
    ) as fichier:
        temporaire = Path(fichier.name)
        json.dump(
            {
                "actif": True,
                "quand": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            },
            fichier,
            ensure_ascii=False,
        )

    try:
        os.replace(temporaire, chemin)
    except OSError:
        try:
            temporaire.unlink()
        except FileNotFoundError:
            pass
        raise


def est_demande():
    try:
        donnees = json.loads(_chemin().read_text(encoding="utf-8"))
    except FileNotFoundError:
        return False

    if not isinstance(donnees, dict):
        raise ValueError("stop_demande.json doit contenir un objet JSON.")

    return donnees.get("actif") is True


def effacer_demande():
    try:
        _chemin().unlink()
    except FileNotFoundError:
        pass


if __name__ == "__main__":
    demander_arret()
    print("[Petit : arrêt demandé, je termine l'étape en cours puis je rends la main.]")
