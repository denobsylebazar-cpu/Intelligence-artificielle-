import os
import datetime
import sys
from pathlib import Path

def creer_fichier(chemin_relatif, contenu_initial=""):
    """
    Organe de création sécurisé du noyau (La Page Blanche).
    Corrigé selon les exigences du noyau :
    - Frontière de dossier stricte avec os.sep contre le piège du préfixe.
    - Signalement honnête si l'écriture dans le journal échoue.
    """
    if getattr(sys, "frozen", False):
        dossier_base = str(Path(sys.executable).resolve().parent)
    else:
        dossier_base = str(Path(__file__).resolve().parent)

    # Résolution absolue du chemin demandé
    chemin_complet = os.path.abspath(os.path.join(dossier_base, chemin_relatif))

    # RETOUCHE 1 : Frontière de dossier stricte (évite le piège des noms similaires comme maison / étincelle2)
    dossier_base_avec_sep = os.path.abspath(dossier_base) + os.sep
    if not chemin_complet.startswith(dossier_base_avec_sep):
        return "🛡️ Échec : Tentative de création hors de la maison (frontière violée). Refusé."

    # Garde : Refus d'écraser un fichier existant par erreur
    if os.path.exists(chemin_complet):
        return f"🛡️ Échec : Le fichier '{chemin_relatif}' existe déjà. Utilisez l'écrivain pour le modifier."

    # Gestion du dossier parent au besoin
    dossier_parent = os.path.dirname(chemin_complet)
    if dossier_parent and not os.path.exists(dossier_parent):
        try:
            os.makedirs(dossier_parent)
        except Exception as e:
            return f"🛡️ Échec de la création du dossier parent : {e}"

    # Création et écriture du nouveau fichier
    try:
        with open(chemin_complet, "w", encoding="utf-8") as f:
            f.write(contenu_initial)
    except Exception as e:
        return f"🛡️ Échec de la création du fichier : {e}"

    # RETOUCHE 2 : L'échec du journal ne doit pas être silencieux
    date_maintenant = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    chemin_journal = os.path.join(dossier_base, "journal_modifications.txt")
    ligne_trace = f"[{date_maintenant}] CRÉATION | Fichier: {chemin_relatif}\n"

    try:
        with open(chemin_journal, "a", encoding="utf-8") as f_journal:
            f_journal.write(ligne_trace)
    except Exception as e:
        return f"⚠️ Attention : Le fichier '{chemin_relatif}' a bien été créé, mais l'écriture dans le journal a échoué ({e})."

    return f"✨ Succès : Le nouveau fichier '{chemin_relatif}' a été créé dans la maison et tracé."
