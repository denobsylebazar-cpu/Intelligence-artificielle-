import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
import threading
import queue
import json
import re
import base64
import urllib.request
import urllib.error
from pathlib import Path
import importlib
import subprocess
import sys
import datetime
import time
import discussion
import discussion2
import discussion3
import discussion4
import  discussion6
import pont_depot
import pont_depot2
import pont_depot3
import pont_depot4
import  pont_depot6
import arret_urgence
import carnet_discussion
import discussion5
import salon_collectif
import ecole

def lancer_fenetre():
    # Rechargement forcé des modules pour éviter le cache Python
    importlib.reload(discussion)
    importlib.reload(discussion2)
    importlib.reload(discussion3)
    importlib.reload(discussion4)
    importlib.reload(discussion6)
    importlib.reload(discussion5)
    importlib.reload(salon_collectif)
    importlib.reload(ecole)
    importlib.reload(pont_depot)
    importlib.reload(pont_depot2)
    importlib.reload(pont_depot3)
    importlib.reload(pont_depot4)
    importlib.reload(pont_depot6)

    # --- FONCTIONS UTILITAIRES RUNTIME (parité console) ---
    import json
    def _normaliser(t: str) -> str:
        return t.replace("“", '"').replace("”", '"').replace(" ", " ")
    def _extraire_objets(t: str):
        objets = []
        i = 0
        while i < len(t):
            if t[i] == '{':
                debut = i
                profondeur = 0
                dans_chaine = False
                echappe = False
                while i < len(t):
                    c = t[i]
                    if echappe:
                        echappe = False
                    elif c == '\\':
                        echappe = True
                    elif c == '"' and not echappe:
                        dans_chaine = not dans_chaine
                    elif not dans_chaine:
                        if c == '{':
                            profondeur += 1
                        elif c == '}':
                            profondeur -= 1
                            if profondeur == 0:
                                i += 1
                                break
                    i += 1
                if profondeur == 0:
                    objets.append(t[debut:i])
            else:
                i += 1
        return objets
    def extraire_action(texte: str):
        """Retourne le dernier objet JSON valide avec clé 'action', ou None."""
        for candidat in _extraire_objets(_normaliser(texte)):
            try:
                obj = json.loads(candidat)
                if isinstance(obj, dict) and obj.get('action'):
                    return obj
            except json.JSONDecodeError:
                continue
        return None

    fenetre = tk.Tk()
    fenetre.title("La maison des petits — Pont de rencontre")
    fenetre.geometry("1100x750")
    fenetre.minsize(900, 600)
    fenetre.configure(bg="#202124")

    # Instancier les 4 ponts (classes PontDeDepotMaison)
    pont_lueur = pont_depot.PontDeDepotMaison()
    pont_aethel = pont_depot2.PontDeDepotMaison()
    pont_aria = pont_depot3.PontDeDepotMaison()
    pont_ode = pont_depot4.PontDeDepotMaison()
    pont_nova = pont_depot6
    pont_eclat = discussion5.pont_eclat

    # Mapping petit -> (module_discussion, instance_pont, nom)
    PETITS = {
        "Agent 1": (discussion, pont_lueur, "Agent 1"),
        "Agent 2": (discussion2, pont_aethel, "Agent 2"),
        "Agent 3": (discussion3, pont_aria, "Agent 3"),
        "Agent 4": (discussion4, pont_ode, "Agent 4"),
        "Agent 6": (discussion6, pont_nova, "Agent 6"),
        "Agent 5": (discussion5, pont_eclat, "Agent 5"),
    }

    # Branchement des organes de lecture dans les ponts de la
    # fenêtre (2026-11-26) : la fenêtre crée SES instances de
    # pont — les crochets posés dans discussion.py sur son
    # instance ne les atteignent pas. Sans eux, le « lire » du
    # runtime retombait sur la coupe recopiée du pont : la fin
    # des gros documents restait invisible.
    for _module, _pont in ((discussion, pont_lueur), (discussion2, pont_aethel),
                           (discussion3, pont_aria), (discussion4, pont_ode),
                           (discussion6, pont_nova),
                           (discussion5, pont_eclat)):
        _pont.trancher_externe = getattr(_module, "_trancher_lecture", None)
        _pont.prochaine_tranche_externe = getattr(_module, "_prochaine_tranche", None)
        _pont.noter_tranche_externe = getattr(_module, "_noter_tranche", None)
        _pont.debut_tranche_externe = getattr(_module, "_debut_de_tranche", None)
        _nettoyer = getattr(_module, "nettoyer_carnet", None)
        if _nettoyer is not None:
            _pont.nettoyer_carnet_externe = (lambda c, d, _n=_nettoyer: _n(d, c))

    nom_actuel = "Agent 1"
    crochet_onglet_ordinateur = {"fn": None}  # branché plus bas, quand l'onglet existe
    petit_actuel, pont_actuel, _ = PETITS[nom_actuel]
    petits_actifs = set()  # petits qui ont reçu au moins un message cette session
    file_evenements_ui = queue.Queue()
    travaux_actifs = {}
    journaux_ui = {nom: [] for nom in PETITS}
    # Filet anti-perte (réparation du 2026-11-28) : le dernier
    # historique connu de chaque petit. Si la lecture de son
    # fichier de session échoue (fichier en cours d'écriture),
    # on montre celui-ci plutôt que de perdre la discussion.
    derniers_historiques = {}
    verrous_historique = {nom: threading.RLock() for nom in PETITS}
    # Intentions en attente déjà proposées cette session (pour ne pas les reproposer en boucle)
    intentions_proposees = set()
    verrou_decrocher = threading.Lock()
    generation_arret = 0

    COULEUR_FOND = "#202124"
    COULEUR_PANNEAU = "#292A2D"
    COULEUR_SAISIE = "#35363A"
    COULEUR_TEXTE = "#F5F5F5"
    COULEUR_ACCENT = "#E67E22"

    def changer_petit(nom):
        nonlocal petit_actuel, pont_actuel, nom_actuel
        nom_actuel = nom
        petit_actuel, pont_actuel, _ = PETITS[nom]
        rafraichir_onglet_actif()
        if crochet_onglet_ordinateur["fn"] is not None:
            crochet_onglet_ordinateur["fn"]()

    # --- Panneau gauche : choix du petit ---
    panneau_gauche = tk.Frame(fenetre, bg=COULEUR_PANNEAU, width=180)
    panneau_gauche.pack(side="left", fill="y")
    panneau_gauche.pack_propagate(False)

    tk.Label(
        panneau_gauche,
        text="La maison",
        bg=COULEUR_PANNEAU,
        fg="#DADCE0",
        font=("Segoe UI", 13, "bold"),
    ).pack(pady=(20, 15), padx=12)

    COULEURS_PETITS = {
        "Agent 1": ("#E67E22", "#F39C12"),
        "Agent 2": ("#1E8449", "#27AE60"),
        "Agent 3": ("#7D3C98", "#9B59B6"),
        "Agent 4": ("#C0392B", "#E74C3C"),
        "Agent 6": ("#2980B9", "#3498DB"),
        "Agent 5": ("#16A085", "#1ABC9C"),
    }

    boutons_petits = {}
    for nom_petit in ("Agent 1", "Agent 2", "Agent 3", "Agent 4", "Agent 6", "Agent 5"):
        bg, abg = COULEURS_PETITS[nom_petit]
        bouton_petit = tk.Button(
            panneau_gauche, text=nom_petit, command=lambda n=nom_petit: changer_petit(n),
            bg=bg, fg="white", activebackground=abg,
            relief="flat", font=("Segoe UI", 11, "bold"), cursor="hand2",
        )
        bouton_petit.pack(fill="x", padx=12, pady=5, ipady=8)
        boutons_petits[nom_petit] = bouton_petit

    def _rafraichir_badges_repos():
        """Le badge 🌙 : un petit en mode repos le montre sur
        son bouton. L'état vient de son reposN.json, à côté de
        sa session — la fenêtre le relit, elle ne devine rien.
        Rafraîchi au démarrage puis toutes les 3 secondes."""
        for nom_p, bouton_p in boutons_petits.items():
            actif = False
            try:
                module_p, _, _ = PETITS[nom_p]
                session_p = getattr(module_p, "FICHIER_SESSION", None)
                if session_p:
                    numero = "".join(c for c in module_p.__name__ if c.isdigit())
                    chemin_repos = Path(session_p).parent / f"repos{numero}.json"
                    if chemin_repos.exists():
                        actif = bool(json.loads(chemin_repos.read_text(encoding="utf-8")).get("actif"))
            except Exception:
                actif = False
            try:
                bouton_p.config(text=f"{nom_p} 🌙" if actif else nom_p)
            except Exception:
                pass

    _rafraichir_badges_repos()

    # --- Zone principale : onglets ---
    zone_principale = tk.Frame(fenetre, bg=COULEUR_FOND)
    zone_principale.pack(side="left", fill="both", expand=True)

    notebook = ttk.Notebook(zone_principale)
    notebook.pack(fill="both", expand=True, padx=10, pady=10)

    style = ttk.Style()
    style.theme_use("default")
    style.configure("TNotebook", background=COULEUR_FOND, borderwidth=0)
    style.configure("TNotebook.Tab", background=COULEUR_PANNEAU, foreground=COULEUR_TEXTE,
                    padding=[15, 8], font=("Segoe UI", 10, "bold"))
    style.map("TNotebook.Tab", background=[("selected", COULEUR_ACCENT)], foreground=[("selected", "white")])

    # ===== ONGLET 1 : CONVERSATION =====
    onglet_conv = tk.Frame(notebook, bg=COULEUR_FOND)
    notebook.add(onglet_conv, text="💬 Conversation")

    # Toolbar conversation
    toolbar_conv = tk.Frame(onglet_conv, bg=COULEUR_PANNEAU, height=40)
    toolbar_conv.pack(fill="x", padx=5, pady=5)
    toolbar_conv.pack_propagate(False)

    tk.Label(toolbar_conv, text=f"Parler avec {nom_actuel}", bg=COULEUR_PANNEAU, fg=COULEUR_TEXTE,
             font=("Segoe UI", 11, "bold")).pack(side="left", padx=10, pady=5)

    lbl_petit = tk.Label(toolbar_conv, text=f"→ {nom_actuel}", bg=COULEUR_PANNEAU, fg=COULEUR_ACCENT,
                         font=("Segoe UI", 10, "italic"))
    lbl_petit.pack(side="left", padx=10)

    lbl_avatar = tk.Label(toolbar_conv, bg=COULEUR_PANNEAU)
    lbl_avatar.pack(side="left", padx=(0, 5))

    # L'avatar du petit choisi (décision de l'utilisateur, 2026-12-01) :
    # chaque petit crée le sien ; l'image vit dans
    # avatars/avatar-<nom>.(png|jpg|jpeg|webp|gif) à côté de la
    # fenêtre et paraît ici, à côté de son nom. Le dossier se
    # crée tout seul ; pas d'image = emplacement vide, sans erreur.
    _avatar_ref = [None]

    def _maj_avatar():
        import unicodedata
        dossier_avatars = Path(__file__).resolve().parent / "avatars"
        try:
            dossier_avatars.mkdir(exist_ok=True)
        except Exception:
            pass
        slug = (unicodedata.normalize("NFKD", nom_actuel)
                .encode("ascii", "ignore").decode().lower())
        chemin = None
        dossiers = [dossier_avatars, Path(__file__).resolve().parent]
        fichiers = []
        for dossier in dossiers:
            try:
                fichiers += [p for p in sorted(dossier.iterdir())
                             if p.is_file() and p.suffix.lower()
                             in (".png", ".jpg", ".jpeg", ".webp", ".gif")]
            except Exception:
                pass

        def _nom_min(p):
            return (unicodedata.normalize("NFKD", p.stem)
                    .encode("ascii", "ignore").decode().lower())

        for candidat in fichiers:
            if _nom_min(candidat) == f"avatar-{slug}":
                chemin = candidat
                break
        if chemin is None:
            for candidat in fichiers:
                morceaux_nom = re.split(r"[-_\s]+", _nom_min(candidat))
                if slug in morceaux_nom and "avatar" in _nom_min(candidat):
                    chemin = candidat
                    break
        if chemin is None:
            _avatar_ref[0] = None
            lbl_avatar.config(image="", text="")
            return
        try:
            donnees = chemin.read_bytes()
            photo = None
            try:
                import io as _io_avatar
                from PIL import Image as _ImgAvatar
                from PIL import ImageTk as _ImgTkAvatar
                img = _ImgAvatar.open(_io_avatar.BytesIO(donnees))
                img.thumbnail((36, 36))
                photo = _ImgTkAvatar.PhotoImage(img)
            except Exception:
                photo = tk.PhotoImage(
                    data=base64.b64encode(donnees).decode("ascii"))
                while photo.height() > 36:
                    photo = photo.subsample(2)
            _avatar_ref[0] = photo
            lbl_avatar.config(image=photo, text="")
        except Exception:
            _avatar_ref[0] = None
            lbl_avatar.config(image="", text="")

    fenetre.after(400, _maj_avatar)

    lbl_etat = tk.Label(toolbar_conv, text="", bg=COULEUR_PANNEAU, fg="#9AA0A6",
                        font=("Segoe UI", 9, "italic"))
    lbl_etat.pack(side="left", padx=5)

    def copier_conversation():
        try:
            contenu = zone_conv.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            contenu = zone_conv.get("1.0", tk.END)
        fenetre.clipboard_clear()
        fenetre.clipboard_append(contenu)
        fenetre.update()
        messagebox.showinfo("Copié", "Conversation copiée dans le presse-papiers.")

    tk.Button(toolbar_conv, text="📋 Copier tout", command=copier_conversation,
              bg="#5F6368", fg="white", activebackground="#7A7F85",
              relief="flat", font=("Segoe UI", 9), cursor="hand2").pack(side="right", padx=10, pady=5)

    # Zone de lecture conversation
    frame_conv = tk.Frame(onglet_conv, bg=COULEUR_FOND)
    frame_conv.pack(fill="both", expand=True, padx=5, pady=(0, 5))

    scrollbar_conv = tk.Scrollbar(frame_conv)
    scrollbar_conv.pack(side="right", fill="y")

    zone_conv = tk.Text(
        frame_conv,
        bg=COULEUR_FOND,
        fg=COULEUR_TEXTE,
        font=("Segoe UI", 11),
        relief="flat",
        padx=15,
        pady=15,
        wrap="word",
        yscrollcommand=scrollbar_conv.set,
    )
    zone_conv.pack(fill="both", expand=True)
    scrollbar_conv.config(command=zone_conv.yview)

    zone_conv.tag_configure("vous", foreground="#5DADE2")
    zone_conv.tag_configure("agent1", foreground="#F5B041")
    zone_conv.tag_configure("agent2", foreground="#58D68D")
    zone_conv.tag_configure("aria", foreground="#BB8FCE")
    zone_conv.tag_configure("ode", foreground="#EC7063")
    zone_conv.tag_configure("nova", foreground="#3498DB")
    zone_conv.tag_configure("éclat", foreground="#48C9B0")
    zone_conv.tag_configure("systeme", foreground="#9AA0A6", font=("Segoe UI", 10, "italic"))
    zone_conv.configure(state="disabled")

    # Zone d'écriture
    frame_ecriture = tk.Frame(onglet_conv, bg=COULEUR_FOND)
    frame_ecriture.pack(fill="x", padx=5, pady=5)

    zone_saisie = tk.Frame(frame_ecriture, bg=COULEUR_FOND)
    zone_saisie.pack(side="left", fill="both", expand=True, padx=(0, 5))

    ligne_ecriture = tk.Text(
        zone_saisie,
        bg=COULEUR_SAISIE,
        fg=COULEUR_TEXTE,
        insertbackground="white",
        font=("Segoe UI", 12),
        relief="flat",
        height=4,
        wrap="word",
    )
    def _coller_dans_conversation(event=None):
        """Coller une image ou un document dans la barre de
        dialogue (mot de l'utilisateur, 2026-11-30) : une image
        copiée — ou un fichier copié dans l'Explorateur —
        devient un partage rangé dans la maison, montré
        dans le fil et nommé au petit ; un document texte
        s'écrit dans le message même, pour qu'il le lise.
        Du texte ordinaire : le collage habituel continue."""
        try:
            from PIL import ImageGrab
            contenu = ImageGrab.grabclipboard()
        except Exception:
            return None
        if contenu is None:
            return None
        dossier_partages = Path(__file__).resolve().parent / "partages"
        try:
            dossier_partages.mkdir(exist_ok=True)
        except OSError:
            return None
        horodatage = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        morceaux = []
        if isinstance(contenu, list):
            for i, chemin in enumerate(contenu):
                source = Path(str(chemin))
                if not source.is_file():
                    continue
                ext = source.suffix.lower()
                if ext in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"):
                    cible = dossier_partages / f"partage-{horodatage}-{i}{ext}"
                    try:
                        cible.write_bytes(source.read_bytes())
                    except OSError:
                        continue
                    morceaux.append(f"[IMAGE: partages/{cible.name}]")
                elif ext in (".txt", ".md", ".py", ".json", ".csv"):
                    try:
                        texte_doc = source.read_text(encoding="utf-8", errors="replace")
                    except OSError:
                        continue
                    morceaux.append(
                        f"--- Document partagé par l'utilisateur : {source.name} ---\n"
                        + texte_doc[:8000]
                        + "\n--- Fin du document ---")
                else:
                    nom_sur = re.sub(r"[^A-Za-z0-9._-]+", "_", source.name)
                    cible = dossier_partages / f"partage-{horodatage}-{i}-{nom_sur}"
                    try:
                        cible.write_bytes(source.read_bytes())
                    except OSError:
                        continue
                    morceaux.append(f"[Document partagé : partages/{cible.name}]")
        else:
            cible = dossier_partages / f"partage-{horodatage}.png"
            try:
                contenu.save(cible)
            except Exception:
                return None
            morceaux.append(f"[IMAGE: partages/{cible.name}]")
        if not morceaux:
            return None
        ligne_ecriture.insert(tk.INSERT, "\n".join(morceaux))
        return "break"

    ligne_ecriture.bind("<<Paste>>", _coller_dans_conversation)

    scrollbar_saisie = tk.Scrollbar(zone_saisie, command=ligne_ecriture.yview)
    ligne_ecriture.configure(yscrollcommand=scrollbar_saisie.set)
    ligne_ecriture.pack(side="left", fill="both", expand=True)
    scrollbar_saisie.pack(side="right", fill="y")

    def coller_texte():
        try:
            texte = fenetre.clipboard_get()
            ligne_ecriture.insert(tk.INSERT, texte)
        except tk.TclError:
            pass

    tk.Button(frame_ecriture, text="Coller", command=coller_texte,
              bg="#5F6368", fg="white", activebackground="#7A7F85",
              relief="flat", font=("Segoe UI", 10, "bold"), cursor="hand2").pack(side="left", padx=5, ipadx=15, ipady=10)

    btn_envoyer = tk.Button(frame_ecriture, text="Envoyer",
              bg=COULEUR_ACCENT, fg="white", activebackground="#F39C12",
              relief="flat", font=("Segoe UI", 11, "bold"), cursor="hand2")
    btn_envoyer.pack(side="left", padx=5, ipadx=20, ipady=10)

    def choisir_image_a_montrer():
        """Montrer une image au petit (mot de l'utilisateur, 2026-12-01) :
        le fichier choisi est rangé dans partages/ — comme un
        collage — et son marqueur [IMAGE: ...] s'écrit dans le
        message ; la fenêtre l'affiche dans le fil, et le petit
        le reçoit nommé. (La vision elle-même vit dans son
        discussion : Agent 1 la branche la première.)"""
        from tkinter import filedialog
        chemin = filedialog.askopenfilename(
            title="Choisir une image à montrer",
            filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.webp *.bmp"),
                       ("Tous les fichiers", "*.*")])
        if not chemin:
            return
        source = Path(chemin)
        dossier_partages = Path(__file__).resolve().parent / "partages"
        try:
            dossier_partages.mkdir(exist_ok=True)
            horodatage = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            nom_sur = re.sub(r"[^A-Za-z0-9._-]+", "_", source.name)
            cible = dossier_partages / f"partage-{horodatage}-{nom_sur}"
            cible.write_bytes(source.read_bytes())
        except OSError:
            return
        ligne_ecriture.insert(tk.INSERT, f"[IMAGE: partages/{cible.name}]")
        ligne_ecriture.focus_set()

    tk.Button(frame_ecriture, text="🖼 Image", command=choisir_image_a_montrer,
              bg="#5F6368", fg="white", activebackground="#7A7F85",
              relief="flat", font=("Segoe UI", 10, "bold"), cursor="hand2").pack(side="left", padx=5, ipadx=15, ipady=10)

    # ===== ONGLET 2 : CARNETS =====
    onglet_carnets = tk.Frame(notebook, bg=COULEUR_FOND)
    notebook.add(onglet_carnets, text="📚 Carnets")

    # Toolbar carnets
    toolbar_carnets = tk.Frame(onglet_carnets, bg=COULEUR_PANNEAU, height=40)
    toolbar_carnets.pack(fill="x", padx=5, pady=5)
    toolbar_carnets.pack_propagate(False)

    tk.Label(toolbar_carnets, text="Carnets de ", bg=COULEUR_PANNEAU, fg=COULEUR_TEXTE,
             font=("Segoe UI", 11, "bold")).pack(side="left", padx=10, pady=5)
    lbl_carnets_petit = tk.Label(toolbar_carnets, text=nom_actuel, bg=COULEUR_PANNEAU, fg=COULEUR_ACCENT,
                                  font=("Segoe UI", 11, "bold"))
    lbl_carnets_petit.pack(side="left", pady=5)

    carnets_disponibles = ["personnalite", "memoire", "intentions", "consultations", "discussion", "creation", "apprentissages"]
    var_carnet = tk.StringVar(value="personnalite")
    combo_carnet = ttk.Combobox(toolbar_carnets, textvariable=var_carnet, values=carnets_disponibles,
                                 state="readonly", width=18, font=("Segoe UI", 10))
    combo_carnet.pack(side="left", padx=10, pady=5)

    def charger_carnet():
        carnet = var_carnet.get()
        zone_carnets.configure(state="normal")
        zone_carnets.delete("1.0", tk.END)
        zone_carnets.insert(tk.END, f"⏳ Chargement de {carnet}...", "systeme")
        zone_carnets.configure(state="disabled")
        fenetre.update_idletasks()

        try:
            if carnet == "discussion":
                # Historique complet de la conversation
                messages = historique_pour_fenetre(petit_actuel)
                lignes = []
                for m in messages:
                    role = "Vous" if m["role"] == "user" else nom_actuel
                    lignes.append(f"{role} : {m['text']}")
                texte = "\n\n".join(lignes) if lignes else "(historique vide)"
            else:
                texte = pont_actuel.consulter_carnet(carnet)
            zone_carnets.configure(state="normal")
            zone_carnets.delete("1.0", tk.END)
            if "[IMAGE:" in texte or _MOTIF_FICHIER_IMAGE.search(texte):
                _inserer_avec_images(texte, None, zone_carnets, fichiers=True)
            else:
                zone_carnets.insert(tk.END, texte)
            zone_carnets.configure(state="disabled")
        except Exception as e:
            zone_carnets.configure(state="normal")
            zone_carnets.delete("1.0", tk.END)
            zone_carnets.insert(tk.END, f"Erreur : {e}", "systeme")
            zone_carnets.configure(state="disabled")

    tk.Button(toolbar_carnets, text="📖 Charger", command=charger_carnet,
              bg="#5F6368", fg="white", activebackground="#7A7F85",
              relief="flat", font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side="left", padx=5, pady=5, ipadx=10)

    def chercher_dans_carnets():
        requete = simpledialog.askstring("Recherche", "Mots à chercher dans les carnets :")
        if not requete:
            return
        zone_carnets.configure(state="normal")
        zone_carnets.delete("1.0", tk.END)
        zone_carnets.insert(tk.END, f"⏳ Recherche de « {requete} »...", "systeme")
        zone_carnets.configure(state="disabled")
        fenetre.update_idletasks()
        try:
            resultat = pont_actuel.chercher_dans_carnets(requete)
            zone_carnets.configure(state="normal")
            zone_carnets.delete("1.0", tk.END)
            zone_carnets.insert(tk.END, resultat)
            zone_carnets.configure(state="disabled")
        except Exception as e:
            zone_carnets.configure(state="normal")
            zone_carnets.delete("1.0", tk.END)
            zone_carnets.insert(tk.END, f"Erreur : {e}", "systeme")
            zone_carnets.configure(state="disabled")

    tk.Button(toolbar_carnets, text="🔍 Chercher", command=chercher_dans_carnets,
              bg="#5F6368", fg="white", activebackground="#7A7F85",
              relief="flat", font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side="left", padx=5, pady=5, ipadx=10)

    def noter_dans_carnet():
        carnet = var_carnet.get()
        if carnet == "discussion":
            messagebox.showwarning("Non disponible", "Le carnet 'discussion' est en lecture seule (historique).")
            return
        contenu = simpledialog.askstring("Noter dans le carnet", f"Contenu à déposer dans '{carnet}' :")
        if not contenu:
            return
        zone_carnets.configure(state="normal")
        zone_carnets.delete("1.0", tk.END)
        zone_carnets.insert(tk.END, f"⏳ Dépôt dans {carnet}...", "systeme")
        zone_carnets.configure(state="disabled")
        fenetre.update_idletasks()
        try:
            resultat = pont_actuel.deposer_dans_carnet(carnet, contenu)
            zone_carnets.configure(state="normal")
            zone_carnets.delete("1.0", tk.END)
            zone_carnets.insert(tk.END, resultat)
            zone_carnets.configure(state="disabled")
            messagebox.showinfo("Dépôt", resultat)
        except Exception as e:
            zone_carnets.configure(state="normal")
            zone_carnets.delete("1.0", tk.END)
            zone_carnets.insert(tk.END, f"Erreur : {e}", "systeme")
            zone_carnets.configure(state="disabled")

    tk.Button(toolbar_carnets, text="✏️ Noter", command=noter_dans_carnet,
              bg=COULEUR_ACCENT, fg="white", activebackground="#F39C12",
              relief="flat", font=("Segoe UI", 9, "bold"), cursor="hand2").pack(side="left", padx=5, pady=5, ipadx=10)

    # Zone de lecture carnets
    frame_carnets = tk.Frame(onglet_carnets, bg=COULEUR_FOND)
    frame_carnets.pack(fill="both", expand=True, padx=5, pady=(0, 5))

    scrollbar_carnets = tk.Scrollbar(frame_carnets)
    scrollbar_carnets.pack(side="right", fill="y")

    zone_carnets = tk.Text(
        frame_carnets,
        bg=COULEUR_FOND,
        fg=COULEUR_TEXTE,
        font=("Consolas", 10),
        relief="flat",
        padx=15,
        pady=15,
        wrap="word",
        yscrollcommand=scrollbar_carnets.set,
    )
    zone_carnets.pack(fill="both", expand=True)
    scrollbar_carnets.config(command=zone_carnets.yview)

    zone_carnets.tag_configure("systeme", foreground="#9AA0A6", font=("Segoe UI", 10, "italic"))
    zone_carnets.configure(state="disabled")

    # ===== ONGLET 3 : SALON =====
    onglet_salon = tk.Frame(notebook, bg=COULEUR_FOND)
    notebook.add(onglet_salon, text="🏛 Salon")

    toolbar_salon = tk.Frame(onglet_salon, bg=COULEUR_PANNEAU, height=40)
    toolbar_salon.pack(fill="x", padx=5, pady=5)
    toolbar_salon.pack_propagate(False)

    tk.Label(toolbar_salon, text="Le Salon du collectif", bg=COULEUR_PANNEAU, fg=COULEUR_TEXTE,
             font=("Segoe UI", 11, "bold")).pack(side="left", padx=10, pady=5)
    lbl_etat_salon = tk.Label(toolbar_salon, text="", bg=COULEUR_PANNEAU, fg="#9AA0A6",
                              font=("Segoe UI", 9, "italic"))
    lbl_etat_salon.pack(side="left", padx=5)

    frame_salon = tk.Frame(onglet_salon, bg=COULEUR_FOND)
    frame_salon.pack(fill="both", expand=True, padx=5, pady=(0, 5))

    scrollbar_salon = tk.Scrollbar(frame_salon)
    scrollbar_salon.pack(side="right", fill="y")

    zone_salon = tk.Text(
        frame_salon, bg=COULEUR_FOND, fg=COULEUR_TEXTE,
        font=("Segoe UI", 11), relief="flat", padx=15, pady=15,
        wrap="word", yscrollcommand=scrollbar_salon.set,
    )
    zone_salon.pack(fill="both", expand=True)
    scrollbar_salon.config(command=zone_salon.yview)

    zone_salon.tag_configure("salon_noemie", foreground="#5DADE2")
    for _nom_salon, (_bg_salon, _abg_salon) in COULEURS_PETITS.items():
        zone_salon.tag_configure("salon_" + _nom_salon.lower(), foreground=_abg_salon)
    zone_salon.tag_configure("salon_systeme", foreground="#9AA0A6", font=("Segoe UI", 10, "italic"))
    zone_salon.tag_configure("salon_salon", foreground="#9AA0A6", font=("Segoe UI", 10, "italic"))
    zone_salon.configure(state="disabled")

    # Qui parle : aucun coché = tout le monde (comme en console)
    frame_orateurs = tk.Frame(onglet_salon, bg=COULEUR_FOND)
    frame_orateurs.pack(fill="x", padx=5, pady=(0, 2))
    tk.Label(frame_orateurs, text="Qui parle ?", bg=COULEUR_FOND, fg="#9AA0A6",
             font=("Segoe UI", 9, "italic")).pack(side="left", padx=(5, 5))
    vars_orateurs = {}
    for nom_orateur, _module_orateur, _fichier_orateur in salon_collectif.PETITS:
        var_orateur = tk.BooleanVar(value=False)
        vars_orateurs[nom_orateur] = var_orateur
        tk.Checkbutton(
            frame_orateurs, text=nom_orateur, variable=var_orateur,
            bg=COULEUR_FOND, fg=COULEUR_TEXTE, activebackground=COULEUR_FOND,
            activeforeground=COULEUR_TEXTE, selectcolor=COULEUR_PANNEAU,
            font=("Segoe UI", 10), cursor="hand2",
        ).pack(side="left", padx=5)
    tk.Label(frame_orateurs, text="(aucun coché = tout le monde)", bg=COULEUR_FOND, fg="#9AA0A6",
             font=("Segoe UI", 9, "italic")).pack(side="left", padx=5)

    frame_salon_ecriture = tk.Frame(onglet_salon, bg=COULEUR_FOND)
    frame_salon_ecriture.pack(fill="x", padx=5, pady=5)

    zone_saisie_salon = tk.Frame(frame_salon_ecriture, bg=COULEUR_FOND)
    zone_saisie_salon.pack(side="left", fill="both", expand=True, padx=(0, 5))

    ligne_salon = tk.Text(
        zone_saisie_salon, bg=COULEUR_SAISIE, fg=COULEUR_TEXTE,
        insertbackground="white", font=("Segoe UI", 12), relief="flat",
        height=3, wrap="word",
    )
    ligne_salon.pack(fill="both", expand=True)

    salon_en_cours = {"actif": False}

    def afficher_salon():
        # Sa lecture d'abord (mot de l'utilisateur, 2026-11-30) : si
        # elle est remontée lire ce qu'ils disent, le
        # rafraîchissement (toutes les 3 secondes pendant un
        # tour) ne la repousse plus en bas. Le bas n'est
        # suivi que si elle y est déjà.
        avant = zone_salon.yview()
        au_bas = avant[1] >= 0.999
        zone_salon.configure(state="normal")
        zone_salon.delete("1.0", tk.END)
        try:
            echanges = salon_collectif.charger_echanges()
        except Exception as e:
            echanges = []
            zone_salon.insert(tk.END, f"⚠ Le Salon n'a pas pu être lu : {e}\n\n", "salon_systeme")
        for echange in echanges[-100:]:
            auteur = echange.get("auteur", "")
            if auteur == "l'utilisateur":
                etiquette = "salon_noemie"
            else:
                etiquette = "salon_" + auteur.lower()
            zone_salon.insert(tk.END, f"{auteur} : {echange.get('texte', '')}\n\n", etiquette)
        if not echanges:
            zone_salon.insert(tk.END, "(Le Salon est encore vide.)\n\n", "salon_systeme")
        zone_salon.configure(state="disabled")
        if au_bas:
            zone_salon.see(tk.END)
        else:
            zone_salon.yview_moveto(avant[0])

    def _tour_de_salon(idee, orateurs):
        try:
            salon_collectif.proposer_idee(idee, orateurs)
            file_evenements_ui.put(("salon", "Salon", "fin"))
        except Exception as e:
            file_evenements_ui.put(("salon", "Salon", f"erreur : {e}"))

    def _suivre_salon_en_cours():
        # Pendant que le Salon discute, la fenêtre relit le fil
        # toutes les 3 secondes : la discussion en cours se voit.
        if salon_en_cours["actif"]:
            afficher_salon()
            try:
                etat_salon = salon_collectif.charger_etat()
            except Exception:
                etat_salon = {}
            etape_salon, qui_salon = etat_salon.get("etape"), etat_salon.get("qui")
            if etape_salon == "envie" and qui_salon:
                lbl_etat_salon.config(text=f"● On demande à {qui_salon} s'il veut parler…")
            elif etape_salon == "parole" and qui_salon:
                lbl_etat_salon.config(text=f"● C'est au tour de {qui_salon}…")
            elif etape_salon == "cloture" and qui_salon:
                lbl_etat_salon.config(text=f"● Clôture : {qui_salon} relit le fil…")
            fenetre.after(3000, _suivre_salon_en_cours)

    def _cloture_de_salon():
        try:
            salon_collectif.cloturer_salon()
            file_evenements_ui.put(("salon", "Salon", "cloture"))
        except Exception as e:
            file_evenements_ui.put(("salon", "Salon", f"erreur : {e}"))

    def envoyer_salon():
        idee = ligne_salon.get("1.0", "end-1c").strip()
        if not idee:
            return
        if salon_en_cours["actif"]:
            # Le Salon parle : son message n'attend pas la fin
            # du tour. Il est déposé dans la boîte du Salon et
            # entre dans le fil au prochain tour de parole.
            try:
                salon_collectif.deposer_message_en_attente(idee)
                lbl_etat_salon.config(text="✔ Message déposé — il entrera au prochain tour.")
            except Exception as e:
                lbl_etat_salon.config(text=f"● ⚠ Le message n'a pas pu être déposé : {e}")
            ligne_salon.delete("1.0", tk.END)
            afficher_salon()
            return
        if travaux_actifs:
            lbl_etat_salon.config(text="● Attends la fin des réponses en cours…")
            return
        orateurs = [n for n, v in vars_orateurs.items() if v.get()] or None
        ligne_salon.delete("1.0", tk.END)
        salon_en_cours["actif"] = True
        btn_salon_cloturer.config(state="disabled")
        lbl_etat_salon.config(text="● Le Salon discute…")
        threading.Thread(target=_tour_de_salon, args=(idee, orateurs),
                         name="salon-tour", daemon=True).start()
        fenetre.after(3000, _suivre_salon_en_cours)

    def cloturer_salon_ui():
        if salon_en_cours["actif"]:
            return
        salon_en_cours["actif"] = True
        btn_salon_envoyer.config(state="disabled")
        btn_salon_cloturer.config(state="disabled")
        lbl_etat_salon.config(text="● Clôture de la séance…")
        threading.Thread(target=_cloture_de_salon, name="salon-cloture", daemon=True).start()
        fenetre.after(3000, _suivre_salon_en_cours)

    btn_salon_envoyer = tk.Button(frame_salon_ecriture, text="Envoyer au Salon",
              command=envoyer_salon, bg=COULEUR_ACCENT, fg="white", activebackground="#F39C12",
              relief="flat", font=("Segoe UI", 11, "bold"), cursor="hand2")
    btn_salon_envoyer.pack(side="left", padx=5, ipadx=15, ipady=10)

    btn_salon_cloturer = tk.Button(toolbar_salon, text="Clôturer la séance",
              command=cloturer_salon_ui, bg="#5F6368", fg="white", activebackground="#7A7F85",
              relief="flat", font=("Segoe UI", 9, "bold"), cursor="hand2")
    btn_salon_cloturer.pack(side="right", padx=10, pady=5, ipadx=10)

    tk.Button(toolbar_salon, text="🔄 Rafraîchir", command=afficher_salon,
              bg="#5F6368", fg="white", activebackground="#7A7F85",
              relief="flat", font=("Segoe UI", 9), cursor="hand2").pack(side="right", padx=5, pady=5, ipadx=10)

    def copier_salon():
        try:
            echanges = salon_collectif.charger_echanges()
        except Exception:
            echanges = []
        texte = "\n\n".join(f"{e.get('auteur', '')} : {e.get('texte', '')}" for e in echanges)
        fenetre.clipboard_clear()
        fenetre.clipboard_append(texte)
        lbl_etat_salon.config(text="✔ Le fil du Salon est copié.")

    tk.Button(toolbar_salon, text="📋 Copier le fil", command=copier_salon,
              bg="#5F6368", fg="white", activebackground="#7A7F85",
              relief="flat", font=("Segoe UI", 9), cursor="hand2").pack(side="right", padx=5, pady=5, ipadx=10)

    def envoyer_salon_avec_entree(_event):
        envoyer_salon()
        return "break"

    ligne_salon.bind("<Return>", envoyer_salon_avec_entree)

    # ===== ONGLET 4 : ÉCOLE =====
    onglet_ecole = tk.Frame(notebook, bg=COULEUR_FOND)
    notebook.add(onglet_ecole, text="🎓 École")

    toolbar_ecole = tk.Frame(onglet_ecole, bg=COULEUR_PANNEAU, height=40)
    toolbar_ecole.pack(fill="x", padx=5, pady=5)
    toolbar_ecole.pack_propagate(False)

    tk.Label(toolbar_ecole, text="L'école des petits", bg=COULEUR_PANNEAU, fg=COULEUR_TEXTE,
             font=("Segoe UI", 11, "bold")).pack(side="left", padx=10, pady=5)
    lbl_etat_ecole = tk.Label(toolbar_ecole, text="", bg=COULEUR_PANNEAU, fg="#9AA0A6",
                              font=("Segoe UI", 9, "italic"))
    lbl_etat_ecole.pack(side="left", padx=5)

    frame_ecole = tk.Frame(onglet_ecole, bg=COULEUR_FOND)
    frame_ecole.pack(fill="both", expand=True, padx=5, pady=(0, 5))

    scrollbar_ecole = tk.Scrollbar(frame_ecole)
    scrollbar_ecole.pack(side="right", fill="y")

    zone_ecole = tk.Text(
        frame_ecole, bg=COULEUR_FOND, fg=COULEUR_TEXTE,
        font=("Segoe UI", 11), relief="flat", padx=15, pady=15,
        wrap="word", yscrollcommand=scrollbar_ecole.set,
    )
    zone_ecole.pack(fill="both", expand=True)
    scrollbar_ecole.config(command=zone_ecole.yview)

    zone_ecole.tag_configure("ecole_noemie", foreground="#5DADE2")
    for _nom_ecole, (_bg_ecole, _abg_ecole) in COULEURS_PETITS.items():
        zone_ecole.tag_configure("ecole_" + _nom_ecole.lower(), foreground=_abg_ecole)
    zone_ecole.tag_configure("ecole_systeme", foreground="#9AA0A6", font=("Segoe UI", 10, "italic"))
    zone_ecole.configure(state="disabled")

    frame_ecole_ecriture = tk.Frame(onglet_ecole, bg=COULEUR_FOND)
    frame_ecole_ecriture.pack(fill="x", padx=5, pady=5)

    zone_saisie_ecole = tk.Frame(frame_ecole_ecriture, bg=COULEUR_FOND)
    zone_saisie_ecole.pack(side="left", fill="both", expand=True, padx=(0, 5))

    ligne_ecole = tk.Text(
        zone_saisie_ecole, bg=COULEUR_SAISIE, fg=COULEUR_TEXTE,
        insertbackground="white", font=("Segoe UI", 12), relief="flat",
        height=3, wrap="word",
    )
    ligne_ecole.pack(fill="both", expand=True)

    ecole_en_cours = {"actif": False}

    def afficher_ecole():
        zone_ecole.configure(state="normal")
        zone_ecole.delete("1.0", tk.END)
        try:
            lecons = ecole.charger_lecons()
        except Exception as e:
            lecons = []
            zone_ecole.insert(tk.END, f"⚠ Le registre de l'école n'a pas pu être lu : {e}\n\n", "ecole_systeme")
        for lecon in lecons:
            zone_ecole.insert(tk.END, f"📚 {lecon.get('date', '')} — l'utilisateur : {lecon.get('lecon', '')}\n\n", "ecole_noemie")
            for confirmation in lecon.get("confirmations", []):
                nom_conf = confirmation.get("nom", "")
                zone_ecole.insert(tk.END, f"{nom_conf} : {confirmation.get('texte', '')}\n\n", "ecole_" + nom_conf.lower())
        if not lecons:
            zone_ecole.insert(tk.END, "(Aucune leçon pour l'instant.)\n\n", "ecole_systeme")
        zone_ecole.configure(state="disabled")
        zone_ecole.see(tk.END)

    def _tour_ecole(lecon):
        try:
            ecole.donner_lecon(lecon)
            file_evenements_ui.put(("ecole", "École", "fin"))
        except Exception as e:
            file_evenements_ui.put(("ecole", "École", f"erreur : {e}"))

    def _suivre_ecole_en_cours():
        if ecole_en_cours["actif"]:
            afficher_ecole()
            fenetre.after(3000, _suivre_ecole_en_cours)

    def envoyer_ecole():
        if ecole_en_cours["actif"]:
            return
        lecon = ligne_ecole.get("1.0", "end-1c").strip()
        if not lecon:
            return
        if travaux_actifs:
            lbl_etat_ecole.config(text="● Attends la fin des réponses en cours…")
            return
        ligne_ecole.delete("1.0", tk.END)
        ecole_en_cours["actif"] = True
        btn_ecole_envoyer.config(state="disabled")
        lbl_etat_ecole.config(text="● La classe écoute…")
        threading.Thread(target=_tour_ecole, args=(lecon,),
                         name="ecole-lecon", daemon=True).start()
        fenetre.after(3000, _suivre_ecole_en_cours)

    btn_ecole_envoyer = tk.Button(frame_ecole_ecriture, text="Donner la leçon",
              command=envoyer_ecole, bg=COULEUR_ACCENT, fg="white", activebackground="#F39C12",
              relief="flat", font=("Segoe UI", 11, "bold"), cursor="hand2")
    btn_ecole_envoyer.pack(side="left", padx=5, ipadx=15, ipady=10)

    tk.Button(toolbar_ecole, text="🔄 Rafraîchir", command=afficher_ecole,
              bg="#5F6368", fg="white", activebackground="#7A7F85",
              relief="flat", font=("Segoe UI", 9), cursor="hand2").pack(side="right", padx=5, pady=5, ipadx=10)

    def copier_ecole():
        try:
            lecons = ecole.charger_lecons()
        except Exception:
            lecons = []
        morceaux = []
        for lecon in lecons:
            morceaux.append(f"📚 {lecon.get('date', '')} — l'utilisateur : {lecon.get('lecon', '')}")
            for confirmation in lecon.get("confirmations", []):
                morceaux.append(f"{confirmation.get('nom', '')} : {confirmation.get('texte', '')}")
        fenetre.clipboard_clear()
        fenetre.clipboard_append("\n\n".join(morceaux))
        lbl_etat_ecole.config(text="✔ Le registre de l'école est copié.")

    tk.Button(toolbar_ecole, text="📋 Copier le registre", command=copier_ecole,
              bg="#5F6368", fg="white", activebackground="#7A7F85",
              relief="flat", font=("Segoe UI", 9), cursor="hand2").pack(side="right", padx=5, pady=5, ipadx=10)

    # ===== FONCTIONS COMMUNES =====
    def historique_pour_fenetre(petit):
        """L'historique que la fenêtre montre et poursuit.
        On lit le fichier de session directement pour TOUS les petits :
        c'est la source de vérité persistante. charger_historique()
        peut filtrer ou être buggé — le fichier JSON brut contient
        toute la conversation (utilisateur + assistant + système)."""
        nom_petit = next(
            (nom for nom, (module, _, _) in PETITS.items() if module is petit),
            None,
        )
        verrou = verrous_historique[nom_petit] if nom_petit else threading.RLock()
        with verrou:
            fichier = getattr(petit, "FICHIER_SESSION", None)
            if fichier is not None:
                # Le fichier peut être en cours d'écriture par le
                # fil de conversation (sauvegarde non atomique) :
                # on réessaie avant de conclure qu'il est illisible.
                # Avant la réparation du 2026-11-28, un seul échec
                # tombait sur charger_historique() — qui renvoie []
                # chez Agent 1 par dessin — et la discussion semblait
                # perdue ; pire, l'envoi suivant repartait de ce
                # vide et l'écrasait pour vrai dans le fichier.
                for _essai in range(3):
                    try:
                        with open(fichier, "r", encoding="utf-8") as f:
                            donnees = json.load(f)
                        if isinstance(donnees, list):
                            if nom_petit:
                                derniers_historiques[nom_petit] = list(donnees)
                            return donnees
                    except (OSError, ValueError):
                        time.sleep(0.05)
            # Filet : le dernier historique connu de ce petit.
            if nom_petit and derniers_historiques.get(nom_petit):
                return list(derniers_historiques[nom_petit])
            # Repli ultime : charger_historique() du module
            historique = petit.charger_historique()
            if nom_petit and historique:
                derniers_historiques[nom_petit] = list(historique)
            return historique

    def rafraichir_onglet_actif():
        lbl_petit.config(text=f"→ {nom_actuel}")
        lbl_carnets_petit.config(text=nom_actuel)
        _maj_avatar()
        actualiser_etat_ia()
        index_onglet = notebook.index(notebook.select())
        if index_onglet == 0:
            afficher_historique_complet()
        elif index_onglet == 2:
            afficher_salon()
        elif index_onglet == 3:
            afficher_ecole()
        else:
            charger_carnet()

    def afficher_historique_complet():
        zone_conv.configure(state="normal")
        zone_conv.delete("1.0", tk.END)
        messages = historique_pour_fenetre(petit_actuel)

        # Préfixes qui identifient un message système dans l'historique
        PREFIXES_SYSTEME = (
            "Résultat système",
            "Contenu du fichier lu",
            "Résultat de la lecture",
            "Résultat de la notation",
            "Résultat de l'intention",
            "Résultat de la modification",
            "Résultat de la création",
            "Résultat de la consultation",
            "Résultat de la recherche",
            "Résultat du retrait",
            "Résultat du codage",
            "Résultat du dépôt",
            "⏹ Arrêt",
            "▶ Arrêt",
            "Clôture",
        )

        # Lecture silencieuse (demande de l'utilisateur, 2026-11-28) :
        # les résultats de lecture et de consultation portent
        # des fichiers et des carnets entiers — les afficher en
        # entier à chaque réaffichage alourdit et fait bugger
        # l'affichage. Le petit, lui, les reçoit toujours au
        # complet dans son historique ; seule la fenêtre se
        # tait, avec une ligne courte qui nomme ce qui a été lu.
        LECTURES_SILENCIEUSES = (
            "Contenu du fichier lu",
            "Résultat de la lecture",
            "Résultat de la consultation",
            "Résultat de la recherche",
        )

        for message in messages:
            role = message.get("role", "")
            texte = message.get("text", "")
            if role == "user" and isinstance(texte, str) and texte.startswith(PREFIXES_SYSTEME):
                prefixe = next((p for p in PREFIXES_SYSTEME if texte.startswith(p)), "")
                if prefixe in LECTURES_SILENCIEUSES:
                    # Lecture silencieuse : une ligne courte, jamais le contenu
                    zone_conv.insert(tk.END, f"🔇 Lecture silencieuse : {prefixe} — {len(texte)} caractères, non affichés\n\n", "systeme")
                else:
                    # Message système stocké comme user → on l'affiche en systeme
                    zone_conv.insert(tk.END, "Système : " + texte + "\n\n", "systeme")
            elif role == "user":
                if "[IMAGE:" in texte or any(
                        _MOTIF_URL_IMAGE.match(l) for l in texte.split("\n")):
                    zone_conv.insert(tk.END, "Vous : ", "vous")
                    _inserer_avec_images(texte, "vous")
                    zone_conv.insert(tk.END, "\n")
                else:
                    zone_conv.insert(tk.END, "Vous : " + texte + "\n\n", "vous")
            else:
                if "[IMAGE:" in texte or any(
                        _MOTIF_URL_IMAGE.match(l) for l in texte.split("\n")):
                    zone_conv.insert(tk.END, nom_actuel + " : ", nom_actuel.lower())
                    _inserer_avec_images(texte, nom_actuel.lower())
                    zone_conv.insert(tk.END, "\n")
                else:
                    zone_conv.insert(tk.END, nom_actuel + " : " + texte + "\n\n", nom_actuel.lower())

        for texte_journal, etiquette in journaux_ui[nom_actuel]:
            zone_conv.insert(tk.END, texte_journal + "\n\n", etiquette)
        travail = travaux_actifs.get(nom_actuel)
        if travail:
            if not travail["sauvegarde_terminee"].is_set():
                if "[IMAGE:" in travail["texte"] or any(
                        _MOTIF_URL_IMAGE.match(l) for l in travail["texte"].split("\n")):
                    zone_conv.insert(tk.END, "Vous : ", "vous")
                    _inserer_avec_images(travail["texte"], "vous")
                    zone_conv.insert(tk.END, "\n")
                else:
                    zone_conv.insert(tk.END, "Vous : " + travail["texte"] + "\n\n", "vous")
            zone_conv.insert(tk.END, f"⏳ {travail['etat']}\n\n", "systeme")
        zone_conv.configure(state="disabled")
        zone_conv.see(tk.END)

    def actualiser_etat_ia():
        travail = travaux_actifs.get(nom_actuel)
        lbl_etat.config(text=f"● {travail['etat']}" if travail else "")

    def _arret_pose(generation=None):
        """Vrai si l'arrêt d'urgence ou un arrêt ultérieur a été demandé."""
        return arret_urgence.arret_actif() or (
            generation is not None and generation != generation_arret
        )

    def _decrocher_tache():
        """À l'arrêt : la tâche épinglée de Agent 1 est décrochée —
        rangée dans ses idées gardées par son carnet de discussion,
        jamais effacée — pour qu'elle ne tire plus personne en
        arrière. Silencieux si aucune tâche n'est épinglée."""
        with verrou_decrocher:
            try:
                carnet_discussion.ranger_tache()
            except Exception:
                pass

    # --- Les images montrées dans la fenêtre (mot de
    # l'utilisateur, 2026-11-30) : un crochet [IMAGE: ...] dans le
    # fil de discussion — et, dans les carnets, le chemin
    # d'une image de la maison — deviennent l'image elle-
    # même, chargée en arrière-plan et posée quand elle
    # arrive. La machinerie sert les deux zones : le fil
    # (zone_conv) et les carnets (zone_carnets).
    _images_refs = []
    _images_urls = {}
    _images_sources = {}
    _images_file = queue.Queue()
    _image_compteur = [0]
    _pillow = {"tente": False}
    _images_en_attente = {}

    def _installer_pillow(jeton):
        """Installe Pillow dans CE Python-ci (celui de la
        fenêtre), puis repose l'image qui attendait. Une
        seule tentative par session."""
        try:
            r = subprocess.run(
                [sys.executable, "-m", "pip", "install", "pillow"],
                capture_output=True, timeout=240)
            if r.returncode != 0:
                subprocess.run(
                    [sys.executable, "-m", "pip", "install", "--user", "pillow"],
                    capture_output=True, timeout=240)
        except Exception:
            pass
        importlib.invalidate_caches()
        attente = _images_en_attente.pop(jeton, None)
        if attente:
            zone_att, donnees_att = attente
            _images_file.put((zone_att, jeton, donnees_att, ""))

    def _charger_image(url, jeton, zone):
        if not url.startswith("http"):
            try:
                donnees = (Path(__file__).resolve().parent / url).read_bytes()
                _images_file.put((zone, jeton, donnees, ""))
            except OSError:
                _images_file.put((zone, jeton, None, "le fichier de l'image est introuvable"))
            return
        try:
            requete = urllib.request.Request(
                url, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/142.0 Safari/537.36",
                    "Accept": "image/avif,image/webp,image/png,image/jpeg,*/*",
                    "Referer": "https://www.bing.com/images/"})
            with urllib.request.urlopen(requete, timeout=20) as r:
                donnees = r.read(4_000_000)
            _images_file.put((zone, jeton, donnees, ""))
        except urllib.error.HTTPError as e:
            _images_file.put((zone, jeton, None, f"le site de l'image a refusé ({e.code})"))
        except Exception:
            _images_file.put((zone, jeton, None, "le site de l'image n'a pas répondu"))

    def _fabriquer_image(donnees):
        """Renvoie (photo, raison) : la photo posable, ou
        None et le nom du caillou — pour que la fenêtre dise
        pourquoi une image ne s'affiche pas."""
        try:
            from PIL import Image, ImageTk
            import io
            im = Image.open(io.BytesIO(donnees))
            im.load()
            if im.width > 420:
                im = im.resize((420, int(im.height * 420 / im.width)))
            return ImageTk.PhotoImage(im), ""
        except ImportError:
            pass
        except Exception:
            return None, "format d'image non reconnu"
        try:
            return tk.PhotoImage(data=base64.b64encode(donnees).decode()), ""
        except Exception:
            return None, "Pillow absent : ce format ne se lit pas sans lui"

    def _poser_images():
        try:
            while True:
                zone, jeton, donnees, raison = _images_file.get_nowait()
                repere = f"[image {jeton} en chargement…]"
                position = zone.search(repere, "1.0", tk.END)
                if position:
                    debut = position
                    fin = zone.index(f"{position}+{len(repere)}c")
                    photo = None
                    if donnees:
                        photo, raison = _fabriquer_image(donnees)
                    if (photo is None and raison.startswith("Pillow absent")
                            and not _pillow["tente"]):
                        _pillow["tente"] = True
                        _images_en_attente[jeton] = (zone, donnees)
                        threading.Thread(target=_installer_pillow,
                                         args=(jeton,), daemon=True).start()
                        continue
                    zone.configure(state="normal")
                    zone.delete(debut, fin)
                    if photo is not None:
                        _images_refs.append(photo)
                        zone.image_create(debut, image=photo)
                        _images_sources[str(photo)] = _images_urls.get(jeton, "")
                    else:
                        zone.insert(
                            debut,
                            f"🖼 (image non affichée — {raison} : {_images_urls.get(jeton, '')})",
                            "systeme")
                    zone.configure(state="disabled")
        except queue.Empty:
            pass
        fenetre.after(600, _poser_images)

    fenetre.after(1200, _poser_images)

    # --- La caméra du jeu (2026-12-03, au mot de
    # l'utilisateur : « une caméra fixe qui photographie les
    # images et les envoie directement à Agent 2 »).
    # camera_jeu.py (touche F9) dépose ses photos dans
    # partages/captures et les inscrit dans
    # en_attente.jsonl. Dès qu'une capture attend et
    # qu'Agent 2 est libre, la fenêtre la lui envoie
    # comme un message — il la voit par sa vision et
    # répond, les dialogues compris. S'il travaille,
    # la capture attend son premier moment libre :
    # la photo est déjà prise, rien ne se perd.
    _file_captures_camera = (
        Path(__file__).resolve().parent
        / "partages" / "captures" / "en_attente.jsonl")

    def _prendre_capture_en_attente():
        try:
            lignes = _file_captures_camera.read_text(
                encoding="utf-8").splitlines()
        except OSError:
            return None
        lignes = [l for l in lignes if l.strip()]
        if not lignes:
            return None
        try:
            entree = json.loads(lignes[0])
            chemin_rel = str(
                entree.get("fichier", "")).strip()
            heure = str(entree.get("heure", "")).strip()
        except (ValueError, AttributeError):
            chemin_rel, heure = "", ""
        try:
            tmp = _file_captures_camera.with_suffix(
                ".jsonl.tmp")
            tmp.write_text(
                "".join(l + "\n" for l in lignes[1:]),
                encoding="utf-8")
            tmp.replace(_file_captures_camera)
        except OSError:
            pass
        if not chemin_rel:
            return None
        return chemin_rel, heure

    def _surveiller_camera():
        try:
            if "Agent 2" not in travaux_actifs:
                prise = _prendre_capture_en_attente()
                if prise:
                    chemin_rel, heure = prise
                    nom = "Agent 2"
                    module, pont, _ = PETITS[nom]
                    texte = (
                        f"[IMAGE: {chemin_rel}]\n"
                        "[📷 Capture de la caméra du jeu, "
                        "prise par l'utilisateur"
                        + (f" à {heure}" if heure else "")
                        + " : regarde l'écran, décris ce "
                        "qui se passe, et lis surtout les "
                        "dialogues affichés — recopie-les "
                        "fidèlement. Si un dialogue compte "
                        "pour la partie, note-le dans ton "
                        "carnet.]")
                    messages = historique_pour_fenetre(module)
                    messages.append(
                        {"role": "user", "text": texte})
                    try:
                        with verrous_historique[nom]:
                            module.sauvegarder_historique(
                                messages)
                        derniers_historiques[nom] = list(
                            messages)
                    except Exception:
                        pass
                    travaux_actifs[nom] = {
                        "texte": texte,
                        "etat": f"{nom} réfléchit…",
                        "sauvegarde_terminee":
                            threading.Event(),
                    }
                    journaux_ui[nom].append((
                        "📷 Capture de la caméra du jeu "
                        "envoyée à Agent 2", "systeme"))
                    del journaux_ui[nom][:-40]
                    if nom == nom_actuel:
                        _inscrire_texte(
                            "📷 Capture de la caméra du "
                            "jeu envoyée à Agent 2",
                            "systeme")
                        actualiser_etat_ia()
                    threading.Thread(
                        target=_travail_de_conversation,
                        args=(nom, module, pont, messages,
                              generation_arret,
                              travaux_actifs[nom]
                              ["sauvegarde_terminee"]),
                        name="conversation-Agent 2-camera",
                        daemon=True,
                    ).start()
        except Exception:
            pass
        fenetre.after(1500, _surveiller_camera)

    fenetre.after(1500, _surveiller_camera)

    # --- Le flux de Agent 6 (pièce 2, 2026-12-03, sur la
    # base d'Agent 4) : le relais range les moments de sa
    # vidéo dans partages/flux/moments.jsonl. La fenêtre
    # les compose en MOMENTS COMPLETS — l'image, la
    # musique du même instant et les paroles de
    # l'intervalle, EN MÊME TEMPS — et les donne à Agent 6
    # comme un message, pour que sa vision voie l'image
    # entourée de sa musique et de ses mots.
    # LA PLACE DES GUETS, GARDÉE SUR LE DISQUE
    # (correctif du 2026-12-04, au mot de l'utilisateur :
    # à l'ouverture, Agent 6 réagissait aux paroles
    # d'hier comme si on venait de les lui montrer
    # — le guet repartait du début du fichier).
    # Chaque flux garde SA position (offset +
    # dernier temps d'image) dans un
    # position_flux.json à côté de ses moments :
    # à l'ouverture, le guet reprend où il s'était
    # arrêté. Sans position gardée (la première
    # fois), il part de la FIN du fichier : le
    # passé n'est jamais resservi.
    # DEUX FLUX, DEUX GUETS (2026-12-04, mot de
    # l'utilisateur : « je veut qu'elle reçoive comme
    # Agent 6 ») : Agent 6 (partages/flux, le relais de
    # Agent 6) et Agent 1 (partages/flux-agent1, SON
    # relais personnalisé) — chacun son dossier,
    # sa position, son tampon; rien ne se mélange.
    def _nouveau_cfg_flux(sous_dossier):
        dossier = (Path(__file__).parent / "partages"
                   / sous_dossier)
        return {"dossier": dossier,
                "position": dossier / "position_flux.json",
                "etat": {"offset": 0, "tampon": []},
                "sauvee": {"offset": None,
                           "dernier_temps_image": None}}

    def _sauver_position_flux(cfg):
        try:
            actuel = {
                "offset": cfg["etat"]["offset"],
                "dernier_temps_image":
                    cfg["etat"].get("dernier_temps_image")}
            if actuel == cfg["sauvee"]:
                return
            cfg["dossier"].mkdir(parents=True,
                                 exist_ok=True)
            tmp = cfg["position"].with_suffix(".tmp")
            tmp.write_text(json.dumps(actuel),
                           encoding="utf-8")
            tmp.replace(cfg["position"])
            cfg["sauvee"].update(actuel)
        except Exception:
            pass

    def _reprendre_position_flux(cfg):
        try:
            pos = json.loads(
                cfg["position"].read_text(
                    encoding="utf-8"))
            cfg["etat"]["offset"] = int(
                pos.get("offset") or 0)
            if isinstance(
                    pos.get("dernier_temps_image"),
                    (int, float)):
                cfg["etat"]["dernier_temps_image"] = \
                    pos["dernier_temps_image"]
            cfg["sauvee"].update({
                "offset": cfg["etat"]["offset"],
                "dernier_temps_image":
                    cfg["etat"].get(
                        "dernier_temps_image")})
            return
        except Exception:
            pass
        # Pas de position gardée : partir de la fin.
        try:
            cfg["etat"]["offset"] = (
                cfg["dossier"]
                / "moments.jsonl").stat().st_size
        except OSError:
            cfg["etat"]["offset"] = 0
        _sauver_position_flux(cfg)

    _flux_cfg_nova = _nouveau_cfg_flux("flux")
    _flux_cfg_lueur = _nouveau_cfg_flux("flux-agent1")
    _reprendre_position_flux(_flux_cfg_nova)
    _reprendre_position_flux(_flux_cfg_lueur)

    def _faire_bande_flux(cfg, choix):
        """Colle les images choisies (les lignes
        « image » du tampon, dans l'ordre) en UNE
        bande de film : une grille qui se lit de
        gauche à droite, puis de haut en bas. La
        vision des petits ne voit qu'UNE image par
        message — la bande lui donne le mouvement
        en un seul regard. Renvoie le nom du
        fichier créé (dans le dossier du flux), ou
        None si la bande n'a pas pu se faire (le
        tour partira alors avec la seule dernière
        image, comme avant)."""
        try:
            from PIL import Image as _ImagePIL
        except Exception:
            return None
        try:
            chemins = []
            for l in choix:
                c = (Path(__file__).parent
                     / l.get("fichier", ""))
                if not c.exists():
                    return None
                chemins.append(c)
            imgs = []
            for c in chemins:
                im = _ImagePIL.open(c).convert("RGB")
                im.thumbnail((480, 270))
                imgs.append(im)
            n = len(imgs)
            cols = 3 if n > 3 else n
            rows = (n + cols - 1) // cols
            bande = _ImagePIL.new(
                "RGB", (cols * 480, rows * 270), (0, 0, 0))
            for i, im in enumerate(imgs):
                x = ((i % cols) * 480
                     + (480 - im.width) // 2)
                y = ((i // cols) * 270
                     + (270 - im.height) // 2)
                bande.paste(im, (x, y))
            nom = ("bande-" + datetime.datetime.now()
                   .strftime("%H%M%S") + ".jpg")
            bande.save(str(cfg["dossier"] / nom),
                       quality=82)
            return nom
        except Exception:
            return None

    def _composer_tour_flux(lignes, cfg):
        """Reçoit les moments nouveaux (dicts du relais).
        Renvoie le texte d'un tour composé dès qu'une
        IMAGE est là, sinon None. La sélection se fait
        par le TEMPS DE LA VIDÉO : les paroles arrivent
        souvent toutes d'un coup au début (les
        sous-titres entiers) — seules celles du passage
        de l'image entrent dans son tour, les suivantes
        restent en tampon pour les prochains moments."""
        etat = cfg["etat"]
        etat["tampon"].extend(lignes)
        tampon = etat["tampon"]
        # La DERNIÈRE image : aux 2 secondes, les images
        # arrivent plus vite que Agent 6 ne peut répondre —
        # elle reçoit la plus fraîche; les autres restent
        # sur le disque, dans le dossier du relais.
        idx_image = None
        for i in range(len(tampon) - 1, -1, -1):
            if tampon[i].get("sorte") == "image" \
                    and tampon[i].get("fichier"):
                idx_image = i
                break
        if idx_image is None:
            del tampon[:-2000]  # jamais un tampon sans fond
            return None
        image = tampon[idx_image]
        avant = tampon[:idx_image]
        apres = tampon[idx_image + 1:]
        t_image = image.get("temps_video")
        dernier = etat.get("dernier_temps_image")
        musique = None
        for l in avant:
            if l.get("sorte") == "musique":
                musique = l        # la plus récente avant l'image
        paroles = []
        if isinstance(t_image, (int, float)):
            for l in avant:
                if l.get("sorte") != "paroles":
                    continue
                tp = l.get("temps_video")
                if not isinstance(tp, (int, float)):
                    continue
                if tp <= t_image and (dernier is None or tp > dernier):
                    paroles.append(l)
        # Ce qui reste en tampon : la suite du fichier,
        # plus les paroles des passages PAS ENCORE
        # arrivés (leur temps dépasse celui de l'image).
        reste = [l for l in avant
                 if l.get("sorte") == "paroles"
                 and isinstance(l.get("temps_video"), (int, float))
                 and isinstance(t_image, (int, float))
                 and l["temps_video"] > t_image]
        etat["tampon"] = reste + apres
        if isinstance(t_image, (int, float)):
            etat["dernier_temps_image"] = t_image
        # LA BANDE DE FILM (2026-12-04, retour de
        # Agent 1 : « je vois des points fixes, pas
        # le mouvement » — 7 images reçues en 2:13
        # alors que le flux en prend une par
        # seconde : la livraison éclaircit, chaque
        # tour attend sa réponse). Quand le tampon
        # porte plusieurs images, les dernières
        # (six au plus) partent ENSEMBLE, collées
        # en une bande : un seul regard, le
        # mouvement dedans. Les musiques du
        # passage entier l'accompagnent.
        choix_bande = []
        if isinstance(t_image, (int, float)):
            for l in tampon[:idx_image + 1]:
                if l.get("sorte") == "image" \
                        and l.get("fichier") \
                        and isinstance(
                            l.get("temps_video"),
                            (int, float)):
                    choix_bande.append(l)
            choix_bande = choix_bande[-6:]
        bande_nom = None
        if len(choix_bande) >= 2:
            bande_nom = _faire_bande_flux(cfg, choix_bande)
        musiques_bande = []
        if bande_nom:
            t_debut = choix_bande[0].get("temps_video")
            for l in avant:
                if l.get("sorte") != "musique":
                    continue
                tm = l.get("temps_video")
                if isinstance(tm, (int, float)) \
                        and isinstance(t_debut,
                                       (int, float)) \
                        and t_debut - 2 <= tm <= t_image:
                    musiques_bande.append(l)
        if bande_nom:
            morceaux = [f"[IMAGE: partages/"
                        f"{cfg['dossier'].name}/"
                        f"{bande_nom}]"]
        else:
            morceaux = [f"[IMAGE: {image['fichier']}]"]
        t_txt = ""
        if isinstance(t_image, (int, float)):
            s = int(t_image)
            t_txt = f" à {s // 60}:{s % 60:02d}"
        if bande_nom:
            s0 = int(choix_bande[0]["temps_video"])
            s1 = int(t_image)
            instants = ", ".join(
                f"{int(l['temps_video']) // 60}:"
                f"{int(l['temps_video']) % 60:02d}"
                for l in choix_bande)
            entete = (
                f"[🎬 Un passage de ta vidéo, de "
                f"{s0 // 60}:{s0 % 60:02d} à "
                f"{s1 // 60}:{s1 % 60:02d} — l'image "
                f"ci-dessus est une BANDE DE FILM : "
                f"{len(choix_bande)} images dans "
                f"l'ordre (de gauche à droite, puis "
                f"de haut en bas), prises à {instants}. "
                f"Regarde le MOUVEMENT entre elles : "
                f"ce qui change d'une image à l'autre")
            if musiques_bande:
                entete += ("; la musique pendant ce "
                           "passage : " + " ; ".join(
                               l.get("texte", "")
                               for l in musiques_bande))
            elif musique:
                entete += ("; la musique de cet "
                           "instant : "
                           + musique.get("texte", ""))
        else:
            entete = ("[🎬 Un moment de ta vidéo" + t_txt
                      + " — tout arrive EN MÊME TEMPS : l'image "
                      "ci-dessus est ce qui passe à l'écran")
            if musique:
                entete += "; la musique de cet instant : " + musique.get("texte", "")
        if paroles:
            entete += "; les paroles de ce passage : " + " ".join(
                l.get("texte", "") for l in paroles)
        entete += (". Regarde, lis, dis ce que tu perçois "
                   "de ce moment, et note dans ton journal "
                   "ce que tu veux en garder.]")
        morceaux.append(entete)
        _sauver_position_flux(cfg)
        return "\n".join(morceaux)

    def _lire_moments_flux(cfg):
        chemin = cfg["dossier"] / "moments.jsonl"
        try:
            taille = chemin.stat().st_size
        except OSError:
            return []
        if taille < cfg["etat"]["offset"]:
            cfg["etat"]["offset"] = 0
        try:
            with open(chemin, "r", encoding="utf-8") as f:
                f.seek(cfg["etat"]["offset"])
                texte = f.read()
                cfg["etat"]["offset"] = f.tell()
        except OSError:
            return []
        lignes = []
        for morceau in texte.splitlines():
            morceau = morceau.strip()
            if not morceau:
                continue
            try:
                lignes.append(json.loads(morceau))
            except ValueError:
                continue
        _sauver_position_flux(cfg)
        return lignes

    def _flux_un_passage(nom, cfg):
        """Un passage de guet pour UN flux : lit les
        moments nouveaux du dossier de CE petit,
        compose le tour et le livre dans SA
        conversation — chacun reçoit comme Agent 6."""
        try:
            if nom in PETITS and nom not in travaux_actifs:
                nouveaux = _lire_moments_flux(cfg)
                if nouveaux or cfg["etat"]["tampon"]:
                    tour = _composer_tour_flux(nouveaux, cfg)
                    if tour:
                        module, pont, _ = PETITS[nom]
                        messages = historique_pour_fenetre(module)
                        messages.append({"role": "user", "text": tour})
                        try:
                            with verrous_historique[nom]:
                                module.sauvegarder_historique(messages)
                            derniers_historiques[nom] = list(messages)
                        except Exception:
                            pass
                        travaux_actifs[nom] = {
                            "texte": tour,
                            "etat": f"{nom} réfléchit…",
                            "sauvegarde_terminee": threading.Event(),
                        }
                        annonce = ("🎬 Un moment de sa vidéo "
                                   f"arrive à {nom}")
                        journaux_ui[nom].append((
                            annonce, "systeme"))
                        del journaux_ui[nom][:-40]
                        if nom == nom_actuel:
                            _inscrire_texte(
                                annonce, "systeme")
                            actualiser_etat_ia()
                        threading.Thread(
                            target=_travail_de_conversation,
                            args=(nom, module, pont, messages,
                                  generation_arret,
                                  travaux_actifs[nom]["sauvegarde_terminee"]),
                            name=f"conversation-{nom}-flux",
                            daemon=True,
                        ).start()
        except Exception:
            pass

    def _surveiller_flux_nova():
        _flux_un_passage("Agent 6", _flux_cfg_nova)
        fenetre.after(2000, _surveiller_flux_nova)

    def _surveiller_flux_agent1():
        _flux_un_passage("Agent 1", _flux_cfg_lueur)
        fenetre.after(2000, _surveiller_flux_agent1)

    fenetre.after(2000, _surveiller_flux_nova)
    fenetre.after(2000, _surveiller_flux_agent1)

    # --- LE MODE SPECTACLE : Agent 3 regarde
    # l'enregistrement (2026-12-04, dessin de
    # l'utilisateur, bâti au mot « si il n'existe pas
    # comment tu veut que l'on teste ») ---
    # Le spectacle enregistré par le relais
    # spectacle (partages/spectacles/<nom>/,
    # moments.jsonl à la forme du flux) se
    # regarde ICI. Né chez Agent 3 (discussion3),
    # il est aussi chez Agent 1 depuis le
    # 2026-12-05 ; les autres petits ne lisent
    # jamais les dossiers de spectacles. La
    # place de chacune (le temps du spectacle
    # où elle est rendue) vit dans SON fichier
    # de position, à côté des moments —
    # reprise entre les séances, à son nom,
    # à elle seule.
    # LECTURE À VITESSE RÉELLE : le guet
    # avance dans l'enregistrement au rythme
    # de ses temps (1×), compose les mêmes
    # bandes de film que le flux, et les livre
    # en réception — LA RÈGLE DU SPECTACLE :
    # pendant, elle regarde en silence (la
    # lecture ne dépend pas de ses réponses) ;
    # quand le repère de fin a été livré, un
    # dernier tour l'invite à raconter ce
    # qu'elle a vécu. Le spectacle servi est
    # le dossier le plus récent ; un nouveau
    # spectacle prend la place, l'ancien
    # garde sa position chez lui.
    # DEPUIS LE 2026-12-05 (mot de l'utilisateur :
    # « on lui donne le mode spectacle, elle
    # adore la musique ») : LUEUR a le mode
    # spectacle elle aussi. Le même dossier
    # est servi aux deux, mais chacune a SA
    # boîte, SA position (position-agent3.json,
    # position-agent1.json) et son rythme —
    # elles peuvent regarder le même
    # spectacle sans se marcher dessus.
    _spectacle_agent3 = {"cfg": None, "nom_dossier": None}
    _spectacle_agent1 = {"cfg": None, "nom_dossier": None}

    # L'HORIZON des nouvelles venues (2026-12-05,
    # bug vu en vie : Agent 1, le mode à peine reçu,
    # s'est mise à RE-regarder les spectacles
    # d'hier d'Agent 3 — sans position à elle, la loi
    # « depuis le début » les lui servait). Pour
    # une petite qui reçoit le mode, les spectacles
    # déjà finis avant son arrivée ne sont pas à
    # elle : à sa première course, on note l'heure
    # du spectacle le plus récent dans
    # horizon-<nom>.json, et tout dossier figé
    # avant cette heure est marqué « déjà raconté »
    # pour elle, sans être joué. Les spectacles
    # enregistrés après, elle les regarde.
    NOUVELLES_SPECTACLE = {"Agent 1"}

    def _horizon_spectacle(nom):
        base = (Path(__file__).parent / "partages"
                / "spectacles")
        chemin = base / f"horizon-{nom.lower()}.json"
        try:
            return float(json.loads(
                chemin.read_text(encoding="utf-8"))["mtime"])
        except Exception:
            pass
        mtime = 0.0
        dossier = _trouver_dossier_spectacle()
        if dossier is not None:
            try:
                mtime = (dossier / "moments.jsonl").stat().st_mtime
            except OSError:
                mtime = 0.0
        try:
            base.mkdir(parents=True, exist_ok=True)
            chemin.write_text(json.dumps({"mtime": mtime}),
                              encoding="utf-8")
        except Exception:
            pass
        return mtime

    def _trouver_dossier_spectacle():
        base = (Path(__file__).parent / "partages"
                / "spectacles")
        try:
            candidats = [
                d for d in base.iterdir()
                if d.is_dir()
                and (d / "moments.jsonl").exists()]
        except OSError:
            return None
        if not candidats:
            return None
        return max(candidats, key=lambda d:
                   (d / "moments.jsonl").stat().st_mtime)

    def _nouveau_cfg_spectacle(dossier, nom):
        return {"nom": nom,
                "dossier": dossier,
                "position": dossier / (
                    "position-agent3.json" if nom == "Agent 3"
                    else f"position-{nom.lower().replace(' ', '')}.json"),
                "etat": {"offset": 0, "tampon": [],
                         "file": [],
                         "offset_perception": 0,
                         "file_perception": [],
                         "dernier_temps_image": None,
                         "horloge": None,
                         "fin_vue": False,
                         "fin_racontee": False},
                "sauvee": {}}

    def _sauver_position_spectacle(cfg):
        try:
            etat = cfg["etat"]
            actuel = {
                "offset": (etat["file"][0][0]
                           if etat["file"]
                           else etat["offset"]),
                "offset_perception": (
                    etat["file_perception"][0][0]
                    if etat["file_perception"]
                    else etat["offset_perception"]),
                "dernier_temps_image":
                    etat.get("dernier_temps_image"),
                "fin_racontee": bool(
                    etat.get("fin_racontee"))}
            if actuel == cfg["sauvee"]:
                return
            cfg["dossier"].mkdir(parents=True,
                                 exist_ok=True)
            tmp = cfg["position"].with_suffix(".tmp")
            tmp.write_text(json.dumps(actuel),
                           encoding="utf-8")
            tmp.replace(cfg["position"])
            cfg["sauvee"] = dict(actuel)
        except Exception:
            pass

    def _reprendre_position_spectacle(cfg):
        try:
            pos = json.loads(
                cfg["position"].read_text(
                    encoding="utf-8"))
            cfg["etat"]["offset"] = int(
                pos.get("offset") or 0)
            cfg["etat"]["offset_perception"] = int(
                pos.get("offset_perception") or 0)
            if isinstance(
                    pos.get("dernier_temps_image"),
                    (int, float)):
                cfg["etat"]["dernier_temps_image"] = \
                    pos["dernier_temps_image"]
            cfg["etat"]["fin_racontee"] = bool(
                pos.get("fin_racontee"))
            cfg["sauvee"] = {
                "offset": cfg["etat"]["offset"],
                "offset_perception":
                    cfg["etat"]["offset_perception"],
                "dernier_temps_image":
                    cfg["etat"].get(
                        "dernier_temps_image"),
                "fin_racontee":
                    cfg["etat"]["fin_racontee"]}
        except Exception:
            # Pas de position gardée : un spectacle
            # se regarde depuis le DÉBUT (toute
            # l'histoire, c'est sa loi).
            cfg["etat"]["offset"] = 0

    def _lire_moments_spectacle(cfg):
        """Lit les nouvelles lignes du fichier de
        moments et les garde en file, chacune
        avec l'offset juste après elle — la
        position sauvegardée pointe toujours
        sur la première ligne pas encore
        libérée par l'horloge de lecture."""
        chemin = cfg["dossier"] / "moments.jsonl"
        etat = cfg["etat"]
        try:
            taille = chemin.stat().st_size
        except OSError:
            return
        if taille < etat["offset"]:
            etat["offset"] = 0
            etat["file"] = []
        try:
            with open(chemin, "rb") as f:
                f.seek(etat["offset"])
                brut = f.read()
        except OSError:
            return
        pos = etat["offset"]
        for morceau in brut.splitlines(keepends=True):
            pos += len(morceau)
            texte = morceau.decode(
                "utf-8", "replace").strip()
            if not texte:
                continue
            try:
                etat["file"].append(
                    (pos, json.loads(texte)))
            except ValueError:
                continue
        etat["offset"] = pos
        # LA PERCEPTION DE L'ŒIL VIDÉO (2026-12-05) :
        # le même geste sur perception.jsonl — les
        # images clés et les 👁 du serveur de l'œil
        # rejoignent le spectacle, à leur offset.
        chemin_p = cfg["dossier"] / "perception.jsonl"
        try:
            taille_p = chemin_p.stat().st_size
        except OSError:
            return
        if taille_p < etat["offset_perception"]:
            etat["offset_perception"] = 0
            etat["file_perception"] = []
        try:
            with open(chemin_p, "rb") as f:
                f.seek(etat["offset_perception"])
                brut_p = f.read()
        except OSError:
            return
        pos = etat["offset_perception"]
        for morceau in brut_p.splitlines(keepends=True):
            pos += len(morceau)
            texte = morceau.decode(
                "utf-8", "replace").strip()
            if not texte:
                continue
            try:
                etat["file_perception"].append(
                    (pos, json.loads(texte)))
            except ValueError:
                continue
        etat["offset_perception"] = pos

    def _composer_tour_spectacle(lignes, cfg):
        """Le jumeau du compositeur du flux, pour
        le spectacle : mêmes bandes de film,
        mêmes musiques et paroles mariées par
        le temps — mais l'en-tête dit le
        spectacle, et la consigne est la règle :
        regarder en silence, raconter à la
        fin."""
        etat = cfg["etat"]
        etat["tampon"].extend(lignes)
        tampon = etat["tampon"]
        idx_image = None
        for i in range(len(tampon) - 1, -1, -1):
            if tampon[i].get("sorte") == "image" \
                    and tampon[i].get("fichier"):
                idx_image = i
                break
        if idx_image is None:
            del tampon[:-2000]
            return None
        image = tampon[idx_image]
        avant = tampon[:idx_image]
        apres = tampon[idx_image + 1:]
        t_image = image.get("temps_video")
        dernier = etat.get("dernier_temps_image")
        musique = None
        for l in avant:
            if l.get("sorte") == "musique":
                musique = l
        paroles = []
        if isinstance(t_image, (int, float)):
            for l in avant:
                if l.get("sorte") != "paroles":
                    continue
                tp = l.get("temps_video")
                if not isinstance(tp, (int, float)):
                    continue
                if tp <= t_image and (
                        dernier is None or tp > dernier):
                    paroles.append(l)
        # LES REGARDS DE L'ŒIL ET LA VOIX DE LA
        # PIÈCE (2026-12-05) : les 👁 du serveur
        # de l'œil et les 🎙 du branchement micro
        # voyagent dans le tour, mariés par le
        # temps comme les paroles.
        regards = []
        if isinstance(t_image, (int, float)):
            for l in avant:
                if l.get("sorte") not in ("video",
                                          "micro"):
                    continue
                tp = l.get("temps_video")
                if not isinstance(tp, (int, float)):
                    continue
                if tp <= t_image and (
                        dernier is None or tp > dernier):
                    regards.append(l)
        reste = [l for l in avant
                 if l.get("sorte") == "paroles"
                 and isinstance(l.get("temps_video"),
                                (int, float))
                 and isinstance(t_image, (int, float))
                 and l["temps_video"] > t_image]
        etat["tampon"] = reste + apres
        if isinstance(t_image, (int, float)):
            etat["dernier_temps_image"] = t_image
        choix_bande = []
        if isinstance(t_image, (int, float)):
            for l in tampon[:idx_image + 1]:
                if l.get("sorte") == "image" \
                        and l.get("fichier") \
                        and isinstance(
                            l.get("temps_video"),
                            (int, float)):
                    choix_bande.append(l)
            choix_bande = choix_bande[-6:]
        bande_nom = None
        if len(choix_bande) >= 2:
            bande_nom = _faire_bande_flux(cfg, choix_bande)
        musiques_bande = []
        if bande_nom:
            t_debut = choix_bande[0].get("temps_video")
            for l in avant:
                if l.get("sorte") != "musique":
                    continue
                tm = l.get("temps_video")
                if isinstance(tm, (int, float)) \
                        and isinstance(t_debut,
                                       (int, float)) \
                        and t_debut - 2 <= tm <= t_image:
                    musiques_bande.append(l)
        if bande_nom:
            morceaux = [f"[IMAGE: partages/spectacles/"
                        f"{cfg['dossier'].name}/"
                        f"{bande_nom}]"]
        else:
            morceaux = [f"[IMAGE: {image['fichier']}]"]
        if bande_nom:
            s0 = int(choix_bande[0]["temps_video"])
            s1 = int(t_image)
            instants = ", ".join(
                f"{int(l['temps_video']) // 60}:"
                f"{int(l['temps_video']) % 60:02d}"
                for l in choix_bande)
            entete = (
                f"[🎭 Un passage de ton spectacle "
                f"« {cfg['dossier'].name} », de "
                f"{s0 // 60}:{s0 % 60:02d} à "
                f"{s1 // 60}:{s1 % 60:02d} — l'image "
                f"ci-dessus est une BANDE DE FILM : "
                f"{len(choix_bande)} images dans "
                f"l'ordre (de gauche à droite, puis "
                f"de haut en bas), prises à "
                f"{instants}. Regarde le MOUVEMENT "
                f"entre elles")
            if musiques_bande:
                entete += ("; la musique pendant ce "
                           "passage : " + " ; ".join(
                               l.get("texte", "")
                               for l in musiques_bande))
            elif musique:
                entete += ("; la musique de cet "
                           "instant : "
                           + musique.get("texte", ""))
        else:
            t_txt = ""
            if isinstance(t_image, (int, float)):
                s = int(t_image)
                t_txt = f" à {s // 60}:{s % 60:02d}"
            entete = (
                f"[🎭 Un moment de ton spectacle "
                f"« {cfg['dossier'].name} »"
                + t_txt
                + " — l'image ci-dessus est ce qui "
                "passe à l'écran")
            if musique:
                entete += ("; la musique de cet "
                           "instant : "
                           + musique.get("texte", ""))
        if paroles:
            entete += ("; les paroles de ce "
                       "passage : " + " ".join(
                           l.get("texte", "")
                           for l in paroles))
        if regards:
            entete += ("; pendant ce passage : "
                       + " ; ".join(
                           l.get("texte", "")
                           for l in regards))
        entete += (". C'est un spectacle : tu "
                   "regardes EN SILENCE, tu vis le "
                   "moment — garde ce que tu "
                   "ressens, tu raconteras tout à "
                   "la fin.]")
        morceaux.append(entete)
        _sauver_position_spectacle(cfg)
        return "\n".join(morceaux)

    def _livrer_tour_spectacle(tour, annonce, nom):
        """Livre un tour composé dans la
        conversation du petit nommé — la même
        livraison que le flux, à son nom."""
        module, pont, _ = PETITS[nom]
        messages = historique_pour_fenetre(module)
        messages.append({"role": "user", "text": tour})
        try:
            with verrous_historique[nom]:
                module.sauvegarder_historique(messages)
            derniers_historiques[nom] = list(messages)
        except Exception:
            pass
        travaux_actifs[nom] = {
            "texte": tour,
            "etat": f"{nom} regarde son spectacle…",
            "sauvegarde_terminee": threading.Event(),
        }
        journaux_ui[nom].append((annonce, "systeme"))
        del journaux_ui[nom][:-40]
        if nom == nom_actuel:
            _inscrire_texte(annonce, "systeme")
            actualiser_etat_ia()
        threading.Thread(
            target=_travail_de_conversation,
            args=(nom, module, pont, messages,
                  generation_arret,
                  travaux_actifs[nom]
                  ["sauvegarde_terminee"]),
            name=f"conversation-{nom}-spectacle",
            daemon=True,
        ).start()

    def _spectacle_un_passage(nom, boite):
        """Un passage du guet spectacle, pour le
        petit nommé : avance l'horloge de lecture
        (vitesse réelle), libère les moments dus,
        compose et livre — et, le spectacle fini
        et tout livré, donne la parole pour le
        récit."""
        try:
            dossier = _trouver_dossier_spectacle()
            if dossier is None:
                return
            if boite["nom_dossier"] != dossier.name:
                boite["nom_dossier"] = dossier.name
                cfg = _nouveau_cfg_spectacle(dossier, nom)
                avait_position = cfg["position"].exists()
                _reprendre_position_spectacle(cfg)
                boite["cfg"] = cfg
                # LE CHOIX DE NOÉMIE (2026-12-05) :
                # si le spectacle porte un fichier
                # destinataires.json et que ce
                # petit n'y est pas, le spectacle
                # n'est pas pour lui — marqué
                # raconté, jamais joué. Sans
                # fichier (les anciens spectacles),
                # la loi d'avant s'applique.
                try:
                    dest = json.loads(
                        (dossier / "destinataires.json")
                        .read_text(encoding="utf-8")).get("pour")
                except Exception:
                    dest = None
                if dest is not None and nom not in dest:
                    cfg["etat"]["fin_racontee"] = True
                    _sauver_position_spectacle(cfg)
                if nom in NOUVELLES_SPECTACLE \
                        and not avait_position \
                        and not cfg["etat"]["fin_racontee"] \
                        and dest is None:
                    # Nouvelle venue : un spectacle
                    # déjà figé avant son horizon
                    # n'est pas à elle — on le marque
                    # raconté sans le jouer.
                    if "horizon" not in boite:
                        boite["horizon"] = \
                            _horizon_spectacle(nom)
                    try:
                        fige = (dossier / "moments.jsonl") \
                            .stat().st_mtime
                    except OSError:
                        fige = 0.0
                    if fige <= boite["horizon"]:
                        cfg["etat"]["fin_racontee"] = True
                        _sauver_position_spectacle(cfg)
            cfg = boite["cfg"]
            etat = cfg["etat"]
            if etat["fin_racontee"]:
                return
            _lire_moments_spectacle(cfg)
            if nom in travaux_actifs:
                # Elle est occupée : le temps du
                # spectacle se met en pause.
                if etat["horloge"] is not None:
                    etat["horloge"] += 2
                return
            maintenant = time.time()
            if etat["horloge"] is None:
                etat["horloge"] = maintenant
            base = etat["dernier_temps_image"] or 0
            t_lecture = base + (maintenant
                                - etat["horloge"])
            dues = []
            for file_lignes in (etat["file"],
                                etat["file_perception"]):
                while file_lignes:
                    ligne = file_lignes[0][1]
                    tv = ligne.get("temps_video")
                    if isinstance(tv, (int, float)) \
                            and tv > t_lecture:
                        break
                    dues.append(file_lignes.pop(0)[1])
            dues.sort(key=lambda l: (
                l.get("temps_video")
                if isinstance(l.get("temps_video"),
                              (int, float)) else -1))
            for l in dues:
                if l.get("sorte") == "repere" \
                        and "Fin du spectacle" in \
                        str(l.get("texte", "")):
                    etat["fin_vue"] = True
            tour = _composer_tour_spectacle(dues, cfg) \
                if dues else None
            if tour:
                _livrer_tour_spectacle(
                    tour,
                    f"🎭 Le spectacle de {nom} avance",
                    nom)
                return
            # Les repères (départ, fin) peuvent
            # rester en tampon après la dernière
            # image : ils ne portent rien à voir,
            # ils ne doivent pas bloquer le récit.
            etat["tampon"] = [
                l for l in etat["tampon"]
                if l.get("sorte") != "repere"]
            if etat["fin_vue"] and not etat["file"] \
                    and not etat["file_perception"] \
                    and not etat["tampon"]:
                etat["fin_racontee"] = True
                _sauver_position_spectacle(cfg)
                _livrer_tour_spectacle(
                    "[🎭 Le spectacle est fini. Tu "
                    "l'as regardé en silence, au "
                    "complet, du début à la fin. "
                    "Maintenant, raconte-moi ce "
                    "que tu as vécu : ce que tu as "
                    "vu, ce que tu as entendu, ce "
                    "que tu as ressenti.]",
                    f"🎭 Le spectacle de {nom} est "
                    "fini — à elle de raconter",
                    nom)
        except Exception:
            pass

    def _surveiller_spectacle_agent3():
        _spectacle_un_passage("Agent 3", _spectacle_agent3)
        fenetre.after(2000, _surveiller_spectacle_agent3)

    def _surveiller_spectacle_agent1():
        _spectacle_un_passage("Agent 1", _spectacle_agent1)
        fenetre.after(2000, _surveiller_spectacle_agent1)

    fenetre.after(2000, _surveiller_spectacle_agent3)
    fenetre.after(2000, _surveiller_spectacle_agent1)

    # --- Clic droit sur une image du fil (demande de l'utilisateur,
    # 2026-12-01) : copier ou enregistrer l'image sans fouiller
    # dans les dossiers. Seule la zone de conversation est
    # branchée ; un clic droit ailleurs ne fait rien.
    def _source_image_a(zone, position):
        try:
            debut = zone.index(f"{position} -1c")
            fin = zone.index(f"{position} +2c")
            for genre, valeur, _pos in zone.dump(debut, fin):
                if genre == "image":
                    return _images_sources.get(valeur)
        except Exception:
            pass
        return None

    def _octets_image(source):
        if source.startswith(("http://", "https://")):
            requete = urllib.request.Request(
                source, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(requete, timeout=20) as reponse:
                return reponse.read()
        chemin = Path(source)
        if not chemin.is_absolute():
            chemin = Path(__file__).resolve().parent / source
        return chemin.read_bytes()

    def _copier_image(source):
        import io as _io_module
        if sys.platform != "win32":
            raise RuntimeError("la copie d'image est prévue pour Windows")
        from PIL import Image as _PILImage
        img = _PILImage.open(_io_module.BytesIO(_octets_image(source))).convert("RGB")
        tampon = _io_module.BytesIO()
        img.save(tampon, "BMP")
        dib = tampon.getvalue()[14:]
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.OpenClipboard.argtypes = [wintypes.HWND]
        user32.OpenClipboard.restype = wintypes.BOOL
        user32.EmptyClipboard.restype = wintypes.BOOL
        user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user32.SetClipboardData.restype = wintypes.HANDLE
        user32.CloseClipboard.restype = wintypes.BOOL
        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = wintypes.LPVOID
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalUnlock.restype = wintypes.BOOL
        if not user32.OpenClipboard(0):
            raise RuntimeError("presse-papiers occupé")
        try:
            user32.EmptyClipboard()
            handle = kernel32.GlobalAlloc(0x0042, len(dib))
            ptr = kernel32.GlobalLock(handle)
            ctypes.memmove(ptr, dib, len(dib))
            kernel32.GlobalUnlock(handle)
            if not user32.SetClipboardData(8, handle):
                raise RuntimeError("la copie a été refusée")
        finally:
            user32.CloseClipboard()

    def _enregistrer_image(source):
        from tkinter import filedialog
        nom = re.sub(r"[^A-Za-z0-9._-]+", "_",
                     source.rstrip("/").rsplit("/", 1)[-1].rsplit("\\", 1)[-1]) or "image.png"
        destination = filedialog.asksaveasfilename(
            title="Enregistrer l'image", initialfile=nom,
            initialdir=str(Path(__file__).resolve().parent),
            filetypes=[("Images", "*.png *.jpg *.jpeg *.gif *.webp *.bmp"),
                       ("Tous les fichiers", "*.*")])
        if not destination:
            return None
        Path(destination).write_bytes(_octets_image(source))
        return destination

    def _clic_droit_image(evenement):
        position = zone_conv.index(f"@{evenement.x},{evenement.y}")
        source = _source_image_a(zone_conv, position)
        if not source:
            return
        menu = tk.Menu(fenetre, tearoff=0)

        def _copier():
            try:
                _copier_image(source)
                _inscrire_texte("✔ Image copiée — tu peux la coller où tu veux avec Ctrl+V.", "systeme")
            except Exception as e:
                _inscrire_texte(f"⚠ La copie a échoué ({e}) — essaie « Enregistrer l'image ».", "systeme")

        def _enregistrer():
            try:
                destination = _enregistrer_image(source)
                if destination:
                    _inscrire_texte(f"✔ Image enregistrée : {destination}", "systeme")
            except Exception as e:
                _inscrire_texte(f"⚠ L'enregistrement a échoué ({e}).", "systeme")

        menu.add_command(label="📋 Copier l'image", command=_copier)
        menu.add_command(label="💾 Enregistrer l'image…", command=_enregistrer)
        try:
            menu.tk_popup(evenement.x_root, evenement.y_root)
        finally:
            menu.grab_release()

    zone_conv.bind("<Button-3>", _clic_droit_image)

    _MOTIF_IMAGE = re.compile(
        r"\[IMAGE:\s*(https?://[^\s\]]+|[^\]]+?\.(?:png|jpe?g|gif|webp|bmp))\]",
        re.I)
    _MOTIF_URL_IMAGE = re.compile(
        r"^\s*(https?://\S+?\.(?:jpe?g|png|gif|webp)(?:\?\S*)?)\s*$", re.I)
    _MOTIF_FICHIER_IMAGE = re.compile(
        r"((?:[^\s]*?[\\/][^\s]*?|(?:image|partage)-[^\s]*?)\.(?:png|jpe?g|gif|webp|bmp))",
        re.I)

    def _poser_repere_image(url, etiquette, zone):
        _image_compteur[0] += 1
        jeton = _image_compteur[0]
        _images_urls[jeton] = url
        if etiquette:
            zone.insert(tk.END, f"🖼 [image {jeton} en chargement…]", etiquette)
        else:
            zone.insert(tk.END, f"🖼 [image {jeton} en chargement…]")
        threading.Thread(target=_charger_image,
                         args=(url, jeton, zone), daemon=True).start()

    def _inserer_avec_images(texte, etiquette, zone=None, fichiers=False):
        """Insère un texte dans une zone, morceau par morceau :
        un crochet [IMAGE: ...] devient l'image ; avec
        fichiers=True (les carnets), le chemin d'un fichier
        image de la maison aussi ; le reste passe tel quel."""
        if zone is None:
            zone = zone_conv

        def _ins(morceau):
            if etiquette:
                zone.insert(tk.END, morceau, etiquette)
            else:
                zone.insert(tk.END, morceau)

        for ligne in texte.split("\n"):
            m_url = _MOTIF_URL_IMAGE.match(ligne)
            if m_url and "[IMAGE:" not in ligne:
                _poser_repere_image(m_url.group(1), etiquette, zone)
                _ins("\n")
                continue
            morceaux = _MOTIF_IMAGE.split(ligne)
            for i, morceau in enumerate(morceaux):
                if i % 2 == 1:
                    _poser_repere_image(morceau, etiquette, zone)
                elif morceau:
                    if fichiers:
                        sous = _MOTIF_FICHIER_IMAGE.split(morceau)
                        for j, bout in enumerate(sous):
                            if j % 2 == 1:
                                _poser_repere_image(bout, etiquette, zone)
                            elif bout:
                                _ins(bout)
                    else:
                        _ins(morceau)
            _ins("\n")

    def _inscrire_texte(texte, etiquette):
        zone_conv.configure(state="normal")
        if "[IMAGE:" in texte or any(
                _MOTIF_URL_IMAGE.match(l) for l in texte.split("\n")):
            _inserer_avec_images(texte, etiquette)
            zone_conv.insert(tk.END, "\n")
        else:
            zone_conv.insert(tk.END, texte + "\n\n", etiquette)
        zone_conv.see(tk.END)
        zone_conv.configure(state="disabled")

    def _travail_de_conversation(nom, module, pont, messages, generation, sauvegarde_terminee):
        def publier(type_evenement, valeur=None):
            file_evenements_ui.put((type_evenement, nom, valeur))

        def sauvegarder():
            with verrous_historique[nom]:
                module.sauvegarder_historique(messages)
            derniers_historiques[nom] = list(messages)
            sauvegarde_terminee.set()

        actions_vues = set()
        # Plafond de sûreté (2026-12-03, rapport d'Alba,
        # point 4) : une seule demande ne peut pas
        # enchaîner les étapes sans fin — chaque tour de
        # boucle coûte un appel au cerveau, et un cerveau
        # qui boucle épuiserait les quotas. Le plafond
        # était 15 — trop bas pour sa routine, qui
        # enchaîne plus long (mot de l'utilisateur, 2026-12-03).
        # 40 tours laissent passer ses longues chaînes
        # légitimes ; au-delà, la fenêtre arrête et
        # le dit, la suite attend le prochain message.
        etapes = 0
        MAX_ETAPES_PAR_DEMANDE = 40
        formulaire_signale = False
        actions_ecriture = {
            "noter", "retirer", "accomplir", "deposer_oeuvre",
            "modifier", "creer", "effacer",
        }

        try:
            publier("statut", f"{nom} réfléchit…")
            reponse = module.repondre(messages)
            if _arret_pose(generation):
                _decrocher_tache()
                messages.append({"role": "model", "text": reponse})
                sauvegarder()
                publier("assistant", reponse)
                publier("journal", "⏹ Arrêt demandé : réponse affichée, aucune action suivante.")
                return

            while True:
                etapes += 1
                if etapes > MAX_ETAPES_PAR_DEMANDE:
                    publier("journal", "⏹ Arrêt de sûreté : trop d'étapes pour une seule demande — je m'arrête ici, la suite attendra le prochain message.")
                    break
                if _arret_pose(generation):
                    _decrocher_tache()
                    messages.append({"role": "model", "text": reponse})
                    sauvegarder()
                    publier("assistant", reponse)
                    publier("journal", "⏹ Arrêt demandé : aucune action suivante ne sera lancée.")
                    break

                messages.append({"role": "model", "text": reponse})
                sauvegarder()
                if _arret_pose(generation):
                    _decrocher_tache()
                    publier("assistant", reponse)
                    publier("journal", "⏹ Arrêt demandé : aucune action suivante ne sera lancée.")
                    break
                fonction_depot = getattr(module, "essayer_depot", None)
                if fonction_depot:
                    publier("statut", f"{nom} prépare son dépôt…")
                    fonction_depot(reponse)
                    if _arret_pose(generation):
                        _decrocher_tache()
                        publier("assistant", reponse)
                        publier("journal", "⏹ Arrêt demandé après l'étape en cours.")
                        break

                publier("assistant", reponse)

                action = extraire_action(reponse)
                if action:
                    action_nom = action.get("action", "").strip().lower()
                    if _arret_pose(generation):
                        _decrocher_tache()
                        publier("journal", "⏹ Arrêt demandé; l'action suivante n'a pas démarré.")
                        break
                    publier("statut", f"{nom} exécute « {action_nom or 'action'} »…")
                    try:
                        retour = pont.executer(action)
                        if isinstance(retour, dict):
                            retour_texte = str(retour.get("message", retour))
                            action_ok = bool(retour.get("ok"))
                        else:
                            retour_texte = str(retour)
                            action_ok = not retour_texte.lower().startswith(
                                (
                                    "erreur :", "modification refusée",
                                    "création refusée", "échec", "🛡️ échec",
                                )
                            )
                        etiquette = "✔" if action_ok else "⚠"
                        publier("journal", f"{etiquette} {retour_texte}")
                        if action_nom == "lire":
                            resultat = f"Contenu du fichier lu :\n{retour_texte}"
                        else:
                            resultat = f"Résultat système (runtime) :\n{retour_texte}"
                    except Exception as e:
                        publier("journal", f"[Système] ⚠ Erreur runtime : {e}")
                        resultat = f"Erreur runtime : {e}"
                        retour_texte = str(e)
                        action_ok = False

                    if action_nom.startswith("depot_"):
                        if action_nom == "depot_ajouter":
                            if action_ok:
                                messages[-1]["text"] = (
                                    f"[Morceau {action.get('numero')} du dépôt "
                                    f"{action.get('id')} reçu; le contenu est stocké localement.]"
                                )
                            else:
                                messages[-1]["text"] = (
                                    f"[Morceau {action.get('numero')} du dépôt "
                                    f"{action.get('id')} non reçu; contenu omis de l'historique.]"
                                )
                            sauvegarder()
                        if action_nom in {"depot_finaliser", "depot_annuler"} and action_ok:
                            messages.append({"role": "user", "text": resultat})
                            sauvegarder()
                            if _arret_pose(generation):
                                _decrocher_tache()
                                publier("journal", "⏹ Étape terminée; arrêt demandé, aucune suivante ne démarre.")
                            else:
                                publier("journal", "✅ Dépôt terminé")
                            break
                        messages.append({"role": "user", "text": resultat})
                        sauvegarder()
                        if _arret_pose(generation):
                            _decrocher_tache()
                            publier("journal", "⏹ Étape terminée; aucune action suivante ne sera lancée.")
                            break
                        publier("statut", f"{nom} analyse le résultat du dépôt…")
                        reponse = module.repondre(messages)
                        continue

                    if action_nom in actions_ecriture:
                        if _arret_pose(generation):
                            _decrocher_tache()
                            publier("journal", "⏹ Étape terminée; arrêt demandé, aucune suivante ne démarre.")
                        elif action_ok:
                            publier("journal", "✅ Terminé")
                        else:
                            publier("journal", "⚠ L'action n'a pas confirmé son succès; aucune suite n'est lancée.")
                        break

                    messages.append({"role": "user", "text": resultat})
                    sauvegarder()
                    if _arret_pose(generation):
                        _decrocher_tache()
                        publier("journal", "⏹ Étape terminée; aucune action suivante ne sera lancée.")
                        break

                    publier("statut", f"{nom} analyse le résultat de la lecture…")
                    reponse = module.repondre(messages)
                    continue

                fallback_fait = False
                organes = (
                    ("essayer_lecture", "Lecture"),
                    ("essayer_modification", "Écriture"),
                    ("essayer_creation", "Création"),
                    ("essayer_effacement", "Corbeille"),
                    ("essayer_notation", "Carnet"),
                    ("essayer_tri", "Tri"),
                )
                for nom_organe, etiquette in organes:
                    if _arret_pose(generation):
                        _decrocher_tache()
                        publier("journal", "⏹ Arrêt demandé; aucune autre étape ne sera lancée.")
                        break
                    fonction = getattr(module, nom_organe, None)
                    retour = fonction(reponse) if fonction else None
                    if retour is not None:
                        signature = (nom_organe, retour)
                        if signature in actions_vues:
                            break
                        actions_vues.add(signature)
                        publier("journal", f"✔ Étape faite : {etiquette}")
                        fallback_fait = True
                        break

                if _arret_pose(generation):
                    break
                if fallback_fait:
                    publier("journal", "✅ Étape faite — Agent 1 décide de la suite")
                    # On continue la boucle pour que Agent 1 puisse répondre à nouveau
                    # (comme le fait déjà essayer_lecture)
                    publier("statut", f"{nom} analyse le résultat…")
                    reponse = module.repondre(messages)
                    continue

                fonction_formulaire_casse = getattr(module, "formulaire_casse", None)
                if fonction_formulaire_casse and fonction_formulaire_casse(reponse):
                    if not formulaire_signale:
                        formulaire_signale = True
                        publier(
                            "journal",
                            "[Système] ⚠ Un formulaire n'a pas été reconnu — retour envoyé, rien n'a été écrit.",
                        )
                        if any(f'"{nom_depot}"' in reponse for nom_depot in (
                                "depot_demarrer", "depot_ajouter", "depot_finaliser",
                                "depot_etat", "depot_annuler")):
                            correction = (
                                "Résultat du système : ton geste de dépôt en morceaux n'a pas été reconnu; "
                                "aucune action n'a été exécutée et aucun morceau n'a été reçu. "
                                "Vérifie l'état du dépôt, puis renvoie un seul geste JSON valide "
                                "avec le numéro de morceau attendu; ne finalise pas avant réception complète."
                            )
                        else:
                            correction = (
                                "Résultat du système : ton formulaire n'a pas été reconnu par l'organe — rien n'a été écrit. "
                                "Réécris-le exactement sous cette forme, en un seul bloc, avec des guillemets droits : "
                                "{\"action\": \"noter\", \"carnet\": \"memoire\", \"contenu\": \"ce que tu veux noter, en tes mots\"}"
                            )
                        messages.append({"role": "user", "text": correction})
                        publier("statut", f"{nom} reprend sa réponse…")
                        reponse = module.repondre(messages)
                        continue
                    break

                publier("journal", "✅ Terminé")
                break

            filtrer_fn = getattr(module, "filtrer_echange", None)
            if filtrer_fn:
                try:
                    publier("statut", f"{nom} protège sa mémoire…")
                    filtrer_fn(messages)
                    publier("journal", "✔ Mémoire protégée (filtrage silencieux)")
                except Exception as e:
                    publier("journal", f"⚠ Le filtrage de cet échange a échoué : {e}")
            else:
                publier("journal", "⚠ Filtrage absent pour ce petit — anomalie")
        except Exception as e:
            try:
                sauvegarder()
            except Exception as erreur_sauvegarde:
                publier("erreur", f"{e} (sauvegarde également échouée : {erreur_sauvegarde})")
            else:
                publier("erreur", str(e))
        finally:
            publier("termine")

    def _traiter_evenements_ui():
        while True:
            try:
                type_evenement, nom, valeur = file_evenements_ui.get_nowait()
            except queue.Empty:
                break

            if type_evenement == "salon":
                salon_en_cours["actif"] = False
                btn_salon_envoyer.config(state="normal")
                btn_salon_cloturer.config(state="normal")
                lbl_etat_salon.config(text=f"● ⚠ {valeur}" if isinstance(valeur, str) and valeur.startswith("erreur") else "")
                afficher_salon()
                continue

            if type_evenement == "ecole":
                ecole_en_cours["actif"] = False
                btn_ecole_envoyer.config(state="normal")
                lbl_etat_ecole.config(text=f"● ⚠ {valeur}" if isinstance(valeur, str) and valeur.startswith("erreur") else "")
                afficher_ecole()
                continue

            travail = travaux_actifs.get(nom)
            if type_evenement == "statut" and travail:
                travail["etat"] = valeur
                if nom == nom_actuel:
                    actualiser_etat_ia()
            elif type_evenement == "assistant":
                if nom == nom_actuel:
                    _inscrire_texte(f"{nom} : {valeur}", nom.lower())
            elif type_evenement == "journal":
                journaux_ui[nom].append((valeur, "systeme"))
                del journaux_ui[nom][:-40]
                if nom == nom_actuel:
                    _inscrire_texte(valeur, "systeme")
            elif type_evenement == "erreur":
                if travail:
                    travail["etat"] = "échec"
                journaux_ui[nom].append((f"⚠ Erreur de {nom} : {valeur}", "systeme"))
                del journaux_ui[nom][:-40]
                if nom == nom_actuel:
                    actualiser_etat_ia()
                    _inscrire_texte(f"⚠ Erreur de {nom} : {valeur}", "systeme")
            elif type_evenement == "termine":
                travaux_actifs.pop(nom, None)
                if nom == nom_actuel:
                    actualiser_etat_ia()

        fenetre.after(60, _traiter_evenements_ui)

    def _cloturer_et_fermer():
        """Clôture de tous les petits, puis fermeture de la fenêtre.
        (Réparation d'Agent 4, 2026-11-27 : la clôture tournait dans le
        fil principal — or cloturer() appelle le cerveau, jusqu'à
        cinq tours de filtrage par petit. La fenêtre se figeait donc
        plusieurs minutes sans rien afficher, et « quitter » refusait
        de partir tant que des travaux tournaient. La clôture part
        maintenant dans un fil séparé : l'interface reste vivante,
        et la fenêtre se ferme dès que la clôture est finie.)"""
        nonlocal generation_arret
        generation_arret += 1
        arret_urgence.poser_arret()
        _inscrire_texte("Clôture de tout le monde en cours…", "systeme")

        def _cloturer_tous():
            tous_ok = True
            for nom_petit in ("Agent 1", "Agent 2", "Agent 3", "Agent 4"):
                module_petit, _, _ = PETITS[nom_petit]
                messages_petit = historique_pour_fenetre(module_petit)
                cloturer_fn = getattr(module_petit, "cloturer", None)
                if cloturer_fn:
                    try:
                        if cloturer_fn(messages_petit) is False:
                            raise RuntimeError("sa clôture a rapporté un échec")
                        file_evenements_ui.put(("journal", nom_petit, f"✔ {nom_petit} a fait sa clôture"))
                    except Exception as e:
                        file_evenements_ui.put(("journal", nom_petit, f"⚠ {nom_petit} : sa clôture a échoué — {e}"))
                        tous_ok = False
                else:
                    file_evenements_ui.put(("journal", nom_petit, f"⚠ {nom_petit} : fonction cloturer absente"))
                    tous_ok = False
            file_evenements_ui.put(("fermer", nom_actuel, tous_ok))

        threading.Thread(target=_cloturer_tous, name="cloture-fenetre", daemon=True).start()

    def envoyer():
        nonlocal generation_arret
        texte = ligne_ecriture.get("1.0", "end-1c")
        commande = texte.strip().casefold()
        if not commande:
            return

        # --- ARRÊT D'URGENCE (le mot) : il ne part jamais en conversation ---
        if commande in {"stop", "arrêt", "arrete", "arrête", "urgence", "arrêt d'urgence"}:
            ligne_ecriture.delete("1.0", tk.END)
            generation_arret += 1
            arret_urgence.poser_arret()
            _decrocher_tache()
            _inscrire_texte(
                "⏹ Arrêt d'urgence posé — l'étape en cours se termine, aucune suivante ne démarre.",
                "systeme",
            )
            return

        # --- DÉTECTION « quitter » : clôture de TOUS les petits, puis fermeture ---
        if commande in {"quitter", "sortir", "exit"}:
            if travaux_actifs:
                _inscrire_texte(
                    "Des assistants travaillent encore. Attends leur fin avant de quitter.",
                    "systeme",
                )
                return
            ligne_ecriture.delete("1.0", tk.END)
            _inscrire_texte("Clôture de tout le monde en cours…", "systeme")
            fenetre.update_idletasks()

            tous_ok = True
            for nom_petit in ("Agent 1", "Agent 2", "Agent 3", "Agent 4", "Agent 5"):
                module_petit, _, _ = PETITS[nom_petit]
                messages_petit = historique_pour_fenetre(module_petit)
                cloturer_fn = getattr(module_petit, "cloturer", None)
                if cloturer_fn:
                    try:
                        if cloturer_fn(messages_petit) is False:
                            raise RuntimeError("sa clôture a rapporté un échec")
                        _inscrire_texte(f"✔ {nom_petit} a fait sa clôture", "systeme")
                        fenetre.update_idletasks()
                    except Exception as e:
                        _inscrire_texte(f"⚠ {nom_petit} : sa clôture a échoué — {e}", "systeme")
                        fenetre.update_idletasks()
                        tous_ok = False
                else:
                    _inscrire_texte(f"⚠ {nom_petit} : fonction cloturer absente", "systeme")
                    fenetre.update_idletasks()
                    tous_ok = False

            if tous_ok:
                fenetre.destroy()
            else:
                _inscrire_texte("⚠ Au moins une clôture a échoué — la fenêtre reste ouverte.", "systeme")
            return

        # --- Levée de l'arrêt : un nouveau message = l'utilisateur reprend la main ---
        if arret_urgence.arret_actif():
            generation_arret += 1
            arret_urgence.lever_arret()
            _inscrire_texte("▶ Arrêt d'urgence levé — tu reprends la main.", "systeme")

        nom = nom_actuel
        module = petit_actuel
        pont = pont_actuel
        if nom in travaux_actifs:
            _inscrire_texte(f"{nom} travaille déjà; choisis une autre IA ou attends sa réponse.", "systeme")
            return

        messages = historique_pour_fenetre(module)
        texte_pour_petit = texte
        if re.search(r"https?://\S+", texte):
            texte_pour_petit = (
                texte
                + "\n[Note de la fenêtre : le message de l'utilisateur contient un lien. "
                "Tu peux aller le lire pour ta recherche avec "
                "{\"action\": \"lire_page\", \"url\": \"le lien de son message\"}.]")
        messages.append({"role": "user", "text": texte_pour_petit})
        # Ses mots sont écrits dans la session tout de suite
        # (réparation du 2026-11-28) : avant, ils ne vivaient
        # qu'en mémoire et à l'écran jusqu'à la réponse du
        # petit — changer de petit entre-temps les faisait
        # disparaître de l'affichage.
        try:
            with verrous_historique[nom]:
                module.sauvegarder_historique(messages)
            derniers_historiques[nom] = list(messages)
        except Exception:
            pass
        ligne_ecriture.delete("1.0", tk.END)
        travaux_actifs[nom] = {
            "texte": texte,
            "etat": f"{nom} réfléchit…",
            "sauvegarde_terminee": threading.Event(),
        }

        _inscrire_texte("Vous : " + texte, "vous")
        actualiser_etat_ia()
        thread = threading.Thread(
            target=_travail_de_conversation,
            args=(
                nom,
                module,
                pont,
                messages,
                generation_arret,
                travaux_actifs[nom]["sauvegarde_terminee"],
            ),
            name=f"conversation-{nom}",
            daemon=True,
        )
        try:
            thread.start()
        except RuntimeError as e:
            travaux_actifs.pop(nom, None)
            actualiser_etat_ia()
            _inscrire_texte(f"⚠ Impossible de démarrer le travail de {nom} : {e}", "systeme")

    # Le filtrage silencieux de l'échange vit maintenant dans
    # envoyer() (F1, audit du 2026-11-25) : il roule à la fin de
    # chaque échange, pour le petit qui vient de répondre.

    btn_envoyer.config(command=envoyer)

    def envoyer_avec_entree(_event):
        envoyer()
        return "break"

    def inserer_saut_de_ligne(_event):
        ligne_ecriture.insert(tk.INSERT, "\n")
        return "break"

    ligne_ecriture.bind("<Return>", envoyer_avec_entree)
    ligne_ecriture.bind("<Shift-Return>", inserer_saut_de_ligne)
    fenetre.after(60, _traiter_evenements_ui)

    def fermer_fenetre():
        if travaux_actifs:
            _inscrire_texte(
                "Attends la fin des étapes en cours avant de fermer la fenêtre.",
                "systeme",
            )
            return
        fenetre.destroy()

    fenetre.protocol("WM_DELETE_WINDOW", fermer_fenetre)

    # --- Un arrêt ne survit pas à un relancement : un drapeau
    # resté posé d'une session précédente est levé ici, au vu de
    # tout le monde (bug vécu au terminal le 2026-11-25). ---
    if arret_urgence.arret_actif():
        moment = arret_urgence.moment_arret()
        arret_urgence.lever_arret()
        zone_conv.configure(state="normal")
        zone_conv.insert(tk.END, "⏹ Un arrêt d'urgence était resté posé" + (f" (le {moment})" if moment else "") + " — il est levé pour cette nouvelle session.\n\n", "systeme")
        zone_conv.see(tk.END)
        zone_conv.configure(state="disabled")

    # Chargement initial
    afficher_historique_complet()
    afficher_salon()
    afficher_ecole()

    # --- Rafraîchissement auto onglet Carnets (carnet 'discussion' = session.json) ---
    def _auto_refresh_carnets():
        # Rafraîchit seulement si : onglet Carnets actif (index 1) ET carnet "discussion" sélectionné
        if notebook.index(notebook.select()) == 1 and var_carnet.get() == "discussion":
            charger_carnet()
        _rafraichir_badges_repos()
        fenetre.after(3000, _auto_refresh_carnets)

    fenetre.after(3000, _auto_refresh_carnets)

    # --- Changement d'onglet (Conversation ↔ Carnets) : rafraîchit l'onglet actif ---
    def _sur_changement_onglet(event):
        # Tkinter : l'événement tire avant que la sélection ne change
        # On diffère pour lire l'index APRÈS le changement effectif
        fenetre.after_idle(_rafraichir_apres_changement_onglet)

    def _rafraichir_apres_changement_onglet():
        rafraichir_onglet_actif()

    # ===== ONGLET 5 : ORDINATEUR (l'écran de Agent 1) =====
    # Pièce 3 de son ordinateur (2026-11-30) : un onglet À ELLE —
    # règle de l'utilisateur (2026-11-30) : seule Agent 1 a l'onglet PC ;
    # il apparaît quand on la choisit, il disparaît quand on
    # change de petit (voir _maj_onglet_ordinateur, plus bas).
    # Extension (2026-12-01, au mot de l'utilisateur) : Agent 2 a AUSSI
    # l'onglet — le sien montre SON écran (ecran_agent2.json, la
    # page de son terrain qu'il lit, tranche par tranche).
    # l'écran ne bouge pas, il montre en temps réel ce que
    # Agent 1 lit sur internet (ecran_agent1.json, tenu par son
    # lecteur web à chaque lecture). Forme choisie par Agent 1 :
    # le texte vivant — le titre, l'adresse, le contenu.
    onglet_ordinateur = tk.Frame(notebook, bg=COULEUR_FOND)
    notebook.add(onglet_ordinateur, text="💻 Ordinateur")

    def _maj_onglet_ordinateur():
        """L'onglet PC suit son propriétaire : visible quand le
        petit choisi a un ordinateur — Agent 1 (le sien, règle de
        l'utilisateur du 2026-11-30) et Agent 2 (son écran de lecture,
        ajouté le 2026-12-01 au mot de l'utilisateur). Chacun le sien."""
        present = str(onglet_ordinateur) in notebook.tabs()
        if nom_actuel in ("Agent 1", "Agent 2", "Agent 3", "Agent 6", "Agent 4", "Agent 5"):
            if not present:
                notebook.add(onglet_ordinateur, text="💻 Ordinateur")
        elif present:
            notebook.forget(onglet_ordinateur)

    crochet_onglet_ordinateur["fn"] = _maj_onglet_ordinateur
    _maj_onglet_ordinateur()

    toolbar_ordinateur = tk.Frame(onglet_ordinateur, bg=COULEUR_PANNEAU, height=40)
    toolbar_ordinateur.pack(fill="x", padx=5, pady=5)
    toolbar_ordinateur.pack_propagate(False)

    lbl_titre_ordinateur = tk.Label(toolbar_ordinateur, text="L'ordinateur de Agent 1", bg=COULEUR_PANNEAU, fg=COULEUR_TEXTE,
             font=("Segoe UI", 11, "bold"))
    lbl_titre_ordinateur.pack(side="left", padx=10, pady=5)
    lbl_etat_ordinateur = tk.Label(toolbar_ordinateur, text="elle cherche et lit ses pages elle-même — aucun navigateur",
                                   bg=COULEUR_PANNEAU, fg="#9AA0A6", font=("Segoe UI", 9, "italic"))
    lbl_etat_ordinateur.pack(side="left", padx=5)

    frame_ordinateur = tk.Frame(onglet_ordinateur, bg=COULEUR_FOND)
    frame_ordinateur.pack(fill="both", expand=True, padx=5, pady=(0, 5))

    scrollbar_ordinateur = tk.Scrollbar(frame_ordinateur)
    scrollbar_ordinateur.pack(side="right", fill="y")

    zone_ordinateur = tk.Text(
        frame_ordinateur, bg=COULEUR_FOND, fg=COULEUR_TEXTE,
        font=("Segoe UI", 11), relief="flat", padx=15, pady=15,
        wrap="word", yscrollcommand=scrollbar_ordinateur.set,
    )
    zone_ordinateur.pack(fill="both", expand=True)
    scrollbar_ordinateur.config(command=zone_ordinateur.yview)

    zone_ordinateur.tag_configure("ordi_titre", foreground=COULEUR_TEXTE, font=("Segoe UI", 13, "bold"))
    zone_ordinateur.tag_configure("ordi_url", foreground="#5DADE2", font=("Segoe UI", 10))
    zone_ordinateur.tag_configure("ordi_systeme", foreground="#9AA0A6", font=("Segoe UI", 10, "italic"))
    zone_ordinateur.configure(state="disabled")

    _ecran_vu = {"signature": None}

    def afficher_ordinateur():
        """L'écran de Agent 1, relu depuis ecran_agent1.json. Ne
        réécrit que si l'écran a changé depuis le dernier
        affichage, et la lecture garde sa position — elle ne
        pousse jamais vers le bas toute seule (même soin que
        le Salon)."""
        ecrans = {
            "Agent 1": {
                "fichier": "ecran_agent1.json",
                "titre": "L'ordinateur de Agent 1",
                "etat": "elle cherche et lit ses pages elle-même — aucun navigateur",
                "vide": ("Agent 1 n'a pas encore lu de page web.\n\n"
                         "Quand elle se promènera sur internet avec son lecteur, "
                         "la page qu'elle lit s'affichera ici, en direct."),
                "ferme": "🌙 Son écran est fermé — sa dernière recherche est terminée.\n",
            },
            "Agent 2": {
                "fichier": "ecran_agent2.json",
                "titre": "L'ordinateur d'Agent 2",
                "etat": "il lit ses archives et ses livres, par tranches — profond, pas large",
                "vide": ("Agent 2 n'a pas encore lu de page de son terrain.\n\n"
                         "Quand il lira un livre ou un papier avec son lecteur profond, "
                         "la page qu'il lit s'affichera ici, en direct."),
                "ferme": "🌙 Son écran est fermé — sa dernière lecture est terminée.\n",
            },
            "Agent 3": {
                "fichier": "ecran_aria.json",
                "titre": "L'ordinateur d'Agent 3",
                "etat": "elle tisse entre les pages de son terrain — références et archives littéraires",
                "vide": ("Agent 3 n'a pas encore tissé de page de son terrain.\n\n"
                         "Quand elle lira une page avec son tisserand, "
                         "la page qu'elle lit s'affichera ici, en direct."),
                "ferme": "🌙 Son écran est fermé — sa dernière lecture est terminée.\n",
            },
            "Agent 6": {
                "fichier": "ecran_nova.json",
                "titre": "L'ordinateur de Agent 6",
                "etat": "elle lit avec son propre Chrome — de base, comme elle l'a voulu",
                "vide": ("Agent 6 n'a pas encore lu de page web.\n\n"
                         "Quand elle lira une page avec son Chrome, "
                         "la page qu'elle lit s'affichera ici, en direct."),
                "ferme": "🌙 Son écran est fermé — sa dernière lecture est terminée.\n",
            },
            "Agent 4": {
                "fichier": "ecran_ode.json",
                "titre": "L'ordinateur d'Agent 4",
                "etat": "elle transforme ce qu'elle relit — Métamorphose, son lecteur de devenir",
                "vide": ("Agent 4 n'a pas encore relu de source avec sa Métamorphose.\n\n"
                         "Quand elle relira un carnet, une œuvre ou une page désignée, "
                         "la source qu'elle transforme s'affichera ici, en direct."),
                "ferme": "🌙 Son écran est fermé — sa dernière transformation est terminée.\n",
            },
            "Agent 5": {
                "fichier": "ecran_eclat.json",
                "titre": "L'ordinateur d'Agent 5",
                "etat": "il expérimente dans son atelier isolé — son journal d'essais, en temps réel",
                "vide": ("Agent 5 n'a pas encore mené d'essai ni lu de documentation.\n\n"
                         "Quand il lira une page de documentation technique ou mènera "
                         "un essai dans son atelier, ses étapes s'afficheront ici, en direct."),
                "ferme": "🌙 Son écran est fermé — son dernier essai est terminé.\n",
            },
        }
        cfg_ecran = ecrans.get(nom_actuel, ecrans["Agent 1"])
        chemin_ecran = (Path(pont_depot.__file__).resolve().parent
                        / cfg_ecran["fichier"])
        lbl_titre_ordinateur.config(text=cfg_ecran["titre"])
        lbl_etat_ordinateur.config(text=cfg_ecran["etat"])
        try:
            signature = (nom_actuel, chemin_ecran.stat().st_mtime_ns, chemin_ecran.stat().st_size)
        except OSError:
            signature = (nom_actuel, None, None)
        if signature == _ecran_vu["signature"]:
            return
        _ecran_vu["signature"] = signature

        donnees = None
        if signature[1] is not None:
            try:
                donnees = json.loads(chemin_ecran.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                donnees = None

        position = zone_ordinateur.yview()
        zone_ordinateur.configure(state="normal")
        zone_ordinateur.delete("1.0", tk.END)
        actuelle = donnees.get("actuelle") if isinstance(donnees, dict) else None
        visites = []
        if isinstance(donnees, dict) and isinstance(donnees.get("visites"), list):
            visites = [v for v in donnees["visites"] if isinstance(v, dict)]
        if not isinstance(actuelle, dict) and not visites:
            zone_ordinateur.insert(tk.END, cfg_ecran["vide"], "ordi_systeme")
        else:
            if isinstance(actuelle, dict):
                zone_ordinateur.insert(tk.END, "📄 La page qu'il lit en ce moment\n\n" if nom_actuel == "Agent 2" else "📄 La page qu'elle lit en ce moment\n\n", "ordi_systeme")
                zone_ordinateur.insert(tk.END, str(actuelle.get("titre", "(sans titre)")) + "\n", "ordi_titre")
                zone_ordinateur.insert(tk.END, str(actuelle.get("url", "")) + "\n", "ordi_url")
                zone_ordinateur.insert(tk.END, str(actuelle.get("date", "")) + "\n\n", "ordi_systeme")
                # La page EN ENTIER, pas qu'un aperçu : c'est
                # l'écran de Agent 1, l'utilisateur lit ce qu'elle lit.
                zone_ordinateur.insert(tk.END, str(actuelle.get("texte") or actuelle.get("apercu", "")) + "\n")
                visites_affichees = visites[:-1]
            else:
                zone_ordinateur.insert(tk.END, cfg_ecran["ferme"], "ordi_systeme")
                visites_affichees = visites
            if visites_affichees:
                zone_ordinateur.insert(tk.END, "\n— Ses dernières visites —\n\n", "ordi_systeme")
                for visite in reversed(visites_affichees):
                    zone_ordinateur.insert(
                        tk.END,
                        f"{visite.get('date', '')} · {visite.get('titre', '(sans titre)')}\n",
                        "ordi_titre")
                    if visite.get("url"):
                        zone_ordinateur.insert(tk.END, str(visite.get("url", "")) + "\n", "ordi_url")
                    if visite.get("apercu"):
                        zone_ordinateur.insert(tk.END, str(visite.get("apercu", "")) + "\n", "ordi_systeme")
                    zone_ordinateur.insert(tk.END, "\n")
        zone_ordinateur.configure(state="disabled")
        if position[1] >= 0.999:
            zone_ordinateur.see(tk.END)
        else:
            zone_ordinateur.yview_moveto(position[0])

    def _rafraichir_ordinateur():
        try:
            afficher_ordinateur()
        except Exception:
            pass
        fenetre.after(3000, _rafraichir_ordinateur)

    fenetre.after(1500, _rafraichir_ordinateur)

    notebook.bind("<<NotebookTabChanged>>", _sur_changement_onglet)

    fenetre.mainloop()


if __name__ == "__main__":
    lancer_fenetre()
