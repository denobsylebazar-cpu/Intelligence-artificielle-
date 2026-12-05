# lecteur.py — le lecteur du petit
#
# CONTRAT : lire_fichier(nom, tranche=None) renvoie le
# contenu ENTIER et exact du fichier, ou un message
# commençant par « ⚠️ Erreur ». Le paramètre tranche
# (entier >= 1) renvoie une tranche de 20 000 caractères
# avec son en-tête de continuation. Le lecteur ne lit
# que les fichiers du dossier où il vit, par leur nom.
#
import os

def lire_fichier(nom, tranche=None):
    """
    Ouvre le fichier de code de la maison portant ce nom exact.
    Si tranche est donné (entier >= 1), renvoie seulement cette tranche
    de 20 000 caractères avec son en-tête de continuation.
    Sinon, renvoie le texte entier, exact.
    """
    import sys
    from pathlib import Path
    if getattr(sys, "frozen", False):
        dossier_base = str(Path(sys.executable).resolve().parent)
    else:
        dossier_base = str(Path(__file__).resolve().parent)

    # Garde 1 — nom vide ou absent
    if not nom or not nom.strip():
        return "⚠️ Erreur : nom de fichier vide."

    nom_securise = os.path.basename(nom.strip())
    if not nom_securise:
        return "⚠️ Erreur : nom de fichier invalide."

    chemin_complet = os.path.join(dossier_base, nom_securise)

    # Garde 2 — doit être un fichier, pas un dossier
    if not os.path.isfile(chemin_complet):
        return f"⚠️ Erreur : '{nom}' est introuvable ou n'est pas un fichier."

    # Garde 3 — résolution exacte : le nom demandé désigne
    # exactement le fichier de ce nom dans la maison.
    # Pas de substitution, pas de nom de famille, pas d'approximation.
    # (basename + isfile garantit déjà ce comportement)

    with open(chemin_complet, "r", encoding="utf-8") as f:
        contenu = f.read()

    if tranche is None:
        return contenu

    TAILLE_TRANCHE = 20000
    total = len(contenu)
    nombre_tranches = max(1, (total + TAILLE_TRANCHE - 1) // TAILLE_TRANCHE)
    numero = max(1, int(tranche))
    if numero > nombre_tranches:
        return f"[Lecture par tranches : fichier {nom_securise}; tranche {numero}/{nombre_tranches}; caractères 0-0 sur {total}; suite disponible : non.]\n"
    debut = (numero - 1) * TAILLE_TRANCHE
    fin = min(debut + TAILLE_TRANCHE, total)
    extrait = contenu[debut:fin]
    suite = "oui" if numero < nombre_tranches else "non"
    entete = (f"[Lecture par tranches : fichier {nom_securise}; "
              f"tranche {numero}/{nombre_tranches}; caractères "
              f"{debut}-{fin} sur {total}; suite disponible : {suite}.]\n")
    return entete + extrait

if __name__ == "__main__":
    # Test simple de lecture
    # print(lire_fichier("discussion3.py"))
    print("Lecteur de fichier simple prêt.")
