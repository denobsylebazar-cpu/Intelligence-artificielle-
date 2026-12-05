import os
import datetime

def modifier(fichier, avant, apres):
    """
    Organe d'écriture gardée du noyau.
    Modifie un fichier de la maison en respectant 5 gardes stricts,
    avec une traçabilité complète et un signalement en cas d'échec du journal.
    """
    import sys
    from pathlib import Path
    if getattr(sys, "frozen", False):
        dossier_base = Path(sys.executable).resolve().parent
    else:
        dossier_base = Path(__file__).resolve().parent
    dossier_base = str(dossier_base)

    # GARDE 1 : Le fichier doit être dans le dossier de la maison, sinon refus.
    nom_securise = os.path.basename(fichier)
    chemin_complet = os.path.join(dossier_base, nom_securise)

    if not os.path.abspath(chemin_complet).startswith(os.path.abspath(dossier_base)):
        return "🛡️ Échec : Le fichier est hors du dossier de la maison. Refusé, fichier intact."

    if not os.path.exists(chemin_complet):
        return f"🛡️ Échec : Le fichier '{nom_securise}' n'existe pas. Fichier intact."

    try:
        with open(chemin_complet, "r", encoding="utf-8") as f:
            contenu = f.read()
    except Exception as e:
        return f"🛡️ Échec de lecture : {e}. Fichier intact."

    # GARDE 2 & 3 : Le morceau 'avant' doit se trouver EXACTEMENT une fois (zéro ou deux+ : refus)
    occurrences = contenu.count(avant)
    if occurrences == 0:
        return f"🛡️ Échec : Le texte 'avant' est introuvable (0 occurrence). Aucun changement, fichier intact."
    if occurrences > 1:
        return f"🛡️ Échec : Le texte 'avant' apparaît {occurrences} fois (ambiguïté). Aucun changement, fichier intact."

    # GARDE 4 : Avant d'écrire, copie de sauvegarde datée
    date_maintenant = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    date_suffixe = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    nom_backup = f"{nom_securise}.backup_{date_suffixe}"
    chemin_backup = os.path.join(dossier_base, nom_backup)

    try:
        with open(chemin_backup, "w", encoding="utf-8") as f_backup:
            f_backup.write(contenu)
    except Exception as e:
        return f"🛡️ Échec de la sauvegarde datée : {e}. Modification annulée, fichier intact."

    # Application de la modification unique
    nouveau_contenu = contenu.replace(avant, apres, 1)

    try:
        with open(chemin_complet, "w", encoding="utf-8") as f:
            f.write(nouveau_contenu)
    except Exception as e:
        return f"🛡️ Échec de l'écriture : {e}. Écriture échouée — restaure le backup '{nom_backup}' pour retrouver le fichier intact."

    # GARDE 5 : Inscription de la trace complète du changement dans le journal
    chemin_journal = os.path.join(dossier_base, "journal_modifications.txt")
    ligne_trace = f"[{date_maintenant}] Fichier: {nom_securise} | Backup: {nom_backup} | Avant: {repr(avant)} -> Après: {repr(apres)}\n"

    try:
        with open(chemin_journal, "a", encoding="utf-8") as f_journal:
            f_journal.write(ligne_trace)
    except Exception as e:
        return f"⚠️ Attention : Le fichier a été modifié et sauvegardé, mais l'écriture dans le journal a échoué ({e})."

    return f"✨ Succès : Le fichier '{nom_securise}' a été modifié, sauvegardé sous '{nom_backup}' et tracé dans le journal."
