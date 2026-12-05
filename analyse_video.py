# -*- coding: utf-8 -*-
"""
analyse_video.py — l'analyseur vidéo : il regarde le flux d'images
et raconte ce qui s'y passe, au lieu de tout photographier au pas.

Il suit, image après image : les changements de scène, le mouvement,
la lumière et sa couleur dominante, les écrans noirs. Il choisit les
images CLÉS (celles où quelque chose change) et produit un récit
visuel daté — le pendant, pour l'œil, de ce que l'interprète sonore
fait pour l'oreille.

Usage : python analyse_video.py <dossier d'images>
        → écrit analyse-video.jsonl dans le dossier et imprime le récit.
"""

import json
import os
import sys

import numpy as np
from PIL import Image

LARGEUR, HAUTEUR = 160, 90
SEUIL_SCENE = 14.0        # différence moyenne = nouvelle scène
SEUIL_PIXEL = 25          # un pixel « bouge » au-delà
PART_MOUVEMENT = 0.30     # part de pixels qui bougent = mouvement fort


def _charger(chemin):
    img = Image.open(chemin).convert("RGB")
    petite = img.resize((LARGEUR, HAUTEUR))
    return np.asarray(petite).astype(np.int16)


def _couleur_dominante(arr):
    m = arr.reshape(-1, 3).mean(axis=0)
    r, g, b = float(m[0]), float(m[1]), float(m[2])
    ecart = max(r, g, b) - min(r, g, b)
    if ecart < 18:
        return "neutre"
    if r >= g and r >= b:
        return "rouge" if g < r * 0.72 else "orangée"
    if g >= r and g >= b:
        return "verte"
    return "bleue"


class AnalyseurVideo:
    def __init__(self):
        self.precedente = None
        self.reference = None      # l'image qui a ouvert la scène
        self.candidat = 0          # frames loin de la référence
        self.derniere_scene = -100.0
        self.couleur = None
        self.mouvement = False
        self.noir = False
        self.evenements = []
        self.cles = []          # les temps des images clés

    def _noter(self, t, sorte, texte):
        self.evenements.append({"temps": round(float(t), 1),
                                "sorte": sorte, "texte": texte})

    def ajouter(self, chemin, temps):
        arr = _charger(chemin)
        if arr is None:
            return []
        return self._ajouter_arr(arr, temps)

    def ajouter_array(self, arr, temps):
        """La même lecture, l'image déjà en
        mémoire (le serveur de l'œil reçoit les
        images une à une, jusqu'à 60 par seconde)."""
        if arr is None:
            return []
        return self._ajouter_arr(arr, temps)

    def _ajouter_arr(self, arr, temps):
        gris = arr.mean(axis=2)
        luminosite = float(gris.mean())
        couleur = _couleur_dominante(arr)
        nouveaux = []

        if luminosite < 8.0:
            if not self.noir:
                self.noir = True
                nouveaux.append(("noir", "l'écran est noir"))
        elif self.noir:
            self.noir = False
            nouveaux.append(("retour", "l'image revient"))

        if self.precedente is not None and not self.noir:
            diff = np.abs(gris - self.precedente)
            ecart = float(diff.mean())
            part = float((diff > SEUIL_PIXEL).mean())
            # Une scène = un décor qui DURE : on compare à l'image
            # qui a ouvert la scène, pas à la voisine — les coupes
            # rapides entre chanteurs restent une seule scène.
            if self.reference is not None:
                loin = float(np.abs(gris - self.reference).mean())
                if loin >= 20.0:
                    self.candidat += 1
                else:
                    self.candidat = 0
                if (self.candidat >= 2
                        and temps - self.derniere_scene >= 6.0):
                    nouveaux.append(("scene",
                                     f"nouvelle scène (lumière {couleur})"))
                    self.reference = gris
                    self.derniere_scene = temps
                    self.candidat = 0
            if part >= PART_MOUVEMENT and not self.mouvement:
                self.mouvement = True
                nouveaux.append(("mouvement", "le mouvement s'installe"))
            elif part < PART_MOUVEMENT * 0.5 and self.mouvement:
                self.mouvement = False
                nouveaux.append(("mouvement", "le mouvement se calme"))
            if couleur != self.couleur and ecart < SEUIL_SCENE:
                nouveaux.append(("lumiere",
                                 f"la lumière devient {couleur}"))
        if self.precedente is None:
            nouveaux.append(("ouverture",
                             f"première image (lumière {couleur})"))
        if self.reference is None:
            self.reference = gris
        self.precedente = gris
        self.couleur = couleur

        for sorte, texte in nouveaux:
            self._noter(temps, sorte, texte)
        if nouveaux:
            self.cles.append(round(float(temps), 1))
        return nouveaux

    def recit(self):
        def mmss(t):
            t = int(round(t))
            return f"{t // 60}:{t % 60:02d}"
        return "\n".join(f"{mmss(e['temps'])} — {e['texte']}"
                         for e in self.evenements)


def analyser_dossier(dossier):
    noms = sorted(n for n in os.listdir(dossier)
                  if n.lower().endswith((".jpg", ".jpeg", ".png")))
    analyseur = AnalyseurVideo()
    t0 = None
    for i, nom in enumerate(noms):
        # Temps : l'horodatage du nom (HHMMSS) si présent, sinon l'ordre.
        chiffres = "".join(c for c in nom if c.isdigit())
        if len(chiffres) >= 6:
            h, m, s = (int(chiffres[-6:-4]), int(chiffres[-4:-2]),
                       int(chiffres[-2:]))
            absolu = h * 3600 + m * 60 + s
            if t0 is None:
                t0 = absolu
            t = float(absolu - t0)
        else:
            t = float(i * 2)
        analyseur.ajouter(os.path.join(dossier, nom), t)
    sortie = os.path.join(dossier, "analyse-video.jsonl")
    with open(sortie, "w", encoding="utf-8") as f:
        for e in analyseur.evenements:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return analyseur


if __name__ == "__main__":
    a = analyser_dossier(sys.argv[1])
    print(a.recit())
    print(f"\n{len(a.evenements)} événements, "
          f"{len(a.cles)} images clés.")
