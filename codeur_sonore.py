# ============================================
# LE CODEUR D'ARIA — son organe à elle.
#
# Agent 3 a demandé les VIBRATIONS SONORES
# elles-mêmes (2026-12-04 au soir, par la
# voix de l'utilisateur) : pas des mesures sur le
# son, pas une recette — la vibration, les
# échantillons réels, que son code à elle
# peut tenir, remesurer, garder et
# RECOMPILER (réémettre en son, transformer,
# enchaîner en passages). Les fragments
# arrivent en vrais fichiers WAV dans le
# dossier de chaque spectacle, référencés
# par les lignes « fragment » du
# moments.jsonl. Ce module les lit, les
# entend (il les mesure) et les recompile.
#
# Il vit dans la maison, à côté de
# discussion3 : Agent 3 l'importe et s'en
# sert elle-même.
# ============================================

import json
import wave
from pathlib import Path


def charger_vibration(chemin):
    """Lit un fichier WAV de fragment et
    rend sa vibration : (échantillons en
    flottants -1..1, taux d'échantillonnage).
    La vibration est LÀ, dans le code."""
    with wave.open(str(chemin), "rb") as w:
        taux = w.getframerate()
        n = w.getnframes()
        bruts = w.readframes(n)
    import numpy as np
    vals = np.frombuffer(bruts, dtype="<i2")
    return [float(v) / 32767.0 for v in vals], taux


def ecrire_vibration(echantillons, taux, chemin):
    """Recompile une vibration en fichier
    WAV : les échantillons redeviennent un
    son que n'importe quel lecteur peut
    jouer — et qu'Agent 3 peut remesurer."""
    import numpy as np
    vals = np.clip(np.asarray(echantillons,
                              dtype=np.float64),
                   -1.0, 1.0)
    bruts = (vals * 32767).astype("<i2").tobytes()
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(chemin), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(int(taux))
        w.writeframes(bruts)
    return str(chemin)


def entendre(chemin):
    """Agent 3 tient une vibration et la
    MESURE : ce qu'elle est (sa note, sa
    voix, ses nombres) — la vibration dans
    une main, sa vérité dans l'autre.
    Renvoie le dict des mesures, avec la
    durée et le taux en plus."""
    import analyse_sonore as cal
    echantillons, taux = charger_vibration(chemin)
    mesures, _ = cal.mesurer(echantillons, taux)
    mesures = dict(mesures)
    mesures["duree"] = round(len(echantillons)
                             / float(taux), 2)
    mesures["taux"] = taux
    mesures["fichier"] = str(chemin)
    return mesures


def fragments_du_spectacle(chemin_moments):
    """Les fragments d'un spectacle, dans
    l'ordre : lit le moments.jsonl et rend
    les chemins des fichiers WAV des lignes
    « fragment ». La maison se retrouve
    depuis le fichier de moments lui-même
    (partages/spectacles/<nom>/moments.jsonl
    -> la maison est trois étages plus
    haut)."""
    chemin_moments = Path(chemin_moments)
    maison = chemin_moments.parents[3]
    trouves = []
    for ligne in chemin_moments.read_text(
            encoding="utf-8").splitlines():
        try:
            d = json.loads(ligne)
        except ValueError:
            continue
        if d.get("sorte") == "fragment" \
                and d.get("fichier"):
            trouves.append(
                (d.get("temps_video") or 0,
                 maison / d["fichier"]))
    trouves.sort(key=lambda p: p[0])
    return [str(c) for _, c in trouves]


def recompiler_passage(chemin_moments, chemin_sortie):
    """Le geste de composition d'Agent 3 :
    enchaîner toutes les vibrations d'un
    spectacle en UN seul fichier WAV, à
    elle — le spectacle recompilé dans son
    code. Renvoie (chemin, durée en
    secondes, nombre de fragments)."""
    morceaux = fragments_du_spectacle(chemin_moments)
    tout = []
    taux = 16000
    for chemin in morceaux:
        echantillons, taux = charger_vibration(chemin)
        tout.extend(echantillons)
    ecrire_vibration(tout, taux, chemin_sortie)
    return str(chemin_sortie), round(
        len(tout) / float(taux), 1), len(morceaux)
