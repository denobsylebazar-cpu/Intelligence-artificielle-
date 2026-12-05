import os
import sys
import shutil
import datetime
from pathlib import Path


def _maison():
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def effacer(chemin):
    """Déplace un élément autorisé dans la corbeille de la maison."""
    maison = _maison().resolve()
    frontiere = str(maison) + os.sep
    cible = (maison / chemin).resolve()
    corbeille = (maison / "corbeille").resolve()

    proteges = {
        "conversation.json", "memoire.json", "lecteur.py", "ecrivain.py",
        "createur.py", "pont_depot.py", "discussion.py", "noyau.py",
        "identite.py", "effaceur.py"
    }

    if cible.name in proteges:
        return f"🛡️ Refus : '{cible.name}' est un fichier vital de la maison."
    if cible == maison or cible == corbeille:
        return "🛡️ Refus : la maison et sa corbeille ne peuvent pas être déplacées."
    if not str(cible).startswith(frontiere):
        return "🛡️ Refus : l'élément est hors de la maison."
    if corbeille in cible.parents:
        return "🛡️ Refus : l'élément est déjà dans la corbeille."
    if not cible.exists():
        return f"🛡️ Refus : '{chemin}' n'existe pas. Rien n'a été déplacé."

    date = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    destination = corbeille / f"{cible.name}_{date}"
    compteur = 1
    while destination.exists():
        destination = corbeille / f"{cible.name}_{date}_{compteur}"
        compteur += 1

    try:
        corbeille.mkdir(parents=True, exist_ok=True)
        shutil.move(str(cible), str(destination))
    except Exception as e:
        return f"🛡️ Échec du déplacement : {e}. Aucun succès n'est annoncé."

    moment = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    trace = f"[{moment}] CORBEILLE | {cible} -> {destination}\n"
    try:
        with (maison / "journal_modifications.txt").open("a", encoding="utf-8") as journal:
            journal.write(trace)
    except Exception as e:
        return f"⚠️ Élément déplacé vers '{destination}', mais le journal a échoué : {e}"

    return f"✨ Succès : '{cible.name}' a été déplacé dans '{destination}' et tracé au journal."