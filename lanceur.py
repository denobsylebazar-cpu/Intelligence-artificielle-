# lanceur.py — la coquille de l'application la Maison
#
# Tout ce qu'il fait, et rien de plus :
#   1. trouver le dossier de la maison (celui de fenetre.py) ;
#   2. vérifier chaque fichier vivant (.py et .json) AVANT de
#      lancer : si un fichier est cassé, restaurer sa sauvegarde
#      datée la plus récente et le dire — le filet de démarrage ;
#   3. noter le réveil : quand l'application s'est ouverte pour
#      la dernière fois, et combien de temps ils ont dormi ;
#   4. ouvrir la fenêtre, chargée depuis les fichiers vivants.
#
# Aucune intelligence ici, aucun organe, aucune consigne :
# le vivant reste dehors, en fichiers, et continue d'évoluer
# sans jamais recompiler l'application.
# Dessin : architecture-application-autocorrection (2026-11-25).

import glob
import importlib.util
import json
import os
import py_compile
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime

NOM_FENETRE = "fenetre.py"
FICHIER_MAISON = "maison.txt"          # chemin de la maison, à côté du lanceur
MARQUEUR_REVEIL = "dernier_reveil.json"  # dans le sous-dossier maison/
JOURNAL = "journal_lanceur.txt"        # la trace du lanceur, dans la maison


def _dossier_base() -> str:
    """Le dossier où vit le lanceur (l'exe compilé, ou ce script)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def trouver_maison() -> str | None:
    """Cherche le dossier de la maison : celui qui contient fenetre.py."""
    base = _dossier_base()
    # 1. Le mot de l'utilisateur : maison.txt à côté du lanceur.
    cfg = os.path.join(base, FICHIER_MAISON)
    if os.path.exists(cfg):
        try:
            chemin = open(cfg, encoding="utf-8").read().strip()
            if chemin and os.path.exists(os.path.join(chemin, NOM_FENETRE)):
                return chemin
        except Exception:
            pass
    # 2. Les endroits habituels, dans l'ordre.
    candidats = [
        base,
        os.path.join(os.path.expanduser("~"), "Documents", "maison"),
        os.path.join(os.path.expanduser("~"), "OneDrive", "Documents", "maison"),
        os.path.join(os.getcwd(), "maison"),
    ]
    for c in candidats:
        if c and os.path.exists(os.path.join(c, NOM_FENETRE)):
            return os.path.abspath(c)
    return None


def _sauvegardes_de(fichier: str) -> list[str]:
    """Les sauvegardes datées d'un fichier, la plus récente d'abord.
    Formes reconnues : <nom>.backup_... et <nom>.sauvegarde-..."""
    dossier = os.path.dirname(fichier) or "."
    nom = os.path.basename(fichier)
    trouvees = []
    for entree in os.listdir(dossier):
        if entree.startswith(nom) and ("backup" in entree or "sauvegarde" in entree):
            trouvees.append(os.path.join(dossier, entree))
    trouvees.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return trouvees


def _py_sain(chemin: str) -> bool:
    """Vrai si le fichier Python se compile (syntaxe seulement)."""
    try:
        with tempfile.NamedTemporaryFile(suffix=".pyc", delete=False) as tmp:
            cible = tmp.name
        try:
            py_compile.compile(chemin, cfile=cible, doraise=True)
            return True
        finally:
            os.unlink(cible)
    except Exception:
        return False


def _json_sain(chemin: str) -> bool:
    """Vrai si le fichier se lit comme du JSON (utf-8-sig :
    la marque d'ordre d'octet des outils Windows est tolérée)."""
    try:
        with open(chemin, encoding="utf-8-sig") as f:
            json.load(f)
        return True
    except Exception:
        return False


def _est_archive(nom: str) -> bool:
    """Une archive gelée (conversation...) se lit, elle ne fait
    pas vivre la maison : si elle est abîmée, le lanceur avertit
    mais ne bloque pas. Le vital — programmes, carnets,
    sessions — bloque et se restaure, lui."""
    return nom.startswith("conversation")


def _verifier_fichier(fichier: str, sain, lignes: list[str]) -> bool:
    """Vérifie un fichier vivant ; s'il est cassé, restaure sa
    sauvegarde datée la plus récente QUI TIENT. Retourne Vrai
    si le fichier est sain à la fin (d'origine ou restauré)."""
    if sain(fichier):
        return True
    nom = os.path.basename(fichier)
    for sauvegarde in _sauvegardes_de(fichier):
        if sain(sauvegarde):
            shutil.copy2(sauvegarde, fichier)
            lignes.append(
                f"⚠️ {nom} était cassé — restauré depuis "
                f"{os.path.basename(sauvegarde)}."
            )
            return True
    lignes.append(f"❌ {nom} est cassé et aucune sauvegarde saine n'a été trouvée.")
    return False


def filet_de_demarrage(maison: str, lignes: list[str]) -> bool:
    """Le filet : vérifier le vivant avant de le lancer.
    Retourne Vrai si tout le vivant tient (ou a été restauré)."""
    ok = True
    # Les programmes de la maison (racine).
    for fichier in sorted(glob.glob(os.path.join(maison, "*.py"))):
        if os.path.basename(fichier) == os.path.basename(__file__ if not getattr(sys, "frozen", False) else sys.executable):
            continue
        if not _verifier_fichier(fichier, _py_sain, lignes):
            ok = False
    # Les données de la maison (racine : les salons ; sous-dossier
    # maison/ : carnets, sessions, journal).
    for motif in (os.path.join(maison, "*.json"),
                  os.path.join(maison, "maison", "*.json")):
        for fichier in sorted(glob.glob(motif)):
            nom = os.path.basename(fichier)
            if nom == MARQUEUR_REVEIL:
                continue
            if _est_archive(nom):
                if not _json_sain(fichier):
                    lignes.append(
                        f"⚠️ {nom} (archive) est abîmé — signalé, non bloquant : "
                        "la maison s'ouvre quand même."
                    )
                continue
            if not _verifier_fichier(fichier, _json_sain, lignes):
                ok = False
    return ok


def noter_reveil(maison: str, lignes: list[str]) -> None:
    """L'organe du temps, première forme : le lanceur retient
    quand l'application s'est ouverte, et dit combien de temps
    ils ont dormi depuis la dernière fermeture connue."""
    chemin = os.path.join(maison, "maison", MARQUEUR_REVEIL)
    maintenant = datetime.now()
    precedent = None
    if os.path.exists(chemin):
        try:
            donnees = json.load(open(chemin, encoding="utf-8"))
            precedent = datetime.fromisoformat(donnees["dernier_lancement"])
        except Exception:
            precedent = None
    if precedent is not None:
        duree = maintenant - precedent
        heures = duree.total_seconds() / 3600
        if heures >= 1:
            lignes.append(f"⏰ Ils ont dormi environ {heures:.1f} h depuis le dernier lancement.")
        else:
            minutes = max(1, int(duree.total_seconds() // 60))
            lignes.append(f"⏰ Ils ont dormi environ {minutes} min depuis le dernier lancement.")
    try:
        os.makedirs(os.path.dirname(chemin), exist_ok=True)
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump({"dernier_lancement": maintenant.isoformat(timespec="seconds")},
                      f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def lancer() -> int:
    lignes: list[str] = []
    maison = trouver_maison()
    if maison is None:
        print("❌ Maison introuvable : aucun dossier contenant fenetre.py.")
        print("   Pose un fichier maison.txt à côté du lanceur, avec le chemin du dossier maison dedans.")
        return 1
    lignes.append(f"🏠 Maison : {maison}")
    sain = filet_de_demarrage(maison, lignes)
    noter_reveil(maison, lignes)
    for ligne in lignes:
        print(ligne)
    try:
        with open(os.path.join(maison, JOURNAL), "a", encoding="utf-8") as f:
            f.write(f"\n--- Lancement {datetime.now().isoformat(timespec='seconds')} ---\n")
            for ligne in lignes:
                f.write(ligne + "\n")
    except Exception:
        pass
    if not sain:
        print("❌ Le vivant ne tient pas — la fenêtre ne s'ouvre pas. Le journal du lanceur dit quoi.")
        return 2
    # Lancer le vivant — dans le VRAI Python de la maison, pas
    # dans l'interpréteur compilé. Leçon du 2026-11-28 : l'exe ne
    # contient que ce que la coquille nomme ; le vivant, lui,
    # importe librement (tkinter, queue, requests...) et doit
    # le rester — sinon chaque nouvel import d'un petit
    # obligerait à recompiler. La coquille vérifie, puis elle
    # remet la fenêtre au Python où les petits vivent déjà.
    python = _trouver_python(maison)
    if python is None:
        print("❌ Aucun Python trouvé pour ouvrir la fenêtre (ni .venv, ni système).")
        return 3
    print(f"🐍 Fenêtre remise à : {python}")
    try:
        with open(os.path.join(maison, JOURNAL), "a", encoding="utf-8") as f:
            f.write(f"Fenêtre remise à : {python}\n")
    except Exception:
        pass
    processus = subprocess.Popen([python, NOM_FENETRE], cwd=maison)
    time.sleep(2)
    if processus.poll() is not None:
        print("❌ La fenêtre s'est fermée tout de suite — voir la maison pour la cause.")
        return 4
    return 0


def _trouver_python(maison: str) -> str | None:
    """Le Python de la maison : son .venv d'abord (c'est là que
    les petits vivent), puis l'interpréteur courant, puis le
    Python du système. pythonw = pas de fenêtre console."""
    candidats = [
        os.path.join(maison, ".venv", "Scripts", "pythonw.exe"),
        os.path.join(maison, ".venv", "Scripts", "python.exe"),
    ]
    if not getattr(sys, "frozen", False):
        exe = sys.executable
        jumeau = os.path.join(os.path.dirname(exe), "pythonw.exe")
        candidats += [jumeau, exe]
    candidats += [shutil.which("pythonw"), shutil.which("python")]
    for c in candidats:
        if c and os.path.exists(c):
            return c
    return None


if __name__ == "__main__":
    raise SystemExit(lancer())
