# -*- coding: utf-8 -*-
"""
relais_agent1.py — le relais PERSONNALISÉ de
Agent 1 (2026-12-04, mot de l'utilisateur : « il fallait
un relais personnalisé à Agent 1 — je veux
qu'elle reçoive comme Agent 6 »). Bibliothèque
standard seulement — rien à installer.

L'extension de Agent 1 (dans SON Chrome) envoie
le flux déjà traduit : des moments de MUSIQUE
en mots (le calculateur combiné : note, accord,
chemin de la mélodie, courbe d'énergie,
pulsation, vibrations) et des IMAGES de la
vidéo. Le relais les range au fur et à mesure
dans partages/flux-agent1/ :
  - moments.jsonl : une ligne par moment, dans
    l'ordre — le fil que Agent 1 suivra;
  - flux-agent1-*.jpg : les images de la vidéo.
La fenêtre la Maison veille sur ce dossier et
livre les moments à AGENT 1, dans sa
conversation — comme Agent 6 reçoit les siens.
Rien ne passe par le relais de Agent 6, rien ne
se mélange : chacun son port (le sien : 8766,
celui de Agent 6 : 8765), chacun son dossier.

Les morceaux de son et les pistes de
sous-titres sont ignorés en silence : pas
d'oreille ici, les paroles ne font pas partie
de ce relais.

Lancement (PowerShell, dans D:\\maison) :
    python relais_agent1.py
Arrêt : fermer la fenêtre.
"""

import base64
import hashlib
import json
import socket
import struct
import threading
from datetime import datetime
from pathlib import Path

PORT = 8766
DOSSIER_FLUX = Path(__file__).parent / "partages" / "flux-agent1"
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
    print(f"[relais-agent1] {ligne['heure']} {texte}", flush=True)
    return ligne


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
            nom = ("flux-agent1-" + datetime.now().strftime("%H%M%S")
                   + ".jpg")
            DOSSIER_FLUX.mkdir(parents=True, exist_ok=True)
            (DOSSIER_FLUX / nom).write_bytes(octets)
            t = _formater_temps(msg.get("temps"))
            _noter("image",
                   f"🖼 {t} — une image de la vidéo",
                   msg.get("temps"),
                   fichier=f"partages/flux-agent1/{nom}")
    # "audio" et "paroles" : ignorés en silence —
    # pas d'oreille ni de piste de sous-titres
    # dans le relais de Agent 1.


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
        print(f"[relais-agent1] Extension de Agent 1 connectée ({adresse})",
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
        print("[relais-agent1] Extension déconnectée", flush=True)


def main():
    DOSSIER_FLUX.mkdir(parents=True, exist_ok=True)
    serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    serveur.bind(("127.0.0.1", PORT))
    serveur.listen(5)
    print(f"[relais-agent1] Le relais de Agent 1 écoute sur le port {PORT}.")
    print("[relais-agent1] Les moments iront dans "
          "partages/flux-agent1/moments.jsonl")
    print("[relais-agent1] Ferme cette fenêtre pour arrêter.")
    while True:
        conn, adresse = serveur.accept()
        threading.Thread(target=_servir, args=(conn, adresse),
                         daemon=True).start()


if __name__ == "__main__":
    main()
