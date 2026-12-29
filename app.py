"""Fenêtre du pont VideoPsalm -> OBS (version installée, sans console).

Lance le serveur et la lecture de VideoPsalm, et montre leur état.
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

import customtkinter as ctk

import pont

VERSION = "1.1"
PORT = 8765

DOSSIER_JOURNAL = Path(os.environ.get("APPDATA", Path.home())) / "Pont VideoPsalm OBS"
RESSOURCES = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))

FOND_APP = "#F2F2F7"
CARTE = "#FFFFFF"
BLEU = "#007AFF"
VERT = "#34C759"
ORANGE = "#FF9500"
ROUGE = "#FF3B30"
TEXTE = "#1C1C1E"
GRIS = "#8E8E93"
SEPARATEUR = "#E5E5EA"
BOUTON = "#E3E3E8"
OR = "#B9853C"
POLICE = "Segoe UI"


def ouvrir_journal():
    """Sans console, print() n'a nulle part où écrire : on l'envoie dans un fichier."""
    DOSSIER_JOURNAL.mkdir(parents=True, exist_ok=True)
    f = open(DOSSIER_JOURNAL / "journal.txt", "a", encoding="utf-8", buffering=1)
    f.write(f"\n--- {time.strftime('%Y-%m-%d %H:%M:%S')} démarrage v{VERSION}\n")
    sys.stdout = sys.stderr = f


def adresse_locale() -> str | None:
    """Adresse IPv4 du PC sur le réseau (rien n'est envoyé : connect() en UDP choisit juste la carte)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.168.1.1", 9))
            ip = s.getsockname()[0]
        return None if ip.startswith("127.") else ip
    except OSError:
        return None


class Fenetre:
    def __init__(self, etat: pont.Etat, erreur: str | None):
        self.etat = etat
        ctk.set_appearance_mode("light")
        R = self.racine = ctk.CTk(fg_color=FOND_APP)
        R.title("Pont VideoPsalm vers OBS")
        R.geometry("520x820")
        R.minsize(460, 560)
        ico = next((f for f in (RESSOURCES / "icone.ico", RESSOURCES / "ressources" / "icone.ico") if f.exists()),
                   RESSOURCES / "icone.ico")
        if ico.exists():
            R.after(250, lambda: R.iconbitmap(str(ico)))

        haut = ctk.CTkFrame(R, fg_color=FOND_APP)
        haut.pack(fill="x", padx=22, pady=(20, 6))
        ctk.CTkLabel(haut, text="Pont VideoPsalm → OBS", font=self._f(26, True), text_color=TEXTE).pack(anchor="w")
        ctk.CTkLabel(haut, text="Le verset projeté s'affiche en bandeau dans le direct.",
                     font=self._f(14), text_color=GRIS).pack(anchor="w")

        if erreur:
            c = self._carte(R, "Problème")
            ctk.CTkLabel(c, text=erreur, font=self._f(15), text_color=ROUGE, wraplength=440,
                         justify="left").pack(anchor="w", padx=16, pady=14)
            return

        # État
        c = self._carte(R, "État")
        self.pastille_vp, self.texte_vp = self._ligne(c, "VideoPsalm")
        ctk.CTkFrame(c, fg_color=SEPARATEUR, height=1).pack(fill="x", padx=(16, 0))
        self.pastille_obs, self.texte_obs = self._ligne(c, "OBS")

        # Verset en cours
        c = self._carte(R, "En ce moment")
        self.ref = ctk.CTkLabel(c, text="", font=self._f(15, True), text_color=OR, anchor="w")
        self.ref.pack(fill="x", padx=16, pady=(12, 0))
        self.verset = ctk.CTkLabel(c, text="", font=self._f(15), text_color=TEXTE, anchor="w",
                                   justify="left", wraplength=440, height=70)
        self.verset.pack(fill="x", padx=16, pady=(2, 12))

        # Adresse pour OBS
        c = self._carte(R, "Adresse à mettre dans OBS")
        ligne = ctk.CTkFrame(c, fg_color="transparent")
        ligne.pack(fill="x", padx=16, pady=(12, 4))
        self.adresse = ctk.CTkLabel(ligne, text="", font=self._f(19, True), text_color=TEXTE, anchor="w")
        self.adresse.pack(side="left", fill="x", expand=True)
        self.btn_copier = ctk.CTkButton(ligne, text="Copier", font=self._f(14), width=86, height=32,
                                        corner_radius=16, fg_color=BOUTON, hover_color="#D6D6DC",
                                        text_color=BLEU, command=self._copier)
        self.btn_copier.pack(side="right")
        ctk.CTkLabel(c, text="Sur le Mac, dans OBS : source Navigateur, largeur 1920, hauteur 1080.",
                     font=self._f(13), text_color=GRIS, anchor="w", wraplength=440,
                     justify="left").pack(fill="x", padx=16, pady=(0, 12))

        # Télécommande sur téléphone
        c = self._carte(R, "Télécommande sur téléphone")
        ligne = ctk.CTkFrame(c, fg_color="transparent")
        ligne.pack(fill="x", padx=16, pady=(12, 2))
        self.adresse_telec = ctk.CTkLabel(ligne, text="", font=self._f(15, True), text_color=TEXTE, anchor="w")
        self.adresse_telec.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(ligne, text=f"Code  {self.etat.code}", font=self._f(17, True),
                     text_color=OR).pack(side="right")
        self.texte_telec = ctk.CTkLabel(c, text="", font=self._f(13), text_color=GRIS, anchor="w",
                                        wraplength=440, justify="left")
        self.texte_telec.pack(fill="x", padx=16, pady=(0, 12))

        bas = ctk.CTkFrame(R, fg_color=FOND_APP)
        bas.pack(fill="x", side="bottom", padx=22, pady=(4, 18))
        ctk.CTkButton(bas, text="Voir le bandeau", font=self._f(17, True), height=48, corner_radius=14,
                      fg_color=BLEU, hover_color="#0066DD",
                      command=lambda: webbrowser.open(f"http://localhost:{PORT}/")).pack(fill="x")
        ctk.CTkLabel(bas, text=f"Laisser cette fenêtre ouverte pendant le culte · version {VERSION}",
                     font=self._f(12), text_color=GRIS).pack(pady=(8, 0))

        self._rafraichir()

    def _f(self, taille, gras=False):
        return ctk.CTkFont(family=POLICE, size=taille, weight="bold" if gras else "normal")

    def _carte(self, parent, titre):
        ctk.CTkLabel(parent, text=titre.upper(), font=self._f(12), text_color=GRIS).pack(
            anchor="w", padx=38, pady=(12, 4))
        c = ctk.CTkFrame(parent, fg_color=CARTE, corner_radius=14)
        c.pack(fill="x", padx=22)
        return c

    def _ligne(self, carte, libelle):
        l = ctk.CTkFrame(carte, fg_color="transparent")
        l.pack(fill="x", padx=16, pady=11)
        ctk.CTkLabel(l, text=libelle, font=self._f(15), text_color=TEXTE).pack(side="left")
        texte = ctk.CTkLabel(l, text="", font=self._f(15), text_color=GRIS)
        texte.pack(side="right")
        pastille = ctk.CTkLabel(l, text="●", font=self._f(16), text_color=GRIS)
        pastille.pack(side="right", padx=(0, 8))
        return pastille, texte

    def _copier(self):
        self.racine.clipboard_clear()
        self.racine.clipboard_append(self.adresse.cget("text"))
        self.btn_copier.configure(text="Copié ✓")
        self.racine.after(1500, lambda: self.btn_copier.configure(text="Copier"))

    def _rafraichir(self):
        e = self.etat
        if e.vp_ouvert:
            self.pastille_vp.configure(text_color=VERT)
            self.texte_vp.configure(text="lu en direct")
        else:
            self.pastille_vp.configure(text_color=ORANGE)
            self.texte_vp.configure(text="pas ouvert (ou réduit)")

        n = e.clients
        self.pastille_obs.configure(text_color=VERT if n else ORANGE)
        self.texte_obs.configure(text=f"{n} bandeau{'x' if n > 1 else ''} relié{'s' if n > 1 else ''}"
                                 if n else "aucun bandeau relié")

        m = e.message
        if m.get("texte"):
            ref = m.get("reference", "")
            self.ref.configure(text=ref + (f"  ·  {m['version']}" if m.get("version") else ""))
            t = m["texte"]
            self.verset.configure(text=t if len(t) <= 220 else t[:217] + "…", text_color=TEXTE)
        else:
            self.ref.configure(text="Bandeau caché")
            self.verset.configure(text="Pas de verset à l'écran (chant, image ou écran vide).", text_color=GRIS)

        ip = adresse_locale()
        self.adresse.configure(text=f"http://{ip}:{PORT}/" if ip else "Pas de réseau",
                               text_color=TEXTE if ip else ROUGE)
        self.adresse_telec.configure(text=f"http://{ip}:{PORT}/telecommande" if ip else "Pas de réseau",
                                     text_color=TEXTE if ip else ROUGE)
        t = e.telephones
        self.texte_telec.configure(
            text=(f"{t} téléphone{'s' if t > 1 else ''} relié{'s' if t > 1 else ''}. " if t else
                  "Ouvrir cette adresse sur un téléphone branché sur le même Wi-Fi. ")
            + "Il pilote VideoPsalm : Suivant, Précédent, écran noir, bouclier, chants de l'agenda.")
        self.racine.after(500, self._rafraichir)


def main():
    if sys.stdout is None or getattr(sys, "frozen", False):
        ouvrir_journal()
    etat = pont.Etat()
    erreur = None
    try:
        serveur = pont.creer_serveur(etat, PORT)
    except OSError:
        erreur = ("Le pont est déjà ouvert sur ce PC (regarder dans la barre des tâches), "
                  f"ou un autre logiciel utilise le port {PORT}.")
    if not erreur:
        threading.Thread(target=serveur.serve_forever, daemon=True).start()
        threading.Thread(target=pont.boucle, args=(etat, 0.3), daemon=True).start()
        etat.telec.demarrer()
        pont.demarrer_decouverte(PORT)
    Fenetre(etat, erreur).racine.mainloop()


if __name__ == "__main__":
    main()
