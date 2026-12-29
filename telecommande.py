"""Télécommande de VideoPsalm : lit l'agenda, les diapositives et les boutons, et les actionne.

Tout passe par l'accessibilité de Windows (UI Automation) : VideoPsalm n'a pas besoin d'être au
premier plan et aucune touche du clavier n'est envoyée.
Limite : VideoPsalm ne donne que les diapositives visibles dans sa liste (environ 6 autour de la
diapositive en cours) ; il fait défiler cette liste tout seul quand on avance.
"""
from __future__ import annotations

import queue
import threading
import time

import uiautomation as auto

# boutons de la barre de vidéoprojection : nom dans VideoPsalm -> nom court
BOUTONS = {"Suivant": "suivant", "Éteindre l'écran": "noir", "Afficher le texte": "texte",
           "Bouclier": "bouclier", "Figer": "figer", "Projeter": "projeter"}
ENFONCE = 0x8        # STATE_SYSTEM_PRESSED
EN_COURS = 0x4       # STATE_SYSTEM_FOCUSED : la ligne en cours dans une liste


class Pilote:
    """À utiliser depuis un seul fil d'exécution (celui de boucle())."""

    def __init__(self):
        self.fenetre = None
        self.grilles: dict[str, auto.Control] = {}
        self.boutons: dict[str, auto.Control] = {}

    def trouver(self) -> bool:
        auto.SetGlobalSearchTimeout(1)
        win = auto.WindowControl(searchDepth=1, RegexName=r".* - VideoPsalm \d")
        if not win.Exists(0):
            self.fenetre = None
            return False
        self.fenetre = win
        self.grilles = {}
        for nom, aid in (("agenda", "gridControlAgenda"), ("diapos", "gridControlSequence")):
            g = win.Control(AutomationId=aid, searchDepth=6)
            self.grilles[nom] = g.CustomControl(Name="Data Panel", searchDepth=1)
        barre = win.ToolBarControl(Name="Diapositives", searchDepth=6)
        self.boutons = {BOUTONS[b.Name]: b for b in barre.GetChildren() if b.Name in BOUTONS}
        return True

    # ---------- lecture ----------
    @staticmethod
    def _valeur(c) -> str:
        try:
            return c.GetValuePattern().Value or ""
        except Exception:
            return ""

    def _lignes(self, nom: str):
        return self.grilles[nom].GetChildren()

    def lire(self) -> dict:
        agenda = []
        for i, r in enumerate(self._lignes("agenda")):
            cellules = r.GetChildren()
            texte = self._valeur(cellules[1]) if len(cellules) > 1 else ""
            agenda.append({"i": i, "texte": texte,
                           "actif": bool(r.GetLegacyIAccessiblePattern().State & EN_COURS)})
        diapos = []
        for i, r in enumerate(self._lignes("diapos")):
            cellules = r.GetChildren()
            if len(cellules) < 3:
                continue
            diapos.append({"i": i, "num": self._valeur(cellules[1]), "texte": self._valeur(cellules[2]),
                           "cachee": self._valeur(cellules[0]) == "Unchecked",
                           "actif": bool(r.GetLegacyIAccessiblePattern().State & EN_COURS)})
        etat = {nom: bool(b.GetLegacyIAccessiblePattern().State & ENFONCE) for nom, b in self.boutons.items()}
        return {"vp": True, "titre": self.fenetre.Name.rsplit(" - VideoPsalm", 1)[0],
                "agenda": agenda, "diapos": diapos,
                "noir": etat.get("noir", False), "bouclier": etat.get("bouclier", False),
                "texte_masque": not etat.get("texte", True), "fige": etat.get("figer", False),
                "projection": etat.get("projeter", False)}

    # ---------- actions ----------
    def _choisir(self, nom: str, i: int, texte: str) -> bool:
        """Active la ligne i de la liste, après avoir vérifié qu'elle n'a pas bougé entre-temps."""
        lignes = self._lignes(nom)
        col = 1 if nom == "agenda" else 2

        def texte_de(r):
            c = r.GetChildren()
            return self._valeur(c[col]) if len(c) > col else None

        cible = None
        if 0 <= i < len(lignes) and (not texte or texte_de(lignes[i]) == texte):
            cible = lignes[i]
        elif texte:  # la liste a défilé : on cherche la ligne la plus proche qui a ce texte
            proches = sorted(range(len(lignes)), key=lambda k: abs(k - i))
            cible = next((lignes[k] for k in proches if texte_de(lignes[k]) == texte), None)
        if cible is None:
            return False
        cible.GetLegacyIAccessiblePattern().DoDefaultAction()
        return True

    def _precedent(self) -> bool:
        lignes = self._lignes("diapos")
        k = next((k for k, r in enumerate(lignes) if r.GetLegacyIAccessiblePattern().State & EN_COURS), None)
        if k is None:
            return False
        if k == 0:  # la diapositive d'avant est cachée en haut de la liste : on remonte d'une ligne
            barre = self.grilles["diapos"].GetParentControl().ScrollBarControl(searchDepth=1)
            if not barre.Exists(0):
                return False
            barre.ButtonControl(Name="Line Up", searchDepth=1).GetInvokePattern().Invoke()
            time.sleep(0.15)
            lignes = self._lignes("diapos")
            k = next((k for k, r in enumerate(lignes) if r.GetLegacyIAccessiblePattern().State & EN_COURS), 0)
            if k == 0:
                return False  # déjà la première diapositive
        lignes[k - 1].GetLegacyIAccessiblePattern().DoDefaultAction()
        return True

    def agir(self, ordre: dict) -> bool:
        action = ordre.get("action")
        if action in ("suivant", "noir", "texte", "bouclier"):
            self.boutons[action].GetInvokePattern().Invoke()
            return True
        if action == "precedent":
            return self._precedent()
        if action in ("diapo", "agenda"):
            return self._choisir("diapos" if action == "diapo" else "agenda",
                                 int(ordre.get("i", -1)), str(ordre.get("texte", "")))
        return False


class Telecommande:
    """Fil d'exécution qui garde l'état de VideoPsalm à jour et exécute les ordres reçus."""

    def __init__(self, intervalle: float = 0.4):
        self.intervalle = intervalle
        self.ordres: queue.Queue = queue.Queue()
        self.cond = threading.Condition()
        self.etat: dict = {"vp": False}
        self.version = 0

    def _publier(self, e: dict):
        with self.cond:
            if e != self.etat:
                self.etat, self.version = e, self.version + 1
                self.cond.notify_all()

    def ordonner(self, ordre: dict):
        self.ordres.put(ordre)

    def demarrer(self):
        threading.Thread(target=self._boucle, daemon=True).start()

    def _boucle(self):
        with auto.UIAutomationInitializerInThread():
            p = Pilote()
            while True:
                try:
                    if p.fenetre is None or not p.fenetre.Exists(0):
                        if not p.trouver():
                            self._publier({"vp": False})
                            self._vider_ordres()
                            time.sleep(2)
                            continue
                    try:
                        ordre = self.ordres.get(timeout=self.intervalle)
                    except queue.Empty:
                        ordre = None
                    if ordre:
                        ok = p.agir(ordre)
                        print(time.strftime("%H:%M:%S"), "télécommande :", ordre.get("action"),
                              "" if ok else "(sans effet)", flush=True)
                        time.sleep(0.15)  # le temps que VideoPsalm se mette à jour
                    self._publier(p.lire())
                except Exception as e:  # VideoPsalm fermé ou en train de changer d'agenda
                    print("Télécommande, erreur :", e, flush=True)
                    p.fenetre = None
                    time.sleep(1)

    def _vider_ordres(self):
        while not self.ordres.empty():
            self.ordres.get_nowait()
