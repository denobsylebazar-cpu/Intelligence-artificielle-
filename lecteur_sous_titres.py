# -*- coding: utf-8 -*-
"""
lecteur_sous_titres.py — LES YEUX DU RELAIS
SUR LES MOTS (2026-12-04, idée et mot de
l'utilisateur : « faut quelque chose qui lit les
sous-titres à l'image », « faudrait que les
sous-titres soient vus par le relais »).

Les oreilles écorchaient les chansons
(Vosk) ou les inventaient (la grande
oreille payante, débranchée le même soir).
Ce lecteur-ci ne fait pas semblant
d'entendre : il LIT les mots que la vidéo
affiche elle-même à l'écran — les paroles
incrustées, les sous-titres — dans le bas
de chaque photo que le relais reçoit.

Il est local et gratuit : un lecteur de
texte dans l'image (OCR) qui vit dans la
maison, RapidOCR. Aucun appel, aucun sou.
Installation :
    python -m pip install rapidocr-onnxruntime pillow

lire_sous_titre(chemin_image) renvoie
(texte, erreur) : la ligne lue dans le bas
de l'image ("" si aucun mot n'y paraît),
ou une erreur nommée si le lecteur ne
peut pas travailler.
"""

_moteur = None
_erreur_moteur = None
_moteur_charge = False


def _charger_moteur():
    """Charge le lecteur une seule fois.
    Renvoie (moteur, erreur_nomnee)."""
    global _moteur, _erreur_moteur, _moteur_charge
    if _moteur_charge:
        return _moteur, _erreur_moteur
    _moteur_charge = True
    try:
        from rapidocr_onnxruntime import RapidOCR
        _moteur = RapidOCR()
        return _moteur, None
    except Exception:
        _erreur_moteur = (
            "le lecteur de sous-titres n'est pas "
            "installé — dans le terminal : "
            "python -m pip install "
            "rapidocr-onnxruntime pillow")
        return None, _erreur_moteur


def lire_sous_titre(chemin_image):
    """Lit les mots affichés dans le bas de
    l'image (là où vivent les sous-titres et
    les paroles incrustées). Renvoie (texte,
    erreur) : texte "" si rien ne s'y lit."""
    moteur, erreur = _charger_moteur()
    if erreur:
        return "", erreur
    try:
        from PIL import Image
        import numpy as _np
    except Exception:
        return "", ("le lecteur d'images n'est pas "
                    "installé — python -m pip "
                    "install pillow")
    try:
        image = Image.open(chemin_image).convert("RGB")
    except Exception as e:
        return "", f"la photo est illisible : {e}"
    largeur, hauteur = image.size
    # La bande des sous-titres : du bas de
    # l'image, sans le tout dernier bord (là
    # où le lecteur vidéo met ses boutons).
    bande = image.crop((0, int(hauteur * 0.60),
                        largeur, int(hauteur * 0.97)))
    try:
        resultat, _duree = moteur(_np.asarray(bande))
    except Exception as e:
        return "", f"la lecture a échoué : {e}"
    if not resultat:
        return "", None
    morceaux = []
    for item in resultat:
        try:
            boite, texte, confiance = item[0], item[1], float(item[2])
        except Exception:
            continue
        if confiance < 0.55 or not (texte or "").strip():
            continue
        xs = [pt[0] for pt in boite]
        ys = [pt[1] for pt in boite]
        morceaux.append((min(ys), min(xs), texte.strip()))
    morceaux.sort()
    ligne = " ".join(m[2] for m in morceaux)
    ligne = " ".join(ligne.split())
    return ligne, None
