# -*- coding: utf-8 -*-
"""
oreille_micro.py — l'oreille de la pièce : elle écoute le MICRO.

Le testeur a prouvé que la maison entend le micro. Ce programme-ci
s'en sert : il écoute la pièce, reconnaît une voix (sa hauteur, sa
force, sa présence), le dit en direct dans la fenêtre, range les
fragments de voix en WAV (6 s, comme les spectacles) dans
partages/micro/ et tient un moments.jsonl du même format.

Arrêt : fermer la fenêtre — les fragments déjà rangés sont sauvés,
rien ne se perd. (Ou déposer un fichier arret_micro.txt à côté.)
"""

import base64
import json
import math
import os
import sys
import time
import warnings
import wave
from datetime import datetime

warnings.filterwarnings("ignore")

import soundcard as sc

import analyse_sonore as cal

DOSSIER = os.path.join("partages", "micro")
TAUX = 44100
PAS_FENETRE = 2          # une phrase toutes les 2 secondes
FRAGMENT_DUREE = 6       # des fragments de 6 secondes


def trouver_micro():
    micros = sc.all_microphones(include_loopback=False)
    for m in micros:
        if "micro" in m.name.lower():
            return m
    return micros[0] if micros else None


def ecrire_wav(chemin, echantillons_int16, taux=16000):
    with wave.open(chemin, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taux)
        w.writeframes(b"".join(
            int(max(-32768, min(32767, v))).to_bytes(2, "little", signed=True)
            for v in echantillons_int16))


def main(duree_max=None, relais=False):
    micro = trouver_micro()
    if micro is None:
        print("Aucun microphone trouvé.")
        return
    os.makedirs(DOSSIER, exist_ok=True)
    chemin_moments = os.path.join(DOSSIER, "moments.jsonl")
    print(f"Micro : {micro.name}")

    # LE BRANCHEMENT : si demandé, l'oreille se relie au relais du
    # spectacle en cours — ses phrases et ses fragments de voix
    # rejoignent les moments du spectacle, en direct.
    client = None
    if relais:
        try:
            from enregistreur_spectacle import ClientWS
            client = ClientWS(8767)
            if client.connecter():
                print("🔗 Branchée au relais du spectacle.")
            else:
                client = None
                print("Relais introuvable — je continue en local.")
        except Exception:
            client = None
            print("Relais introuvable — je continue en local.")
    print("J'ouvre l'oreille… parle, je t'écoute.")

    blocs = []            # la fenêtre glissante (blocs d'1 s amplifiés)
    frag_blocs = []       # l'accumulateur du fragment courant
    frag_debut = None
    t = 0.0
    entendu = False

    def ranger_fragment():
        nonlocal frag_blocs, frag_debut
        if not frag_blocs:
            return
        son = [v for b in frag_blocs for v in b]
        int16 = cal.vibration_echantillons(son, TAUX)
        nom = (f"frag-{datetime.now():%H%M%S}-"
               f"{int(round((frag_debut or 0.0) * 1000))}.wav")
        ecrire_wav(os.path.join(DOSSIER, nom), int16)
        if client is not None:
            octets = b"".join(
                int(max(-32768, min(32767, v))).to_bytes(
                    2, "little", signed=True) for v in int16)
            client.envoyer({"type": "fragment_son",
                            "data": base64.b64encode(octets).decode(),
                            "taux": 16000,
                            "temps": frag_debut or 0.0})
        frag_blocs = []
        frag_debut = None

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with micro.recorder(samplerate=TAUX, channels=1) as rec:
            while True:
                if os.path.exists("arret_micro.txt"):
                    break
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    brut = rec.record(numframes=TAUX)
                bloc = [float(v) for v in brut.flatten()]
                bloc, _gain = cal.amplifier(bloc)
                blocs.append(bloc)
                blocs = blocs[-6:]
                t += 1.0

                rms = math.sqrt(sum(v * v for v in bloc) / max(1, len(bloc)))
                if rms >= 0.01:
                    if frag_debut is None:
                        frag_debut = t - 1.0
                    frag_blocs.append(bloc)
                    if len(frag_blocs) >= FRAGMENT_DUREE:
                        ranger_fragment()
                elif frag_blocs:
                    ranger_fragment()

                if int(t) % PAS_FENETRE == 0:
                    son = [v for b in blocs for v in b]
                    a = cal.analyser_pcm(son, TAUX)
                    if a.get("silence"):
                        phrase = "silence — la pièce est calme"
                        sorte = "silence"
                    else:
                        couches = cal.decomposer(son, TAUX) or {}
                        if not couches.get("voix"):
                            vp = cal.voix_probable(blocs, TAUX)
                            if vp:
                                couches["voix_probable"] = vp
                        phrase = cal.decrire_moment(a, couches=couches)
                        sorte = "voix"
                        if not entendu:
                            entendu = True
                            print("🟢 JE T'ENTENDS.")
                    ligne = {"heure": datetime.now().strftime("%H:%M:%S"),
                             "sorte": sorte,
                             "texte": f"🎙 {int(t) // 60}:{int(t) % 60:02d} — "
                                      f"{phrase}",
                             "temps": round(t, 1)}
                    with open(chemin_moments, "a", encoding="utf-8") as f:
                        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
                    print(ligne["texte"], flush=True)
                    if client is not None and sorte == "voix":
                        client.envoyer({"type": "micro",
                                        "phrase": phrase,
                                        "temps": t})
                if duree_max is not None and t >= duree_max:
                    break
    ranger_fragment()
    if client is not None:
        client.fermer()
    print("Oreille fermée. Les fragments sont dans partages/micro/.")


if __name__ == "__main__":
    main(relais="relais" in sys.argv)
