# -*- coding: utf-8 -*-
"""
analyseur_vocal.py — l'analyseur vocal : il suit les VOIX.

L'oreille mesure, l'interprète raconte la scène ; l'analyseur vocal,
lui, suit les voix elles-mêmes, chacune comme un membre : la gorge
qui tient le fond, la voix qui chante, la voix haute — et il repère
la voix qui fait le rythme quand elle tient seule. Il lit les
fenêtres du spectacle (les mêmes que l'interprète) et produit les
portraits des voix : quand elles entrent, où elles se tiennent,
jusqu'où elles montent.

Sa limite, dite franchement : il suit les voix, il ne lit pas les
mots. Les paroles restent aux sous-titres.
"""

SEUIL_GORGE = 140.0      # Hz : en dessous, c'est la gorge
SEUIL_HAUTE = 500.0      # Hz : au dessus, la voix haute


def _bande(freq):
    if freq is None:
        return None
    if freq <= SEUIL_GORGE:
        return "gorge"
    if freq > SEUIL_HAUTE:
        return "haute"
    return "chante"


ROLE = {
    "gorge": "la gorge — la fondation",
    "chante": "la voix qui chante",
    "haute": "la voix haute",
}


def _nom_note(note):
    if isinstance(note, dict):
        if note.get("nom") is None:
            return None
        if note.get("octave") is not None:
            return f"{note['nom']}{note['octave']}"
        return note["nom"]
    return note


def analyser_fenetres(fenetres):
    """fenetres : [{debut, voix_probable, voix, frappes, intensite}]
    -> {evenements, portraits, recit}"""
    evenements = []
    membres = {}   # bande -> {depuis, notes, total}

    def mmss(t):
        t = int(round(t))
        return f"{t // 60}:{t % 60:02d}"

    def noter(t, texte):
        evenements.append({"temps": round(float(t), 1), "texte": texte})

    presentes = set()
    for f in fenetres:
        t = f["debut"]
        vp = f.get("voix_probable") or {}
        freq = vp.get("frequence")
        bande = _bande(freq)
        if bande is None and f.get("voix"):
            bande = _bande(f["voix"].get("frequence"))
            freq = f["voix"].get("frequence")
        actuelles = set()
        if bande:
            actuelles.add(bande)
            m = membres.setdefault(
                bande, {"depuis": t, "notes": [], "total": 0.0})
            nom = _nom_note(vp.get("note"))
            if nom:
                m["notes"].append((nom, freq))
            m["total"] += 6.0
            if bande not in presentes:
                noter(t, f"{ROLE[bande]} entre"
                         + (f" autour de {nom}" if nom else ""))
        # La voix qui fait le rythme, seule : des frappes, et aucune
        # voix mélodique par-dessus.
        if f.get("frappes") and not actuelles:
            if "rythme" not in presentes:
                noter(t, "la voix qui fait le rythme tient seule — "
                         "c'est un membre, pas un instrument")
                presentes.add("rythme")
            actuelles.add("rythme")
        presentes = actuelles

    portraits = {}
    for bande, m in membres.items():
        notes = m["notes"]
        if notes:
            triees = sorted(notes, key=lambda nf: nf[1])
            etendue = f"de {triees[0][0]} à {triees[-1][0]}"
        else:
            etendue = "—"
        portraits[bande] = {
            "role": ROLE[bande],
            "depuis": m["depuis"],
            "duree_s": m["total"],
            "notes": [n for n, _ in notes],
            "etendue": etendue,
        }
    lignes = [f"{mmss(e['temps'])} — {e['texte']}" for e in evenements]
    for bande in ("gorge", "chante", "haute"):
        if bande in portraits:
            p = portraits[bande]
            lignes.append(
                f"Portrait — {p['role']} : présente {int(p['duree_s'])} s, "
                f"notes {p['etendue']}.")
    return {"evenements": evenements, "portraits": portraits,
            "recit": "\n".join(lignes)}
