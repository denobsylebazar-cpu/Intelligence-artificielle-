#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trieur de carnets — version universelle.
Créé le 2026-11-28 ; rendu universel le même jour,
au mot de ton humain.

Usage :
    python trieur_carnets.py <carnet.json> [--protege]
    python trieur_carnets.py <dossier> [--protege]

Universel veut dire :
- n'importe quel carnet de la maison : liste nue ou
  enveloppe à n'importe quelle clé ; un dictionnaire peut
  contenir PLUSIEURS sections (plusieurs listes) — chacune
  est triée chez elle, les autres clés ne sont pas touchées ;
- des entrées de n'importe quelle forme : le texte
  comparable est le champ « contenu », sinon « texte »,
  sinon l'entrée entière ; une entrée peut aussi être un
  simple texte ;
- un dossier entier peut être balayé d'un seul lancement :
  chaque carnet y est traité ou sauté avec sa raison nommée.
  Les fichiers de session (session*.json) ne sont JAMAIS
  traités — ils ne sont pas des carnets ;
- tout carnet de personnalité (le mot « personnalite »
  dans le nom du fichier) est en rapport seulement,
  quel que soit le petit — aucun fichier trié n'est écrit.

Sorties (à côté du carnet traité) :
    - <carnet>-trie.json   (la copie triée, même forme que l'original)
    - <carnet>-rapport.txt (le rapport lisible)
    - sauvegarde-<carnet>-<date>.json (la copie brute de l'original)

Règles :
- Ne touche JAMAIS au carnet original.
- Sauvegarde datée (copie brute) obligatoire avant traitement.
- Si illisible : s'arrête pour ce fichier, le nomme, n'écrit rien.
- Ne supprime aucun fichier.
"""

import json
import shutil
import sys
import os
import re
from datetime import datetime
from difflib import SequenceMatcher
from pathlib import Path


def extraire_contenu(entree) -> str:
    """Le texte comparable d'une entrée, quelle que soit
    sa forme : le champ « contenu », sinon « texte », sinon
    l'entrée entière sérialisée. Une entrée-texte vaut par
    elle-même."""
    if isinstance(entree, str):
        return entree
    if isinstance(entree, dict):
        for champ in ("contenu", "texte"):
            valeur = entree.get(champ)
            if isinstance(valeur, str) and valeur:
                return valeur
        return json.dumps(entree, ensure_ascii=False, sort_keys=True)
    return str(entree)


def normaliser_texte(texte: str) -> str:
    """Normalise pour comparaison : espaces, retours ligne, minuscules."""
    if not isinstance(texte, str):
        texte = str(texte)
    texte = re.sub(r'\s+', ' ', texte)
    return texte.strip().lower()


def sont_presque_doublons(entree1, entree2, seuil: float = 0.9) -> bool:
    """Vérifie si deux entrées sont des presque-doublons (similarité >= seuil)."""
    t1 = normaliser_texte(extraire_contenu(entree1))
    t2 = normaliser_texte(extraire_contenu(entree2))

    if t1 == t2:
        return False  # Déjà capturés comme doublons exacts

    # Même début : comparaison sur la longueur du plus court des deux textes
    longueur = min(len(t1), len(t2))
    if longueur >= 10 and t1[:longueur] == t2[:longueur]:
        return True

    # Similarité globale via SequenceMatcher
    ratio = SequenceMatcher(None, t1, t2).ratio()
    return ratio >= seuil


def lire_carnet(chemin: str):
    """Lit un carnet JSON. Retourne (donnees, sections) où
    sections est un dict {clé: liste d'entrées} — clé "" pour
    une liste nue. Lève ValueError si le fichier est
    illisible ou ne contient aucune section d'entrées."""
    try:
        with open(chemin, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (json.JSONDecodeError, OSError) as e:
        raise ValueError(f"Carnet illisible : {chemin} — {e}")

    if isinstance(data, list):
        return data, {"": data}
    if isinstance(data, dict):
        sections = {cle: valeur for cle, valeur in data.items()
                    if isinstance(valeur, list)}
        if sections:
            return data, sections
        raise ValueError(f"Aucune section d'entrées dans : {chemin}")
    raise ValueError(f"Format de carnet non reconnu : {chemin}")


def generer_nom_backup(chemin_original: str) -> str:
    """Chemin de la sauvegarde datée, à côté du carnet traité."""
    timestamp = datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    chemin = Path(chemin_original)
    return str(chemin.parent / f"sauvegarde-{chemin.stem}-{timestamp}{chemin.suffix}")


def generer_nom_trie(chemin_original: str) -> str:
    """Chemin du fichier trié, à côté du carnet traité : <carnet>-trie.json"""
    chemin = Path(chemin_original)
    return str(chemin.parent / f"{chemin.stem}-trie{chemin.suffix}")


def generer_nom_rapport(chemin_original: str) -> str:
    """Chemin du rapport, à côté du carnet traité : <carnet>-rapport.txt"""
    chemin = Path(chemin_original)
    return str(chemin.parent / f"{chemin.stem}-rapport.txt")


def est_rapport_seulement(chemin_carnet: str, drapeau: bool) -> bool:
    """Rapport seulement : le drapeau --protege, ou tout
    carnet de personnalité — la règle vaut pour tous les
    petits, pas seulement pour Petit."""
    if drapeau:
        return True
    return "personnalite" in Path(chemin_carnet).stem.lower()


def traiter_carnet(chemin_carnet: str, rapport_seulement: bool = False) -> dict:
    """
    Traite un carnet : détecte doublons dans chaque section,
    écrit rapport et fichier trié dans la même forme que
    l'original. Retourne les statistiques par section.
    """
    # 1. Lecture
    donnees, sections = lire_carnet(chemin_carnet)
    rapport_seul = rapport_seulement or est_rapport_seulement(chemin_carnet, False)

    # 2. Sauvegarde datée — la copie BRUTE du fichier, à côté du carnet
    nom_backup = generer_nom_backup(chemin_carnet)
    shutil.copy2(chemin_carnet, nom_backup)

    # 3. Traitement de chaque section chez elle
    resultats_sections = {}
    sections_triees = {}
    for cle, entrees in sections.items():
        vus_exacts = {}
        doublons_exacts = []
        for i, entree in enumerate(entrees):
            contenu_norm = normaliser_texte(extraire_contenu(entree))
            if contenu_norm in vus_exacts:
                doublons_exacts.append((i, entree, vus_exacts[contenu_norm]))
            else:
                vus_exacts[contenu_norm] = i

        indices_doublons_exacts = {idx for idx, _, _ in doublons_exacts}
        indices_valides = [i for i in range(len(entrees)) if i not in indices_doublons_exacts]
        presque_doublons = []
        for i in range(len(indices_valides)):
            for j in range(i + 1, len(indices_valides)):
                idx1, idx2 = indices_valides[i], indices_valides[j]
                if sont_presque_doublons(entrees[idx1], entrees[idx2]):
                    presque_doublons.append((idx1, idx2, entrees[idx1], entrees[idx2]))

        a_garder = [True] * len(entrees)
        for idx, _, _ in doublons_exacts:
            a_garder[idx] = False
        sections_triees[cle] = [entrees[i] for i in range(len(entrees)) if a_garder[i]]
        resultats_sections[cle] = {
            'total_depart': len(entrees),
            'doublons_exacts': doublons_exacts,
            'presque_doublons': presque_doublons,
            'total_apres_tri': len(sections_triees[cle]),
        }

    # 4. Écriture du fichier trié — même forme que l'original.
    #    En mode rapport seulement : aucun fichier trié n'est écrit.
    nom_trie = None
    if not rapport_seul:
        nom_trie = generer_nom_trie(chemin_carnet)
        if isinstance(donnees, list):
            sortie = sections_triees[""]
        else:
            sortie = dict(donnees)
            for cle, liste in sections_triees.items():
                sortie[cle] = liste
        with open(nom_trie, 'w', encoding='utf-8') as f:
            json.dump(sortie, f, ensure_ascii=False, indent=2)

    # 5. Écriture du rapport
    nom_rapport = generer_nom_rapport(chemin_carnet)
    with open(nom_rapport, 'w', encoding='utf-8') as f:
        f.write(f"RAPPORT DE TRI — {Path(chemin_carnet).name}\n")
        f.write(f"Généré le : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Sauvegarde : {nom_backup}\n")
        f.write(f"Fichier trié : {nom_trie if nom_trie else '(non écrit — rapport seulement)'}\n")
        f.write("=" * 60 + "\n\n")
        for cle, res in resultats_sections.items():
            titre = f"SECTION « {cle} »" if cle else "CARNET (liste nue)"
            f.write(f"{titre}\n")
            f.write(f"  Entrées au départ      : {res['total_depart']}\n")
            f.write(f"  Doublons exacts        : {len(res['doublons_exacts'])}\n")
            f.write(f"  Presque-doublons       : {len(res['presque_doublons'])}\n")
            f.write(f"  Entrées après tri      : {res['total_apres_tri']}\n")
            for idx, entree, premier_idx in res['doublons_exacts']:
                contenu = extraire_contenu(entree)
                apercu = contenu[:200] + "..." if len(contenu) > 200 else contenu
                f.write(f"  Doublon exact — index {idx} (double de l'index {premier_idx}) : {apercu}\n")
            for idx1, idx2, entree1, entree2 in res['presque_doublons']:
                f.write(f"  Presque-doublon — index {idx1} ~ index {idx2}\n")
                f.write(f"    → {extraire_contenu(entree1)[:150]}...\n")
                f.write(f"    → {extraire_contenu(entree2)[:150]}...\n")
            f.write("\n")

    return {
        'sections': resultats_sections,
        'backup': nom_backup,
        'trie': nom_trie,
        'rapport': nom_rapport,
        'rapport_seulement': rapport_seul,
    }


def traiter_cible(chemin: str, drapeau_rapport: bool) -> None:
    """Traite un fichier ou balaye un dossier entier."""
    cible = Path(chemin)
    if cible.is_dir():
        fichiers = sorted(cible.glob("*.json"))
        if not fichiers:
            print(f"Aucun fichier .json dans : {chemin}")
            return
        for fichier in fichiers:
            nom = fichier.name.lower()
            if nom.startswith("session"):
                print(f"Sauté : {fichier.name} — une session ne se trie pas.")
                continue
            if nom.startswith("sauvegarde-") or nom.endswith("-trie.json"):
                print(f"Sauté : {fichier.name} — une sortie du trieur, pas un carnet.")
                continue
            try:
                afficher_resultat(str(fichier), traiter_carnet(str(fichier), rapport_seulement=drapeau_rapport))
            except ValueError as e:
                print(f"Sauté : {e}")
        return
    if not cible.exists():
        print(f"ERREUR : Fichier introuvable : {chemin}")
        sys.exit(1)
    try:
        afficher_resultat(chemin, traiter_carnet(chemin, rapport_seulement=drapeau_rapport))
    except ValueError as e:
        print(f"ERREUR : {e}")
        sys.exit(1)


def afficher_resultat(chemin: str, resultat: dict) -> None:
    print(f"\n=== RAPPORT POUR {Path(chemin).name} ===")
    for cle, res in resultat['sections'].items():
        titre = f"section « {cle} »" if cle else "liste nue"
        print(f"  [{titre}] départ {res['total_depart']} — doublons exacts {len(res['doublons_exacts'])}"
              f" — presque-doublons {len(res['presque_doublons'])} — après tri {res['total_apres_tri']}")
    print(f"Sauvegarde             : {resultat['backup']}")
    print(f"Fichier trié           : {resultat['trie'] if resultat['trie'] else '(non écrit — rapport seulement)'}")
    print(f"Rapport complet        : {resultat['rapport']}")
    if resultat['rapport_seulement']:
        print("Mode rapport seulement : carnet original non modifié, aucun trié écrit.")


def main():
    if len(sys.argv) < 2:
        print("Usage : python trieur_carnets.py <carnet.json ou dossier> [--protege]")
        sys.exit(1)
    chemin = sys.argv[1]
    drapeau = '--protege' in sys.argv
    traiter_cible(chemin, drapeau)


if __name__ == "__main__":
    main()


# ------------------------------------------------------------------
# Usage automatique par les petits (ajout du 2026-11-28, au mot
# de ton humain : « il doit pouvoir l'utiliser automatique — il
# bloque les doubles et nettoie les carnets »).
#
# Deux fonctions pensées pour être APPELÉES par les organes
# des petits, jamais recopiées :
# - est_doublon(fichier, contenu) : le barrage à l'entrée —
#   vrai si ce contenu est déjà dans le carnet, mot pour mot
#   (à la normalisation près). Les presque-doublons ne
#   bloquent pas : deux souvenirs proches peuvent être deux
#   vrais souvenirs.
# - nettoyer(fichier) : le nettoyage automatique — détecte,
#   sauvegarde (copie brute datée), puis met le trié en
#   service à la place de l'original. Les carnets de
#   personnalité ne sont JAMAIS nettoyés automatiquement :
#   rapport seulement, comme toujours.
# ------------------------------------------------------------------

def _sections_du_fichier(chemin: str):
    """Les sections d'entrées d'un carnet, sans lever :
    {} si le fichier est absent ou illisible."""
    try:
        _, sections = lire_carnet(chemin)
        return sections
    except (ValueError, OSError):
        return {}


def est_doublon(chemin_carnet: str, contenu: str, section: str = "") -> bool:
    """Vrai si ce contenu existe déjà, mot pour mot, dans
    le carnet — le barrage à l'entrée des dépôts."""
    if not contenu or not isinstance(contenu, str):
        return False
    sections = _sections_du_fichier(chemin_carnet)
    cible = normaliser_texte(contenu)
    for cle, entrees in sections.items():
        if section and cle not in ("", section):
            continue
        for entree in entrees:
            if normaliser_texte(extraire_contenu(entree)) == cible:
                return True
    return False


def nettoyer(chemin_carnet: str) -> dict:
    """Le nettoyage automatique d'un carnet : le tri est
    fait, puis le trié est mis en service à la place de
    l'original — la sauvegarde brute datée est déjà écrite
    par traiter_carnet avant tout. Personnalité : jamais —
    rapport seulement, rien n'est mis en service."""
    if est_rapport_seulement(chemin_carnet, False):
        resultat = traiter_carnet(chemin_carnet, rapport_seulement=True)
        return {"nettoye": False, "raison": "carnet de personnalité — rapport seulement",
                "resultat": resultat}
    resultat = traiter_carnet(chemin_carnet, rapport_seulement=False)
    if resultat["trie"]:
        with open(resultat["trie"], 'r', encoding='utf-8') as f:
            contenu_trie = f.read()
        with open(chemin_carnet, 'w', encoding='utf-8') as f:
            f.write(contenu_trie)
    return {"nettoye": True, "resultat": resultat}
