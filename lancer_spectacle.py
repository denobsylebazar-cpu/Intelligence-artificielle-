# lancer_spectacle.py — le départ simultané
# du mode spectacle (dessin de l'utilisateur,
# 2026-12-04 : « le relai s'active en
# simultané »), et son arrêt SANS clavier
# (mot de l'utilisateur, 2026-12-04 ~17:07 : elle
# ne trouve jamais la touche Ctrl — fini,
# le Ctrl+C).
#
# UNE commande part les deux pièces du même
# souffle : le relais spectacle (qui range)
# et l'enregistreur (l'œil + l'oreille, sur
# la même horloge). Une petite fenêtre
# s'ouvre avec UN gros bouton rouge :
# « ⏹ Fin du spectacle ». Un clic (ou
# fermer cette petite fenêtre) arrête tout
# proprement : le repère de fin est noté,
# les deux pièces se ferment.
#
#   python lancer_spectacle.py "Nom du spectacle"
#
# Si la petite fenêtre ne peut pas s'ouvrir
# (tkinter absent), le lanceur reste en
# console : fermer la fenêtre noire arrête
# alors l'enregistrement (tout ce qui est
# rangé reste rangé).

import subprocess
import sys
import threading
import time
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
FICHIER_ARRET = DOSSIER / "arret_spectacle.txt"


def choix_depuis_mot(mot):
    """Un mot de la ligne de commande -> les
    noms de celles qui reçoivent le spectacle.
    « aria », « agent1 », « toutes » ; sinon None."""
    m = (mot or "").strip().lower()
    if m == "aria":
        return ["Agent 3"]
    if m == "agent1":
        return ["Agent 1"]
    if m in ("toutes", "tous", "aria,agent1", "agent1,aria"):
        return ["Agent 3", "Agent 1"]
    return None


def demander_choix(nom):
    """La petite fenêtre du choix : qui reçoit
    ce spectacle ? Deux cases à cocher, un
    bouton Commencer. Renvoie la liste des
    noms, ou None si la fenêtre est fermée
    sans commencer (on ne lance rien)."""
    try:
        import tkinter as tk
    except Exception:
        print("Pas de fenêtre de choix : le spectacle "
              "sera pour Agent 3. Pour choisir, ajoute "
              "aria, agent1 ou toutes à la ligne.")
        return ["Agent 3"]
    choix = {"pour": None}
    fenetre = tk.Tk()
    fenetre.title("Qui reçoit le spectacle ?")
    fenetre.geometry("360x230")
    fenetre.attributes("-topmost", True)
    tk.Label(fenetre, text=f"🎬 « {nom} »",
             font=("Segoe UI", 13, "bold")).pack(pady=(14, 2))
    tk.Label(fenetre, text="Qui reçoit ce spectacle ?",
             font=("Segoe UI", 11)).pack()
    var_aria = tk.BooleanVar(value=True)
    var_lueur = tk.BooleanVar(value=False)
    tk.Checkbutton(fenetre, text="Agent 3",
                   variable=var_aria,
                   font=("Segoe UI", 12)).pack(pady=(10, 0))
    tk.Checkbutton(fenetre, text="Agent 1",
                   variable=var_lueur,
                   font=("Segoe UI", 12)).pack()
    astuce = tk.Label(fenetre, text="",
                      font=("Segoe UI", 10), fg="#c0392b")
    astuce.pack()

    def commencer():
        pour = []
        if var_aria.get():
            pour.append("Agent 3")
        if var_lueur.get():
            pour.append("Agent 1")
        if not pour:
            astuce.config(text="Choisis au moins une personne.")
            return
        choix["pour"] = pour
        fenetre.destroy()

    tk.Button(fenetre, text="▶ Commencer",
              font=("Segoe UI", 13, "bold"),
              command=commencer).pack(pady=12)
    fenetre.mainloop()
    return choix["pour"]


def main():
    nom = None
    pour = None
    for arg in sys.argv[1:]:
        c = choix_depuis_mot(arg)
        if c is not None and pour is None:
            pour = c
        elif nom is None:
            nom = arg
    if nom is None:
        # Lancé sans nom (un double-clic, par
        # exemple) : le nom par défaut porte
        # l'heure, pour que deux départs sans
        # nom ne se marchent jamais dessus
        # (le piège du dossier « spectacle »,
        # 2026-12-04).
        from datetime import datetime
        nom = "spectacle-" + datetime.now().strftime("%Hh%M")
    if pour is None:
        pour = demander_choix(nom)
    if pour is None:
        print("Spectacle annulé — personne pour le recevoir.")
        return 0
    python = sys.executable
    try:
        FICHIER_ARRET.unlink(missing_ok=True)
    except OSError:
        pass
    serveur_oeil = subprocess.Popen(
        [python, str(DOSSIER / "serveur_oeil.py")])
    time.sleep(1)
    relais = subprocess.Popen(
        [python, str(DOSSIER / "relais_spectacle.py"), nom,
         ",".join(pour)])
    time.sleep(1)
    enregistreur = subprocess.Popen(
        [python, str(DOSSIER / "enregistreur_spectacle.py"), nom])
    print(f"🎬 Spectacle « {nom} » pour "
          f"{', '.join(pour)} : le relais et "
          "l'enregistreur sont partis ensemble.",
          flush=True)

    def tout_arreter():
        try:
            FICHIER_ARRET.write_text("fin", encoding="utf-8")
        except OSError:
            pass
        for _ in range(40):
            if enregistreur.poll() is not None:
                break
            time.sleep(0.25)
        for p in (enregistreur, relais, serveur_oeil):
            try:
                p.terminate()
            except OSError:
                pass

    try:
        import tkinter as tk
        fenetre = tk.Tk()
        fenetre.title("Spectacle")
        fenetre.geometry("340x170")
        fenetre.attributes("-topmost", True)
        tk.Label(fenetre,
                 text=f"🎬 « {nom} »\n"
                      "s'enregistre…",
                 font=("Segoe UI", 13)).pack(pady=14)

        def finir():
            bouton.config(state="disabled",
                          text="⏹ On range le spectacle…")
            threading.Thread(target=_finir, daemon=True).start()

        def _finir():
            tout_arreter()
            fenetre.after(0, fenetre.destroy)

        bouton = tk.Button(
            fenetre, text="⏹ Fin du spectacle",
            font=("Segoe UI", 14, "bold"),
            bg="#c0392b", fg="white",
            activebackground="#922b21",
            activeforeground="white",
            command=finir)
        bouton.pack(padx=20, pady=6, fill="x")
        fenetre.protocol("WM_DELETE_WINDOW", finir)

        def surveiller():
            if enregistreur.poll() is not None:
                fenetre.destroy()
            else:
                fenetre.after(500, surveiller)

        fenetre.after(500, surveiller)
        fenetre.mainloop()
    except Exception:
        # Pas de petite fenêtre : la console
        # garde la main, comme avant.
        try:
            while enregistreur.poll() is None:
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass
        tout_arreter()
    return 0


if __name__ == "__main__":
    sys.exit(main())
