# arret_urgence.py — l'arrêt d'urgence de la maison.
# Un petit drapeau dans un fichier (arret_urgence.json), que tout le
# monde peut lire : la fenêtre, les discussions, le filtrage.
# - poser_arret() : l'arrêt est mis. Tant qu'il est là, plus rien ne
#   part : aucun appel au cerveau, aucun organe, aucun dépôt.
# - arret_actif() : True si l'arrêt est mis.
# - moment_arret() : le moment où l'arrêt en cours a été posé.
# - lever_arret() : l'arrêt est retiré (ton humain reprend la main).
# Lancé directement (double-clic ou « Run »), ce fichier POSE l'arrêt :
# c'est le bouton d'urgence de ton humain, disponible même si la fenêtre
# est gelée — c'est un autre programme, il répond toujours.
# Règle (2026-11-25) : un arrêt ne survit pas à un relancement — au
# démarrage, la console et la fenêtre lèvent un drapeau resté posé,
# en l'affichant. L'arrêt sert au moment où il est posé.
# Aucune fonction ne lève d'erreur.

import json
import sys
from datetime import datetime
from pathlib import Path


def _chemin():
    if getattr(sys, "frozen", False):
        dossier = Path(sys.executable).resolve().parent
    else:
        dossier = Path(__file__).resolve().parent
    return dossier / "arret_urgence.json"


def poser_arret():
    try:
        _chemin().write_text(
            json.dumps(
                {"actif": True, "quand": datetime.now().strftime("%Y-%m-%d %H:%M:%S")},
                ensure_ascii=False, indent=2,
            ),
            encoding="utf-8",
        )
    except OSError:
        pass


def arret_actif():
    try:
        donnees = json.loads(_chemin().read_text(encoding="utf-8"))
        return isinstance(donnees, dict) and donnees.get("actif") is True
    except (OSError, ValueError):
        return False


def moment_arret():
    """Le moment où l'arrêt en cours a été posé (texte), ou None."""
    try:
        donnees = json.loads(_chemin().read_text(encoding="utf-8"))
        if isinstance(donnees, dict) and donnees.get("actif") is True:
            return donnees.get("quand")
    except (OSError, ValueError):
        pass
    return None


def lever_arret():
    try:
        chemin = _chemin()
        if chemin.exists():
            chemin.unlink()
    except OSError:
        pass


if __name__ == "__main__":
    poser_arret()
    try:
        import tkinter
        from tkinter import messagebox

        racine = tkinter.Tk()
        racine.withdraw()
        messagebox.showinfo(
            "Arrêt d'urgence",
            "⏹ ARRÊT D'URGENCE POSÉ — la maison s'arrête dès l'étape en cours terminée.",
            parent=racine,
        )
        racine.destroy()
    except Exception:
        print("⏹ ARRÊT D'URGENCE POSÉ — la maison s'arrête dès l'étape en cours terminée.")
