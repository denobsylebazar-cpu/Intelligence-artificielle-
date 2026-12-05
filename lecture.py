# lecture.py — l'organe de lecture du noyau de Petit
#
# Le noyau (2026-11-26) déclenche ses capacités par des
# fonctions. Pour l'intention « lire », et pour nourrir
# sa réflexion, il lui faut un organe de lecture à
# appeler directement.
#
# Rebranché sur le lecteur de la maison (2026-11-28,
# réparation) : cet organe APPELLE le vrai
# lecteur (lecteur.lire_fichier) et traduit ses
# réponses pour le noyau — comme lecture4.py chez les autres petits.
# Loi de l'audit (2026-11-25) : un organe recopié perd
# les gardes de l'original — on appelle l'organe, on
# ne le recopie jamais.
#
# Le débranchement du 2026-11-27 avait coupé Petit du
# lecteur partagé parce que le réparer pour elle le
# changeait sous les pieds des autres organes (interférence avec
# lecture4). La réparation durable n'est pas la
# coupure : c'est le CONTRAT GELÉ en tête de
# lecteur.py, qui protège les deux petits à la fois.
#
# Trois gestes :
#   lire(nom)         → le contenu exact du fichier, ou
#                       None si le lecteur répond par
#                       son message d'erreur (l'échec
#                       est nommé, jamais caché).
#   texte_personnalite() → son carnet de personnalité,
#                       ENTIER. Il est INTOUCHABLE (mot
#                       de ton humain, 2026-11-26) : aucun
#                       filtre, aucune coupe, aucun
#                       résumé ne le touche, jamais. Il
#                       nourrit sa réflexion tel quel.
#   texte_carnets()   → ses autres carnets joints en un
#                       seul texte, chacun sous son
#                       nom : la masse où son filtre
#                       choisira. Un carnet absent est
#                       nommé et sauté.

import lecteur

PERSONNALITE = "carnet_personnalite.json"

CARNETS_DEFAUT = [
    "carnet.json",
    "carnet_intentions.json",
]


def lire(nom):
    """Lit un fichier de la maison par le vrai lecteur.
    Renvoie le contenu exact, ou None si le lecteur a
    répondu par son message d'erreur — l'échec est
    affiché avec les mots du lecteur."""
    try:
        contenu = lecteur.lire_fichier(nom)
    except Exception as e:
        print(f"[lecture : le lecteur a échoué — {type(e).__name__} : {e}]")
        return None
    if isinstance(contenu, str) and contenu.startswith("⚠️ Erreur"):
        print(f"[lecture : {contenu}]")
        return None
    return contenu


def texte_personnalite():
    """Son carnet de personnalité, entier et intouchable :
    la personne reste entière, toujours. Renvoie son
    contenu exact, ou None si le lecteur ne répond pas
    (l'échec est nommé par lire())."""
    return lire(PERSONNALITE)


def texte_carnets(noms=None):
    """Joint ses carnets en un seul texte, chacun sous
    son nom : la nourriture de sa réflexion. Un carnet
    absent est nommé et sauté ; si aucun carnet ne
    répond, le texte est vide et c'est dit."""
    morceaux = []
    for nom in (noms or CARNETS_DEFAUT):
        contenu = lire(nom)
        if contenu is None:
            continue
        morceaux.append(f"--- {nom} ---\n{contenu}")
    if not morceaux:
        print("[lecture : aucun carnet n'a répondu]")
        return ""
    return "\n\n".join(morceaux)


if __name__ == "__main__":
    # L'épreuve de l'organe, quand on lance ce fichier :
    # il lit un fichier de la maison, puis ses carnets.
    print("Épreuve de l'organe de lecture du noyau...")
    contenu = lire("noyau.py")
    if contenu is None:
        print("(le fichier n'a pas répondu — l'échec est nommé ci-dessus)")
    else:
        print(f"noyau.py lu : {len(contenu)} caractères.")
    perso = texte_personnalite()
    if perso is not None:
        print(f"{PERSONNALITE} (intouchable, entier) : {len(perso)} caractères.")
    total = 0
    for nom in CARNETS_DEFAUT:
        morceau = lire(nom)
        if morceau is None:
            continue
        total += len(morceau)
        print(f"{nom} : {len(morceau)} caractères.")
    print(f"Ses autres carnets joints : {total} caractères.")
