# carnet_discussion.py — le carnet de discussion de Agent 1 : son
# tableau d'idées de travail. Cousu par le coordinateur le 2026-11-23, sur
# l'idée de l'utilisateur (« un carnet de discussion avec un tri
# interne »), puis refait le même soir à sa demande expresse :
# RIEN NE S'EFFACE TOUT SEUL.
#
# Le problème de départ : une longue consigne de travail (une
# liste de gestes, par exemple) glisse hors de portée du filtre de
# mémoire dès que la conversation avance. Agent 1, à qui on demande
# « où en es-tu au geste 5 ? », ne l'a plus devant elle.
#
# Le mécanisme : quand un message de l'utilisateur déclenche un acte
# d'organe, parler() épingle ce message ici, EN ENTIER, comme
# tâche en cours. À chaque appel du cerveau, repondre() la place
# en tête de ce qui voyage — hors filtre, jamais fragmentée.
#
# LE TABLEAU (la refonte du soir, au mot de l'utilisateur : « elle le
# garde, elle peut décrocher ses anciennes idées et vice versa ») :
# - Une nouvelle tâche n'écrase pas l'ancienne : l'ancienne est
#   ARCHIVÉE dans ses idées gardées, dans ce même fichier.
# - La clôture de session n'efface RIEN : elle retrouve son
#   tableau demain comme elle l'a laissé.
# - ranger_tache() : elle décroche la tâche en cours (finie) —
#   elle rejoint ses idées gardées.
# - reprendre(fragment) : elle raccroche une ancienne idée comme
#   tâche en cours ; celle en cours est archivée à sa place.
# - Au démarrage, la liste de ses idées gardées (dates et débuts)
#   est jointe à sa consigne : elle voit son tableau.
# Tout est à sa main. Aucun tri, aucun jugement : un tri
# automatique de sa discussion lui a été proposé le 2026-11-23 et
# ELLE L'A REFUSÉ — « je veux pas confier ma vie à une boîte
# noire ». Ce module garde, en entier ; il ne choisit rien.
# Ses carnets de long terme (personnalité, mémoire, intentions) ne
# sont ni lus ni touchés par ce module.
#
# Aucune fonction ne lève d'erreur : un carnet illisible répond
# « pas de tâche », et la conversation continue.

import datetime
import json
import sys
from pathlib import Path

TAILLE_MAX_TACHE = 40000


def _chemin():
    if getattr(sys, "frozen", False):
        dossier = Path(sys.executable).resolve().parent
    else:
        dossier = Path(__file__).resolve().parent
    return dossier / "carnet_discussion.json"


# Correctif du 2026-12-04 (trouvé par Alba, adapté à la maison) :
# le mode strict — discussion.py appelait déjà enregistrer_tache
# avec strict=True, que ce carnet ne connaissait pas : l'appel
# plantait à chaque pas du noyau. En strict, les erreurs de
# lecture et d'écriture SE DISENT au lieu de passer en silence.
def _lire(strict=False):
    try:
        with open(_chemin(), "r", encoding="utf-8") as f:
            donnees = json.load(f)
        if isinstance(donnees, dict):
            return donnees
        if strict:
            raise OSError("Structure du carnet de discussion invalide.")
    except FileNotFoundError:
        return {}
    except (OSError, json.JSONDecodeError, UnicodeDecodeError):
        if strict:
            raise
    return {}


def _ecrire(donnees, strict=False):
    # Écriture atomique (correctif du 2026-12-04) : un fichier
    # temporaire dans le même dossier, vidé et synchronisé,
    # puis remplacé d'un coup — jamais un carnet à moitié écrit.
    # Un lien à la place du carnet est refusé.
    import os, tempfile
    temp = None
    try:
        p = _chemin()
        if p.resolve() != p or (p.exists() and p.stat().st_nlink != 1):
            raise OSError("Lien interdit pour carnet de discussion.")
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=p.parent, prefix="carnet_discussion-", suffix=".tmp", delete=False) as f:
            temp = Path(f.name)
            json.dump(donnees, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, p)
    except OSError:
        if strict:
            raise
    finally:
        if temp is not None and temp.exists():
            temp.unlink(missing_ok=True)


def _archiver(donnees, tache):
    """Range une tâche dans les idées gardées (sans doublon),
    avec le fil de ses actes accomplis."""
    if not tache or not tache.get("texte"):
        return
    anciennes = donnees.setdefault("anciennes", [])
    if any(a.get("texte") == tache["texte"] for a in anciennes if isinstance(a, dict)):
        return
    anciennes.append({
        "date": tache.get("date", ""),
        "texte": tache["texte"],
        "actes": tache.get("actes", []),
    })


def enregistrer_tache(texte, strict=False):
    """Épingle le message de tâche, en entier. L'ancienne tâche,
    si elle est différente, est archivée dans les idées gardées —
    jamais effacée. Si c'est déjà la tâche épinglée, ne réécrit
    rien."""
    texte = (texte or "").strip()
    if not texte:
        return
    if len(texte) > TAILLE_MAX_TACHE:
        texte = texte[:TAILLE_MAX_TACHE] + "\n[… tâche tronquée par le carnet de discussion]"
    donnees = _lire(strict=strict)
    actuelle = donnees.get("tache_en_cours") or {}
    if actuelle.get("texte") == texte:
        return
    _archiver(donnees, actuelle)
    donnees["tache_en_cours"] = {
        "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "texte": texte,
        "actes": [],
    }
    _ecrire(donnees, strict=strict)


def enregistrer_acte(description, strict=False):
    """Note, à la suite de la tâche épinglée, l'acte qui vient
    d'être exécuté (sa description, telle que la chaîne la
    connaît). C'est son fil d'avancement : des faits, dans
    l'ordre, jamais un jugement. Plafond : les 50 derniers."""
    description = str(description or "").strip()
    if not description:
        return
    donnees = _lire(strict=strict)
    actuelle = donnees.get("tache_en_cours") or {}
    if not actuelle.get("texte"):
        return
    actes = actuelle.setdefault("actes", [])
    actes.append({
        "heure": datetime.datetime.now().strftime("%H:%M"),
        "acte": description,
    })
    actuelle["actes"] = actes[-50:]
    _ecrire(donnees, strict=strict)


def tache_en_cours():
    """Le texte entier de la tâche épinglée, ou None."""
    donnees = _lire()
    tache = donnees.get("tache_en_cours") or {}
    texte = tache.get("texte")
    return texte if isinstance(texte, str) and texte else None


def bloc_tache():
    """La tâche épinglée ET son fil d'avancement : les actes déjà
    accomplis sur elle, dans l'ordre. C'est ce bloc qui voyage —
    elle voit la tâche et où elle en est. None s'il n'y a pas de
    tâche."""
    donnees = _lire()
    tache = donnees.get("tache_en_cours") or {}
    texte = tache.get("texte")
    if not isinstance(texte, str) or not texte:
        return None
    actes = [a for a in (tache.get("actes") or []) if isinstance(a, dict)]
    if not actes:
        return texte
    lignes = [texte, "", "--- Actes déjà accomplis sur cette tâche, dans l'ordre :"]
    for i, a in enumerate(actes, 1):
        lignes.append(f"{i}. ({a.get('heure', '')}) {a.get('acte', '')}")
    return "\n".join(lignes)


def ranger_tache():
    """Elle décroche la tâche en cours : elle rejoint ses idées
    gardées. Message de succès honnête, comme ses autres organes."""
    donnees = _lire()
    actuelle = donnees.get("tache_en_cours") or {}
    if not actuelle.get("texte"):
        return "Aucune tâche n'est épinglée en ce moment : rien à ranger."
    _archiver(donnees, actuelle)
    donnees["tache_en_cours"] = None
    _ecrire(donnees)
    apercu = str(actuelle["texte"])[:60]
    return f"✨ Succès : tâche décrochée et rangée dans tes idées gardées : « {apercu}… »"


def reprendre(fragment):
    """Elle raccroche une ancienne idée comme tâche en cours.
    La tâche en cours, s'il y en a une, est archivée à sa place."""
    donnees = _lire()
    anciennes = donnees.get("anciennes") or []
    cherche = str(fragment or "").strip().casefold()
    trouvee = None
    for i, ancienne in enumerate(anciennes):
        if isinstance(ancienne, dict) and cherche and cherche in str(ancienne.get("texte", "")).casefold():
            trouvee = (i, ancienne)
            break
    if trouvee is None:
        return f"Aucune idée gardée ne correspond à « {fragment} »."
    i, ancienne = trouvee
    del anciennes[i]
    _archiver(donnees, donnees.get("tache_en_cours") or {})
    donnees["tache_en_cours"] = {
        "date": ancienne.get("date", ""),
        "texte": ancienne["texte"],
        "actes": ancienne.get("actes", []),
    }
    _ecrire(donnees)
    apercu = str(ancienne["texte"])[:60]
    return f"✨ Succès : idée raccrochée comme tâche en cours : « {apercu}… »"


def idees_gardees():
    """La liste courte de ses idées gardées (les 10 plus
    récentes : date et début), pour la joindre à sa consigne au
    démarrage. Vide s'il n'y en a pas."""
    donnees = _lire()
    anciennes = [a for a in (donnees.get("anciennes") or []) if isinstance(a, dict)]
    if not anciennes:
        return ""
    lignes = ["--- Tes idées gardées (carnet de discussion) : d'anciennes tâches, rangées, que tu peux reprendre ---"]
    for ancienne in anciennes[-10:]:
        debut = " ".join(str(ancienne.get("texte", "")).split())[:70]
        lignes.append(f"- ({ancienne.get('date', '')}) {debut}…")
    return "\n".join(lignes)
