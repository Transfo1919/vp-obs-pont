"""Pont VideoPsalm -> OBS : envoie le verset projeté à une page web affichée dans OBS.

Lancer sur le PC de projection :  python pont.py   (port 8765 par défaut)
Dans OBS (PC live) : source Navigateur sur http://<adresse du PC de projection>:8765/
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from bible import Bible
from lecture import VideoPsalm

DOSSIER = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
REF_LUE = re.compile(r"((?:[1-3]\s?)?[A-ZÉ][\wéèêëîïôûüç]+)\s+(\d+)\s*[:.]\s*(\d+(?:\s*-\s*\d+)?)")


class Etat:
    def __init__(self):
        self.message: dict = {}
        self.version = 0
        self.cond = threading.Condition()
        self.vp_ouvert = False   # VideoPsalm trouvé
        self.clients = 0         # pages du bandeau connectées (OBS, navigateur)

    def publier(self, m: dict):
        with self.cond:
            if m == self.message:
                return
            self.message, self.version = m, self.version + 1
            self.cond.notify_all()
        print(time.strftime("%H:%M:%S"), m.get("reference") or "(rien)", "|", (m.get("texte") or "")[:70], flush=True)


def interpreter(lecture, bible: Bible) -> dict:
    """Message pour le bandeau ; {} si ce n'est pas un verset (chant, écran noir, image)."""
    if not lecture.texte:
        return {}
    trouve = bible.chercher(lecture.texte)
    if trouve and trouve.score >= 0.9:
        return {"reference": trouve.reference, "version": "LSG", "texte": trouve.texte}
    ref = REF_LUE.search(lecture.entete)
    if ref or trouve:
        # autre Bible que la Segond 1910 (fichiers chiffrés) : on garde le texte lu à l'écran
        reference = f"{ref.group(1)} {ref.group(2)}:{ref.group(3).replace(' ', '')}" if ref else trouve.reference
        texte = re.sub(r"\s*\n\s*", " ", lecture.texte)
        return {"reference": reference, "version": "", "texte": texte}
    return {}


def boucle(etat: Etat, intervalle: float):
    bible = Bible()
    vp = VideoPsalm()
    attente_vp = False
    while True:
        try:
            lecture = vp.lire()
            if vp.hwnd == 0:
                if not attente_vp:
                    print("En attente de VideoPsalm...", flush=True)
                    attente_vp = True
                etat.vp_ouvert = False
                etat.publier({})
                time.sleep(2)
                continue
            attente_vp = False
            etat.vp_ouvert = True
            if lecture is not None:
                etat.publier(interpreter(lecture, bible))
        except Exception as e:  # le pont ne doit jamais s'arrêter pendant le culte
            print("Erreur :", e, flush=True)
            vp.hwnd = 0
            etat.vp_ouvert = False
            time.sleep(1)
        time.sleep(intervalle)


def creer_serveur(etat: Etat, port: int) -> ThreadingHTTPServer:
    """Serveur prêt à lancer avec serve_forever() ; OSError si le port est déjà pris."""
    page = (DOSSIER / "bandeau.html").read_bytes()

    class Gestion(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            if self.path.split("?")[0] in ("/", "/bandeau.html"):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(page)
            elif self.path == "/flux":
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                vu = -1
                with etat.cond:
                    etat.clients += 1
                try:
                    while True:
                        with etat.cond:
                            if etat.version == vu:
                                etat.cond.wait(15)
                            m, v = etat.message, etat.version
                        if v != vu:
                            self.wfile.write(f"data: {json.dumps(m, ensure_ascii=False)}\n\n".encode())
                            vu = v
                        else:
                            self.wfile.write(b": ok\n\n")  # garde la connexion ouverte
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
                finally:
                    with etat.cond:
                        etat.clients -= 1
            elif self.path == "/etat":
                corps = json.dumps(etat.message, ensure_ascii=False).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.end_headers()
                self.wfile.write(corps)
            else:
                self.send_error(404)

    ThreadingHTTPServer.daemon_threads = True
    ThreadingHTTPServer.allow_reuse_address = False  # deux ponts ouverts : le second doit échouer
    return ThreadingHTTPServer(("0.0.0.0", port), Gestion)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--intervalle", type=float, default=0.3, help="secondes entre deux lectures")
    a = p.parse_args()
    etat = Etat()
    threading.Thread(target=boucle, args=(etat, a.intervalle), daemon=True).start()
    print(f"Pont VideoPsalm -> OBS : http://localhost:{a.port}/  (Ctrl+C pour arrêter)", flush=True)
    creer_serveur(etat, a.port).serve_forever()


if __name__ == "__main__":
    main()
