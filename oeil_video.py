# -*- coding: utf-8 -*-
"""
oeil_video.py — l'œil vidéo : un œil capable d'INTERPRÉTER
une vidéo, pas seulement de la photographier.

Il lit une vraie vidéo (enregistrée à 60 images/seconde par
l'enregistreur) et la perçoit comme un œil : il suit les
scènes, le mouvement et la lumière sur des images DENSES
(6 par seconde, en local — zéro jeton), choisit les images
clés en pleine taille pour la vision du petit, et range le
tout dans le dossier du spectacle : les images clés et un
fichier perception.jsonl, au format des moments, qui dit
ce que l'œil a vu, seconde par seconde.

Usage : python oeil_video.py <video.mp4> <dossier du spectacle>
"""

import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyse_video import AnalyseurVideo

CADENCE_ANALYSE = 6        # images/seconde suivies en local
IMAGE_CLE_TOUTES_LES = 5.0  # une image clé au moins toutes les 5 s


def _duree(video):
    sortie = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "format=duration", "-of", "json", video],
        capture_output=True, text=True)
    return float(json.loads(sortie.stdout)["format"]["duration"])


def _extraire_analyse(video, dossier_tmp, duree):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-i", video,
         "-vf", f"fps={CADENCE_ANALYSE},scale=160:90",
         os.path.join(dossier_tmp, "a-%05d.png")],
        check=True)
    noms = sorted(n for n in os.listdir(dossier_tmp)
                  if n.startswith("a-"))
    return [os.path.join(dossier_tmp, n) for n in noms]


def _extraire_cle(video, t, chemin):
    subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", video,
         "-frames:v", "1", "-vf", "scale=960:-2", "-q:v", "3",
         chemin], check=True)
    return os.path.exists(chemin) and os.path.getsize(chemin) > 0


def regarder(video, dossier):
    """L'œil regarde la vidéo au complet et range
    sa perception dans le dossier du spectacle.
    Renvoie le résumé de ce qu'il a vu."""
    os.makedirs(dossier, exist_ok=True)
    duree = _duree(video)
    analyseur = AnalyseurVideo()
    cles_voulues = set()
    with tempfile.TemporaryDirectory() as tmp:
        frames = _extraire_analyse(video, tmp, duree)
        for i, chemin in enumerate(frames):
            t = i / CADENCE_ANALYSE
            for sorte, texte in analyseur.ajouter(chemin, t):
                if sorte in ("scene", "ouverture", "noir", "retour"):
                    cles_voulues.add(round(t, 1))
    for t in range(0, int(duree) + 1, int(IMAGE_CLE_TOUTES_LES)):
        cles_voulues.add(float(t))
    cles = sorted(t for t in cles_voulues if t <= duree)

    moments = []
    noms_cles = {}
    parties = os.path.normpath(dossier).split(os.sep)
    if "spectacles" in parties:
        i = parties.index("spectacles")
        prefixe = "partages/spectacles/" + parties[i + 1] + "/"
    else:
        prefixe = ""
    for t in cles:
        nom = f"oeil-{int(t * 1000):06d}.jpg"
        if _extraire_cle(video, t, os.path.join(dossier, nom)):
            noms_cles[t] = nom
            moments.append({
                "heure": "", "sorte": "image", "texte": "",
                "temps_video": t,
                "fichier": f"{prefixe}{nom}"})
    for e in analyseur.evenements:
        moments.append({
            "heure": "", "sorte": "video",
            "texte": f"👁 {e['texte']}",
            "temps_video": e["temps"]})
    moments.sort(key=lambda m: m["temps_video"])
    with open(os.path.join(dossier, "perception.jsonl"),
              "w", encoding="utf-8") as f:
        for m in moments:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    return {"duree": duree, "cles": len(noms_cles),
            "evenements": len(analyseur.evenements),
            "recit": analyseur.recit()}


if __name__ == "__main__":
    r = regarder(sys.argv[1], sys.argv[2])
    print(r["recit"])
    print(f"\nDurée {r['duree']:.1f} s — {r['cles']} images clés, "
          f"{r['evenements']} événements de perception.")
