# -*- coding: utf-8 -*-
"""
interprete_sonore.py — la brique 2 d'Agent 3 : l'interprète.

Le calculateur mesure. L'interprète, lui, INTERPRÈTE le son sans
l'entendre : il suit des MEMBRES dans le temps — la gorge basse qui
tient le fond, la voix qui chante, la voix qui fait le rythme —,
leurs entrées, leurs gestes, la respiration du groupe, la dynamique.
Il raconte le son comme une scène qui se déroule, pour qu'un
tisserand puisse l'interpréter à son tour.

Entrée : une suite de fenêtres déjà mesurées, dans l'ordre :
  {"temps": secondes, "voix_probable": {"frequence": Hz, "note": {...}} ou None,
   "couches": {...} (sortie du décompositeur, peut être vide),
   "mesures": {"intensite": 0..1, "flux": ...}}
Sortie : {"evenements": [ {temps, sorte, texte} ], "recit": le texte}
"""

SEUIL_GORGE_HZ = 140.0     # en dessous : la voix porte le fond
SILENCE_INTENSITE = 0.10   # en dessous : le groupe respire
MONTEE = 1.25              # rapport d'intensité qui compte comme un élan


def _mmss(t):
    t = int(round(t))
    return f"{t // 60}:{t % 60:02d}"


def _nom_note(vp):
    n = (vp or {}).get("note") or {}
    return f"{n.get('nom', '?')}{n.get('octave', '')}"


def interpreter(fenetres):
    evenements = []

    def noter(t, sorte, texte):
        evenements.append({"temps": round(float(t), 1), "sorte": sorte,
                           "texte": texte})

    gorge = None          # {"note": str, "freq": float, "depuis": t}
    chant = None          # {"note": str, "freq": float, "depuis": t}
    rythme = False
    silence_depuis = None
    intensites = []       # pour la dynamique
    dernier_elan = -100.0

    for f in fenetres:
        t = float(f.get("temps", 0.0))
        vp = f.get("voix_probable") or None
        couches = f.get("couches") or {}
        mesures = f.get("mesures") or {}
        intensite = float(mesures.get("intensite") or 0.0)
        intensites.append(intensite)
        freq = float(vp["frequence"]) if vp and vp.get("frequence") else None
        voix_couche = couches.get("voix") if isinstance(
            couches.get("voix"), dict) else None

        # --- Le silence : la respiration du groupe ---
        if intensite < SILENCE_INTENSITE:
            if silence_depuis is None:
                silence_depuis = t
            gorge = None
            chant = None
            continue
        if silence_depuis is not None:
            noter(t, "respiration",
                  "le groupe respire — le son revient après un silence")
            silence_depuis = None

        # --- La gorge basse : la voix qui tient le fond ---
        if freq is not None and freq <= SEUIL_GORGE_HZ:
            nom = _nom_note(vp)
            if gorge is None:
                gorge = {"note": nom, "freq": freq, "depuis": t}
                noter(t, "gorge",
                      f"la gorge basse entre en {nom} et tient le fond — "
                      "c'est une voix, pas un instrument")
            elif nom != gorge["note"]:
                noter(t, "gorge",
                      f"la gorge basse glisse de {gorge['note']} à {nom}")
                gorge = {"note": nom, "freq": freq, "depuis": t}
        elif couches.get("basses") and gorge is None:
            gorge = {"note": "grave", "freq": 0.0, "depuis": t}
            noter(t, "gorge", "les basses portent le fond")
        elif freq is not None and freq > SEUIL_GORGE_HZ and gorge is not None:
            noter(t, "gorge", "la gorge basse se retire")
            gorge = None

        # --- La voix qui chante ---
        freq_chant = None
        nom_chant = None
        if voix_couche:
            freq_chant = voix_couche.get("frequence")
            nom_chant = voix_couche.get("note")
        elif freq is not None and freq > SEUIL_GORGE_HZ:
            freq_chant = freq
            nom_chant = _nom_note(vp)
        if freq_chant:
            if chant is None:
                chant = {"note": nom_chant, "freq": float(freq_chant),
                         "depuis": t}
                noter(t, "chant",
                      f"une voix chante au-dessus, autour de {nom_chant}")
            elif nom_chant != chant["note"]:
                monte = float(freq_chant) > chant["freq"]
                noter(t, "chant",
                      f"la voix {'monte' if monte else 'descend'} "
                      f"vers {nom_chant}")
                chant = {"note": nom_chant, "freq": float(freq_chant),
                         "depuis": t}
        elif chant is not None and freq is not None:
            noter(t, "chant", "la voix qui chantait se tait")
            chant = None

        # --- La voix qui fait le rythme ---
        frappes = couches.get("frappes")
        if frappes and not rythme:
            rythme = True
            noter(t, "rythme",
                  "une voix fait le rythme — des frappes régulières, "
                  "le beatbox porte l'édifice")
        elif not frappes and rythme:
            rythme = False
            noter(t, "rythme", "la voix-rythme lâche le temps")

        # --- La dynamique : les élans du groupe ---
        if len(intensites) >= 4 and t - dernier_elan >= 12.0:
            avant = sum(intensites[-4:-2]) / 2.0
            apres = sum(intensites[-2:]) / 2.0
            if avant > 0.05 and apres / avant >= MONTEE:
                noter(t, "dynamique", "le groupe enfle, l'énergie monte")
                dernier_elan = t
            elif apres > 0.05 and avant / apres >= MONTEE:
                noter(t, "dynamique", "le groupe se retire, l'énergie tombe")
                dernier_elan = t

    lignes = [f"{_mmss(e['temps'])} — {e['texte']}" for e in evenements]
    return {"evenements": evenements, "recit": "\n".join(lignes)}
