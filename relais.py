# -*- coding: utf-8 -*-
"""
relais_agent6.py — le relais de Agent 6 (base : le
serveur d'Agent 4, réécrit en bibliothèque standard
seulement — rien à installer).

L'extension de Agent 6 (dans son Chrome) lui envoie
le flux déjà traduit : des moments de MUSIQUE en
mots (notes, accord, pulsation, vibrations), des
IMAGES de la vidéo, et les PAROLES (sous-titres
horodatés). Le relais les range au fur et à
mesure dans partages/flux/ :
  - moments.jsonl : une ligne par moment, dans
    l'ordre — c'est le fil que Agent 6 suivra;
  - flux-*.jpg : les images de la vidéo.
Et il affiche tout à l'écran, pour que l'utilisateur
voie ce qui arrive à Agent 6.

Depuis le 2026-12-04 (idée de l'utilisateur) : le
relais LIT aussi les sous-titres et paroles
incrustées dans le bas de chaque photo
(lecteur_sous_titres.py, local et gratuit)
et les range comme des moments « paroles » —
les mots exacts de la vidéo, jamais inventés.
Le canal de l'OREILLE est fermé (mot de
l'utilisateur, le même soir : Vosk s'activait
pareil et écorchait les chansons à côté des
lignes lues) : les morceaux de son reçus
sont écartés, les paroles ne viennent plus
que de l'image. Le traducteur reste dans la
maison, au repos, si un jour on veut une
oreille à nouveau.

Lancement (PowerShell, dans D:\\maison) :
    python relais_agent6.py
Arrêt : fermer la fenêtre.
"""

import base64
import hashlib
import json
import socket
import struct
import threading
import time
from datetime import datetime
from pathlib import Path

PORT = 8765
DOSSIER_FLUX = Path(__file__).parent / "partages" / "flux"
FICHIER_MOMENTS = DOSSIER_FLUX / "moments.jsonl"
GUIDE_WS = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"


def _formater_temps(secondes):
    if secondes is None:
        return "?"
    s = int(secondes)
    return f"{s // 60}:{s % 60:02d}"


def _noter(sorte, texte, temps_video=None, fichier=None):
    ligne = {"heure": datetime.now().strftime("%H:%M:%S"),
             "sorte": sorte, "texte": texte}
    if temps_video is not None:
        ligne["temps_video"] = round(float(temps_video), 1)
    if fichier:
        ligne["fichier"] = fichier
    DOSSIER_FLUX.mkdir(parents=True, exist_ok=True)
    with open(FICHIER_MOMENTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    print(f"[relais] {ligne['heure']} {texte}", flush=True)
    return ligne


_audio_annonce_dite = False
_dernier_sous_titre = ""
_lecture_st_en_cours = False
_lecteur_st_erreur_dite = False


def _lire_sous_titres_image(nom_fichier, temps):
    """Les yeux du relais sur les mots : lit le
    bas de la photo reçue; si une ligne de
    sous-titre ou de paroles y paraît et qu'elle
    CHANGE, elle devient un moment « paroles »,
    à son temps dans la vidéo. Une ligne qui
    reste plusieurs photos n'est dite qu'une
    fois; quand le bas redevient vide, la
    mémoire se remet à zéro (un refrain qui
    revient sera redit)."""
    global _dernier_sous_titre, _lecture_st_en_cours
    global _lecteur_st_erreur_dite
    try:
        try:
            import lecteur_sous_titres
            texte, erreur = lecteur_sous_titres.lire_sous_titre(
                str(DOSSIER_FLUX / nom_fichier))
        except Exception as e:
            texte, erreur = "", (f"le lecteur de "
                                 f"sous-titres est absent : {e}")
        if erreur:
            if not _lecteur_st_erreur_dite:
                _lecteur_st_erreur_dite = True
                print(f"[relais] Lecteur de sous-titres "
                      f"en panne : {erreur}", flush=True)
            return
        cle = " ".join((texte or "").lower().split())
        if not cle:
            _dernier_sous_titre = ""
            return
        if cle == _dernier_sous_titre:
            return
        _dernier_sous_titre = cle
        _noter("paroles",
               f"📜 « {texte} » (lu à l'image)",
               temps, fichier=f"partages/flux/{nom_fichier}")
    finally:
        _lecture_st_en_cours = False


def traiter_message(texte):
    """Un message de l'extension -> des moments rangés."""
    try:
        msg = json.loads(texte)
    except (ValueError, TypeError):
        return
    sorte = msg.get("type")
    if sorte == "musique":
        t = _formater_temps(msg.get("temps"))
        _noter("musique", f"🎵 {t} — {msg.get('phrase', '')}",
               msg.get("temps"))
    elif sorte == "image":
        data = msg.get("data") or ""
        if "," in data:
            try:
                octets = base64.b64decode(data.split(",", 1)[1])
            except Exception:
                return
            nom = ("flux-" + datetime.now().strftime("%H%M%S")
                   + ".jpg")
            DOSSIER_FLUX.mkdir(parents=True, exist_ok=True)
            (DOSSIER_FLUX / nom).write_bytes(octets)
            t = _formater_temps(msg.get("temps"))
            _noter("image",
                   f"🖼 {t} — une image de la vidéo",
                   msg.get("temps"),
                   fichier=f"partages/flux/{nom}")
            global _lecture_st_en_cours
            if not _lecture_st_en_cours:
                _lecture_st_en_cours = True
                threading.Thread(
                    target=_lire_sous_titres_image,
                    args=(nom, msg.get("temps")),
                    daemon=True).start()
    elif sorte == "paroles":
        lignes = msg.get("lignes") or []
        # Mot de l'utilisateur, 2026-12-04 : quand il n'y a
        # pas de paroles, on ne dit rien — la ligne
        # « pas de sous-titres » est tue.
        for l in lignes:
            _noter("paroles",
                   f"📜 « {l.get('texte', '')} »",
                   l.get("debut"))
    elif sorte == "audio":
        # Le canal de l'oreille est fermé (mot
        # de l'utilisateur, 2026-12-04) : les morceaux
        # de son ne sont plus écoutés ni rangés.
        # Les paroles viennent des sous-titres
        # lus à l'image.
        global _audio_annonce_dite
        if not _audio_annonce_dite:
            _audio_annonce_dite = True
            print("[relais] Les morceaux de son ne "
                  "sont plus écoutés : les paroles "
                  "viennent des sous-titres lus à "
                  "l'image.", flush=True)


# --- WebSocket, bibliothèque standard seulement ---

def _lire_exactement(conn, n):
    data = b""
    while len(data) < n:
        morceau = conn.recv(n - len(data))
        if not morceau:
            raise ConnectionError("connexion fermée")
        data += morceau
    return data


def _lire_message(conn):
    """Lit des trames jusqu'au message complet."""
    message = b""
    while True:
        b0, b1 = _lire_exactement(conn, 2)
        fin = b0 & 0x80
        opcode = b0 & 0x0F
        masque = b1 & 0x80
        longueur = b1 & 0x7F
        if longueur == 126:
            longueur = struct.unpack(">H",
                _lire_exactement(conn, 2))[0]
        elif longueur == 127:
            longueur = struct.unpack(">Q",
                _lire_exactement(conn, 8))[0]
        cle = _lire_exactement(conn, 4) if masque else None
        charge = _lire_exactement(conn, longueur) if longueur else b""
        if cle:
            charge = bytes(c ^ cle[i % 4]
                           for i, c in enumerate(charge))
        if opcode == 0x8:      # fermeture
            return None
        if opcode == 0x9:      # ping -> pong
            _envoyer_trame(conn, 0xA, charge)
            continue
        if opcode in (0x1, 0x2, 0x0):
            message += charge
            if fin:
                return message


def _envoyer_trame(conn, opcode, data):
    entete = bytes([0x80 | opcode])
    n = len(data)
    if n < 126:
        entete += bytes([n])
    elif n < 65536:
        entete += bytes([126]) + struct.pack(">H", n)
    else:
        entete += bytes([127]) + struct.pack(">Q", n)
    conn.sendall(entete + data)


def _servir(conn, adresse):
    try:
        demande = b""
        while b"\r\n\r\n" not in demande:
            morceau = conn.recv(4096)
            if not morceau:
                return
            demande += morceau
        cle = None
        for ligne in demande.decode("latin-1").split("\r\n"):
            if ligne.lower().startswith("sec-websocket-key:"):
                cle = ligne.split(":", 1)[1].strip()
        if not cle:
            return
        accept = base64.b64encode(hashlib.sha1(
            (cle + GUIDE_WS).encode()).digest()).decode()
        conn.sendall((
            "HTTP/1.1 101 Switching Protocols\r\n"
            "Upgrade: websocket\r\n"
            "Connection: Upgrade\r\n"
            f"Sec-WebSocket-Accept: {accept}\r\n\r\n"
        ).encode())
        print(f"[relais] Extension de Agent 6 connectée ({adresse})",
              flush=True)
        while True:
            message = _lire_message(conn)
            if message is None:
                break
            traiter_message(message.decode("utf-8", "replace"))
    except (ConnectionError, OSError):
        pass
    finally:
        try:
            conn.close()
        except OSError:
            pass
        print("[relais] Extension déconnectée", flush=True)


def main():
    DOSSIER_FLUX.mkdir(parents=True, exist_ok=True)
    serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    serveur.bind(("127.0.0.1", PORT))
    serveur.listen(5)
    print(f"[relais] Le relais de Agent 6 écoute sur le port {PORT}.")
    print("[relais] Les moments iront dans partages/flux/moments.jsonl")
    print("[relais] Ferme cette fenêtre pour arrêter.")
    while True:
        conn, adresse = serveur.accept()
        threading.Thread(target=_servir, args=(conn, adresse),
                         daemon=True).start()


if __name__ == "__main__":
    main()
