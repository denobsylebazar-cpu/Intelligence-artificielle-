# ============================================
# TESTER L'OREILLE — trouver LE bon canal.
#
# Le soir du 2026-12-04 : l'oreille du
# spectacle écoutait la sortie par défaut
# du PC — l'utilisateur entendait le spectacle
# par les haut-parleurs, mais l'oreille
# n'entendait que du silence, avec un
# « data discontinuity » à chaque bloc.
# Elle écoutait le mauvais canal.
#
# Ce petit outil se lance PENDANT qu'un
# son joue sur le PC (le spectacle, une
# chanson, n'importe quoi qu'on entend) :
# il essaie chaque canal d'écoute
# (loopback) un par un, mesure le niveau
# de chacun, et écrit le nom du canal qui
# ENTEND vraiment dans source_sonore.txt,
# à côté de lui. L'enregistreur du
# spectacle lira ce fichier et écoutera
# le bon canal, pour toujours.
# ============================================

import math
import sys
from pathlib import Path

TAUX = 44100
DOSSIER = Path(__file__).resolve().parent
FICHIER_SOURCE = DOSSIER / "source_sonore.txt"


def _niveau(bloc):
    """Le niveau (RMS) d'un bloc enregistré,
    quelle que soit sa forme."""
    try:
        vals = [float(x[0]) if hasattr(x, "__len__")
                else float(x) for x in bloc]
    except Exception:
        return 0.0
    if not vals:
        return 0.0
    return math.sqrt(sum(v * v for v in vals)
                     / len(vals))


def sonder(sc):
    """Essaie chaque canal d'écoute et rend
    (nom, niveau) du meilleur — ou
    (None, 0.0) si aucun canal n'entend."""
    resultats = []
    try:
        micros = sc.all_microphones(
            include_loopback=True)
    except Exception:
        micros = []
    for micro in micros:
        nom = str(getattr(micro, "name", "?"))
        try:
            with micro.recorder(
                    samplerate=TAUX,
                    channels=1) as rec:
                bloc = rec.record(
                    numframes=TAUX // 2)
            niveau = _niveau(bloc)
        except Exception as e:
            resultats.append((nom, 0.0,
                              f"erreur : {e}"))
            continue
        resultats.append((nom, niveau, ""))
    for nom, niveau, note in resultats:
        barre = "█" * min(40, int(niveau * 200))
        print(f"  {nom} : niveau {niveau:.4f} "
              f"{barre} {note}", flush=True)
    valides = [(n, v) for n, v, _ in resultats
               if v > 0.003]
    if not valides:
        return None, 0.0
    valides.sort(key=lambda p: -p[1])
    return valides[0]


def main():
    try:
        import soundcard as sc
    except ImportError:
        print("⚠ Le module « soundcard » n'est "
              "pas installé : python -m pip "
              "install soundcard")
        return 1
    print("🔊 Je sonde chaque canal d'écoute "
          "pendant une demi-seconde chacun.")
    print("   Assure-toi qu'un son joue sur "
          "le PC en ce moment — et que TU "
          "l'entends.", flush=True)
    nom, niveau = sonder(sc)
    if nom is None:
        print("❌ Aucun canal n'entend le son "
              "du PC. Vérifie que le son joue "
              "bien et recommence.")
        return 1
    FICHIER_SOURCE.write_text(nom + "\n",
                              encoding="utf-8")
    print(f"✅ Le bon canal : « {nom} » "
          f"(niveau {niveau:.4f})")
    print("   Je l'ai écrit dans "
          "source_sonore.txt — l'enregistreur "
          "du spectacle écoutera celui-là.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
