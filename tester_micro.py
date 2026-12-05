# -*- coding: utf-8 -*-
"""
tester_micro.py — est-ce que la maison entend le MICRO de la pièce ?

Le testeur d'oreille ouvrait chaque canal comme un haut-parleur
(boucle) ; un micro, lui, s'ouvre comme un micro. Ce test-ci trouve
le microphone, l'écoute 5 secondes en affichant son niveau en
direct, et dit le verdict : parle pendant qu'il roule.
"""

import math
import warnings

warnings.filterwarnings("ignore")

import soundcard as sc


def niveau(bloc):
    try:
        vals = [float(v) for v in bloc.flatten()]
    except Exception:
        vals = [float(v) for v in bloc]
    if not vals:
        return 0.0
    return math.sqrt(sum(v * v for v in vals) / len(vals))


def main():
    micros = sc.all_microphones(include_loopback=False)
    print("Microphones trouvés :")
    choix = None
    for m in micros:
        print(f"  - {m.name}")
        if choix is None and "micro" in m.name.lower():
            choix = m
    if choix is None and micros:
        choix = micros[0]
    if choix is None:
        print("Aucun microphone vu par le système.")
        return
    print(f"\nJ'écoute : {choix.name}")
    print("Parle maintenant, pendant 5 secondes…")
    meilleur = 0.0
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        with choix.recorder(samplerate=44100, channels=1) as rec:
            for i in range(10):
                bloc = rec.record(numframes=22050)
                n = niveau(bloc)
                meilleur = max(meilleur, n)
                barre = "█" * min(40, int(n * 200))
                print(f"  {(i + 1) * 0.5:.1f} s : {n:.4f} {barre}")
    if meilleur >= 0.01:
        print(f"\n✅ Le micro entend — niveau jusqu'à {meilleur:.4f}. "
              "La maison peut t'entendre.")
    elif meilleur > 0.0:
        print(f"\n🟡 Le micro capte un souffle très faible "
              f"({meilleur:.4f}) — parle plus près ou plus fort, "
              "ou monte le niveau du micro dans Windows.")
    else:
        print("\n❌ Silence total du micro — il est muet quelque part "
              "(bouton, panneau Son, ou pilote).")


if __name__ == "__main__":
    main()
