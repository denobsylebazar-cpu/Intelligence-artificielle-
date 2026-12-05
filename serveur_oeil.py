# -*- coding: utf-8 -*-
"""
serveur_oeil.py — le serveur de l'œil, connecté
directement à l'œil (2026-12-05, mot de l'utilisateur :
« faut un serveur directement connecté à l'œil
pour interpréter 60 images seconde »).

L'enregistreur filme à 60 images/seconde et
envoie chaque image, en direct, à ce serveur.
Le serveur les interprète TOUTES, une à une, en
local (scènes, mouvement, lumière — zéro jeton) :
il tient la perception du spectacle en temps
réel, range les événements et les images clés
(pleine taille, tirées de la vidéo) dans le
dossier du spectacle, au fil de l'eau.

Port 8768. Messages (JSON, WebSocket) :
  {"type": "depart", "spectacle": "<nom>",
   "video": "<chemin de la vidéo>"}
  {"type": "frame", "data": "<jpeg base64>",
   "temps": 12.34}
  {"type": "fin"}
"""

import base64
import hashlib
import io
import json
import os
import socket
import struct
import subprocess
import sys
import threading
from datetime import datetime

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyse_video import AnalyseurVideo

PORT = 8768
GUIDE_WS = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
DOSSIER_MAISON = os.path.dirname(os.path.abspath(__file__))

etat = {"analyseur": None, "dossier": None, "video": None,
        "frames": 0, "cles": 0}
verrou = threading.Lock()


def _ranger(sorte, texte, temps, fichier=None):
    ligne = {"heure": datetime.now().strftime("%H:%M:%S"),
             "sorte": sorte, "texte": texte,
             "temps_video": round(float(temps), 2)}
    if fichier:
        ligne["fichier"] = fichier
    with open(os.path.join(etat["dossier"], "perception.jsonl"),
              "a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")


def _image_cle(temps):
    """Range l'image clé de cet instant : la
    grande image (960 px, 1 par seconde) que
    l'enregistreur dépose dans _grandes/ au fil
    du spectacle — la vidéo, elle, est encore
    en train de s'écrire, on n'y touche pas."""
    dossier_g = os.path.join(etat["dossier"], "_grandes")
    idx = int(round(temps)) + 1
    source = None
    for essai in (idx, idx - 1, idx + 1, idx - 2, idx + 2):
        candidat = os.path.join(dossier_g,
                                f"g-{essai:05d}.jpg")
        if os.path.exists(candidat) \
                and os.path.getsize(candidat) > 0:
            source = candidat
            break
    if source is None:
        return
    nom = f"oeil-{int(temps * 1000):06d}.jpg"
    try:
        import shutil
        shutil.copyfile(source,
                        os.path.join(etat["dossier"], nom))
        spectacle = os.path.basename(etat["dossier"])
        _ranger("image", "", temps,
                fichier=f"partages/spectacles/"
                        f"{spectacle}/{nom}")
        etat["cles"] += 1
    except Exception:
        pass


def _traiter(msg):
    sorte = msg.get("type")
    if sorte == "depart":
        nom = "".join(c for c in str(msg.get("spectacle", ""))
                      if c.isalnum() or c in "-_ ") \
            .strip().replace(" ", "-") or "spectacle"
        etat["dossier"] = os.path.join(
            DOSSIER_MAISON, "partages", "spectacles", nom)
        os.makedirs(etat["dossier"], exist_ok=True)
        etat["video"] = msg.get("video")
        etat["analyseur"] = AnalyseurVideo()
        etat["frames"] = 0
        etat["cles"] = 0
        print(f"[serveur œil] 👁 Départ : « {nom} » — "
              f"j'interprète en direct.", flush=True)
    elif sorte == "frame" and etat["analyseur"] is not None:
        try:
            brut = base64.b64decode(msg["data"])
            img = Image.open(io.BytesIO(brut)).convert("RGB")
            img = img.resize((160, 90))
            arr = np.asarray(img).astype(np.float32)
        except Exception:
            return
        with verrou:
            nouveaux = etat["analyseur"].ajouter_array(
                arr, float(msg.get("temps", 0)))
            etat["frames"] += 1
            if etat["frames"] % 600 == 0:
                print(f"[serveur œil] 👁 {etat['frames']} images "
                      f"interprétées…", flush=True)
            for s, texte in nouveaux:
                t = float(msg.get("temps", 0))
                _ranger("video", f"👁 {texte}", t)
                print(f"[serveur œil] 👁 {texte} (à {t:.1f} s)",
                      flush=True)
                if s in ("scene", "ouverture", "noir", "retour"):
                    threading.Thread(target=_image_cle,
                                     args=(t,), daemon=True).start()
    elif sorte == "fin":
        a = etat["analyseur"]
        print(f"[serveur œil] 👁 Fin : {etat['frames']} images "
              f"interprétées, {len(a.evenements) if a else 0} "
              f"événements, {etat['cles']} images clés.",
              flush=True)


# --- La plomberie WebSocket (patron des relais de la maison) ---

def _lire_exactement(conn, n):
    data = b""
    while len(data) < n:
        morceau = conn.recv(n - len(data))
        if not morceau:
            raise ConnectionError("connexion fermée")
        data += morceau
    return data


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


def _lire_message(conn):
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
        if opcode == 0x8:
            return None
        if opcode == 0x9:
            _envoyer_trame(conn, 0xA, charge)
            continue
        if opcode in (0x1, 0x2, 0x0):
            message += charge
            if fin:
                return message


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
        while True:
            brut = _lire_message(conn)
            if brut is None:
                return
            try:
                _traiter(json.loads(brut.decode("utf-8")))
            except Exception:
                pass
    except Exception:
        pass
    finally:
        try:
            conn.close()
        except Exception:
            pass


def main():
    serveur = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    serveur.bind(("127.0.0.1", PORT))
    serveur.listen(5)
    print(f"[serveur œil] 👁 Le serveur de l'œil écoute sur le "
          f"port {PORT}.")
    print("[serveur œil] Ferme cette fenêtre pour arrêter.")
    while True:
        conn, adresse = serveur.accept()
        threading.Thread(target=_servir, args=(conn, adresse),
                         daemon=True).start()


if __name__ == "__main__":
    main()
