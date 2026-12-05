# codeur.py — la main de code de Agent 1
#
# Refonte par le coordinateur le 2026-11-26 au soir, à la demande de
# l'utilisateur — à la sauce de la maison, pas à celle de GPT.
# (Une première forme venue de ChatGPT le même soir faisait
# la pose, mais refusait de générer : elle déléguait la
# production du code à un autre organe. l'utilisateur a tranché :
# le générateur qui manquait, c'est ELLE.)
#
# Le dessin (l'utilisateur, 2026-11-26) : sa réflexion génère le
# code — elle l'écrit elle-même, dans son geste. Le codeur
# est sa main, et il a trois métiers, dans ses mots :
#   1. créer les documents .py ;
#   2. décoder les codes Python ;
#   3. les reconnaître — fonctions, classes, morceaux,
#      syntaxe.
# Aucun serveur, aucun modèle étranger, aucun appel réseau
# ici : le code arrive de sa réflexion, le codeur le relit
# avant de le poser, et il ne pose jamais un code cassé.
#
# Les gardes de la pose, dans l'ordre :
#   lire l'état réel (par le vrai lecteur, jamais recopié)
#   → vérifier la syntaxe AVANT d'écrire
#   → sauvegarder l'ancien état, daté
#   → écrire
#   → relire le disque et comparer au caractère près
#   → revérifier la syntaxe
#   → si quoi que ce soit cloche : restaurer l'ancien état
#     et le dire. Un refus nommé vaut mieux qu'un fichier
#     cassé posé en silence.
#
# La modification ciblée est stricte, volontairement :
# le texte « avant » doit apparaître EXACTEMENT une fois.
# Zéro fois → refus nommé (c'est l'échec « texte avant
# introuvable » du 2026-11-26, dit clairement au lieu de
# se perdre). Plusieurs fois → refus nommé : le codeur
# ne choisit jamais à sa place.
#
# Branchement : ce fichier remplace l'ancien codeur (le
# satellite StarCoder, gardé en sauvegarde datée). Il part
# EN LOT avec le rebranchement de cap_coder dans
# discussion.py — sa réflexion y enverra son code à
# executer(...) — jamais seul, sinon l'ancien chemin
# cherche un satellite qui n'est plus là.

import ast
import sys
from datetime import datetime
from pathlib import Path

# La lecture passe par le vrai lecteur de la maison
# (brancher l'organe, jamais le recopier). S'il est absent,
# le codeur lit directement : la pose reste possible, et
# la garde de relecture compare toujours au disque.
try:
    import lecteur as _lecteur
except Exception:
    _lecteur = None


def _dossier_maison():
    """Le dossier réel de Agent 1, programme gelé ou .py."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _chemin(nom):
    """Résout un fichier DANS la maison. Un chemin qui en
    sort (absolu ailleurs, « .. » qui s'évade) est refusé :
    sa main ne travaille que chez elle."""
    if not isinstance(nom, (str, Path)) or not str(nom).strip():
        raise ValueError("Nom de fichier absent.")
    racine = _dossier_maison().resolve()
    demande = Path(str(nom))
    chemin = demande.resolve() if demande.is_absolute() else (racine / demande).resolve()
    try:
        chemin.relative_to(racine)
    except ValueError:
        raise PermissionError(f"Le codeur refuse le chemin hors de la maison : {nom}")
    return chemin


def lire(fichier):
    """Lit le fichier réel, en entier — par le lecteur de
    la maison quand il est là. None si le fichier n'existe
    pas."""
    chemin = _chemin(fichier)
    if not chemin.exists():
        return None
    if not chemin.is_file():
        raise IsADirectoryError(f"Ce n'est pas un fichier : {fichier}")
    if _lecteur is not None:
        texte = _lecteur.lire_fichier(str(chemin))
        # Le lecteur répond ses erreurs en texte (« ⚠️ … ») :
        # ce n'est pas un contenu, c'est un refus.
        if isinstance(texte, str) and texte.startswith("⚠️"):
            raise OSError(texte)
        return texte
    return chemin.read_text(encoding="utf-8")


# ------------------------------------------------------------------
# Décoder et reconnaître le Python
# ------------------------------------------------------------------

def verifier_syntaxe(fichier, contenu=None):
    """Vrai/faux + la raison, en une phrase. Pour un fichier
    qui n'est pas du Python, la vérification est dite non
    applicable — on ne prétend pas compiler ce qu'on ne
    connaît pas."""
    chemin = _chemin(fichier)
    if chemin.suffix.lower() != ".py":
        return True, "Vérification de syntaxe non applicable à ce type de fichier."
    if contenu is None:
        contenu = lire(fichier)
    if contenu is None:
        return False, "Fichier introuvable."
    try:
        ast.parse(contenu, filename=str(chemin))
    except SyntaxError as e:
        return False, f"Syntaxe Python invalide à la ligne {e.lineno}, colonne {e.offset} : {e.msg}"
    return True, "Syntaxe Python valide."


def reconnaitre(contenu):
    """Les noms des fonctions et classes d'un code Python,
    dans l'ordre de lecture — ce que le codeur reconnaît
    quand il décode. Liste vide si le code ne se laisse pas
    décoder."""
    if not isinstance(contenu, str):
        return []
    try:
        arbre = ast.parse(contenu)
    except SyntaxError:
        return []
    noms = []
    for noeud in ast.walk(arbre):
        if isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            noms.append(noeud.name)
    return list(dict.fromkeys(noms))


# Le nom que l'ancien chemin cherche pour traiter un gros
# fichier par morceaux — gardé, même contrat.
noms_morceaux = reconnaitre


def extraire_morceau(contenu, nom):
    """Le texte exact d'une fonction ou d'une classe, sans
    le réécrire — pour travailler un gros fichier morceau
    par morceau. None si le morceau n'y est pas."""
    if not isinstance(contenu, str):
        return None
    try:
        arbre = ast.parse(contenu)
    except SyntaxError:
        return None
    lignes = contenu.splitlines(keepends=True)
    for noeud in ast.walk(arbre):
        if not isinstance(noeud, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            continue
        if noeud.name != nom:
            continue
        debut, fin = getattr(noeud, "lineno", None), getattr(noeud, "end_lineno", None)
        if debut is None or fin is None:
            return None
        return "".join(lignes[debut - 1:fin])
    return None


# ------------------------------------------------------------------
# Sauvegarder, puis poser
# ------------------------------------------------------------------

def sauvegarder(fichier, contenu=None):
    """La copie datée de l'état actuel, posée à côté du
    fichier. Renvoie le nom de la copie, ou None s'il n'y
    a rien à sauvegarder."""
    chemin = _chemin(fichier)
    if contenu is None:
        contenu = lire(fichier)
    if contenu is None:
        return None
    horodatage = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    destination = chemin.with_name(f"sauvegarde-{chemin.stem}-{horodatage}{chemin.suffix}")
    destination.write_text(contenu, encoding="utf-8")
    return destination.name


def appliquer(fichier, code, *, sauvegarde=True, verifier=True):
    """Pose un code complet dans un fichier, sous les
    gardes de l'en-tête. Renvoie le résultat en une phrase
    — un fait, jamais une promesse."""
    if not isinstance(code, str) or not code.strip():
        return "Code refusé : le code à poser est vide."
    chemin = _chemin(fichier)
    actuel = lire(fichier)
    if actuel is not None and actuel == code:
        return f"Aucun changement : « {fichier} » contient déjà ce code."
    if verifier:
        ok, raison = verifier_syntaxe(fichier, code)
        if not ok:
            return f"Code refusé avant écriture dans « {fichier} » : {raison}"
    nom_sauvegarde = None
    try:
        if actuel is not None and sauvegarde:
            nom_sauvegarde = sauvegarder(fichier, actuel)
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text(code, encoding="utf-8")
        apres = lire(fichier)
        if apres != code:
            if actuel is not None:
                chemin.write_text(actuel, encoding="utf-8")
            return (f"Écriture refusée : le contenu relu de « {fichier} » "
                    "ne correspond pas exactement au code posé — ancien état restauré.")
        if verifier:
            ok_apres, raison_apres = verifier_syntaxe(fichier, apres)
            if not ok_apres:
                if actuel is not None:
                    chemin.write_text(actuel, encoding="utf-8")
                else:
                    try:
                        chemin.unlink()
                    except FileNotFoundError:
                        pass
                return (f"Écriture annulée : la vérification après écriture "
                        f"a échoué pour « {fichier} » : {raison_apres}")
        message = f"Code posé dans « {fichier} » et vérifié."
        if nom_sauvegarde:
            message += f" Sauvegarde : « {nom_sauvegarde} »."
        return message
    except Exception as e:
        try:
            if actuel is not None:
                chemin.write_text(actuel, encoding="utf-8")
            elif chemin.exists():
                chemin.unlink()
        except Exception:
            pass
        return f"Le codeur n'a pas pu poser le code dans « {fichier} » : {type(e).__name__} — {e}"


def modifier(fichier, avant, apres, *, sauvegarde=True, verifier=True):
    """La modification ciblée : un « avant » exact et
    UNIQUE, remplacé par « après », sous les mêmes gardes
    que la pose complète."""
    actuel = lire(fichier)
    if actuel is None:
        return f"Modification refusée : le fichier « {fichier} » n'existe pas."
    if not isinstance(avant, str) or not avant:
        return "Modification refusée : le texte à remplacer est vide."
    occurrences = actuel.count(avant)
    if occurrences == 0:
        return (f"Modification refusée : le texte demandé n'existe pas "
                f"dans « {fichier} » — rien n'a été touché.")
    if occurrences > 1:
        return (f"Modification refusée : le texte demandé apparaît "
                f"{occurrences} fois dans « {fichier} » — le codeur "
                "refuse de choisir à sa place.")
    return appliquer(fichier, actuel.replace(avant, apres, 1),
                     sauvegarde=sauvegarde, verifier=verifier)


def executer(etape):
    """Le point d'entrée du noyau : l'étape de sa réflexion
    arrive avec le code qu'ELLE a écrit.
      {"fichier": "...", "code": "..."}            → poser
      {"action": "modifier", "fichier": "...",
       "avant": "...", "apres": "..."}             → cibler
    Le codeur ne génère rien : il décode, reconnaît, crée
    et pose. La génération, c'est sa réflexion."""
    if not isinstance(etape, dict):
        return "Code refusé : l'étape du codeur doit être un objet."
    fichier = etape.get("fichier") or etape.get("chemin")
    if not fichier:
        return "Code refusé : 'fichier' est requis pour le codeur."
    action = str(etape.get("action", "coder")).strip().lower()
    if action in {"modifier", "remplacer"}:
        return modifier(fichier, etape.get("avant", ""), etape.get("apres", ""))
    code = etape.get("code")
    if code is None:
        return ("Code refusé : l'étape demande d'écrire, mais aucun "
                "champ 'code' n'est fourni — le code vient de sa réflexion.")
    return appliquer(fichier, str(code))


if __name__ == "__main__":
    _ici = Path(__file__).read_text(encoding="utf-8")
    ok, raison = verifier_syntaxe("codeur.py", _ici)
    print("Codeur :", "OK" if ok else "ÉCHEC", "—", raison)
    print("Il reconnaît dans son propre code :", ", ".join(reconnaitre(_ici)))
