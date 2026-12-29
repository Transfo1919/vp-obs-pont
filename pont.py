"""Pont VideoPsalm -> OBS : envoie le verset projeté à une page web affichée dans OBS.

Lancer sur le PC de projection :  python pont.py   (port 8765 par défaut)
Dans OBS (PC live) : source Navigateur sur http://<adresse du PC de projection>:8765/
Télécommande (téléphone sur le même Wi-Fi) : http://<adresse du PC de projection>:8765/telecommande
"""
from __future__ import annotations

import argparse
import io
import json
import os
import secrets
import socket
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse
from pathlib import Path

from bible import Bible
from lecture import VideoPsalm
from telecommande import Telecommande

DOSSIER = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
DOSSIER_DONNEES = Path(os.environ.get("APPDATA", Path.home())) / "Pont VideoPsalm OBS"
PORT_DECOUVERTE = 8766          # UDP : l'appli téléphone demande « où est le pont ? »
QUESTION_DECOUVERTE = b"BETHESDA-PONT?"
REF_LUE = re.compile(r"((?:[1-3]\s?)?[A-ZÉ][\wéèêëîïôûüç]+)\s+(\d+)\s*[:.]\s*(\d+(?:\s*-\s*\d+)?)")


class Etat:
    def __init__(self):
        self.message: dict = {}
        self.version = 0
        self.cond = threading.Condition()
        self.vp_ouvert = False   # VideoPsalm trouvé
        self.clients = 0         # pages du bandeau connectées (OBS, navigateur)
        self.apercu = b""        # image JPEG de ce que VideoPsalm projette
        self.telec = Telecommande()
        self.code = code_acces()
        self.telephones = 0      # télécommandes ouvertes

    def publier(self, m: dict):
        with self.cond:
            if m == self.message:
                return
            self.message, self.version = m, self.version + 1
            self.cond.notify_all()
        print(time.strftime("%H:%M:%S"), m.get("reference") or "(rien)", "|", (m.get("texte") or "")[:70], flush=True)


def code_acces() -> str:
    """Code à 4 chiffres demandé par la télécommande ; gardé d'un lancement à l'autre."""
    f = DOSSIER_DONNEES / "code-telecommande.txt"
    try:
        code = f.read_text(encoding="utf-8").strip()
        if len(code) == 4 and code.isdigit():
            return code
    except OSError:
        pass
    code = f"{secrets.randbelow(10000):04d}"
    try:
        DOSSIER_DONNEES.mkdir(parents=True, exist_ok=True)
        f.write_text(code, encoding="utf-8")
    except OSError:
        pass
    return code


def jpeg(img) -> bytes:
    img = img.copy()
    img.thumbnail((640, 360))
    b = io.BytesIO()
    img.save(b, "JPEG", quality=70)
    return b.getvalue()


def demarrer_decouverte(port_http: int, hote: str = "0.0.0.0"):
    """Répond à l'appli téléphone qui cherche le pont sur le Wi-Fi (message envoyé à tout le réseau)."""
    def boucle_decouverte():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.bind((hote, PORT_DECOUVERTE))
        except OSError as e:
            print("Recherche par l'appli indisponible :", e, flush=True)
            return
        reponse = json.dumps({"pont": 1, "nom": socket.gethostname(), "port": port_http}).encode()
        while True:
            try:
                donnees, adresse = s.recvfrom(256)
                if donnees.strip() == QUESTION_DECOUVERTE:
                    s.sendto(reponse, adresse)
            except OSError:
                time.sleep(0.5)
    threading.Thread(target=boucle_decouverte, daemon=True).start()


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
                if vp.image is not None:
                    etat.apercu = jpeg(vp.image)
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
    page_telec = (DOSSIER / "telecommande.html").read_bytes()
    telec = etat.telec

    class Gestion(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _envoyer(self, code: int, type_: str, corps: bytes):
            self.send_response(code)
            self.send_header("Content-Type", type_)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(corps)

        def _code_bon(self) -> bool:
            q = parse_qs(urlparse(self.path).query)
            return secrets.compare_digest(q.get("code", [""])[0], etat.code)

        def _flux_telecommande(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            vu, image_vue = -1, None
            with telec.cond:
                etat.telephones += 1
            try:
                while True:
                    with telec.cond:
                        if telec.version == vu:
                            telec.cond.wait(1)
                        m, v = telec.etat, telec.version
                    image = hash(etat.apercu)
                    if v != vu or image != image_vue:
                        m = dict(m, image=image if etat.apercu else None)
                        self.wfile.write(f"data: {json.dumps(m, ensure_ascii=False)}\n\n".encode())
                        vu, image_vue = v, image
                    else:
                        self.wfile.write(b": ok\n\n")
                    self.wfile.flush()
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass
            finally:
                with telec.cond:
                    etat.telephones -= 1

        def do_POST(self):
            if urlparse(self.path).path != "/telecommande/action":
                return self.send_error(404)
            if not self._code_bon():
                return self._envoyer(403, "text/plain; charset=utf-8", "code faux".encode())
            try:
                n = min(int(self.headers.get("Content-Length", 0)), 10000)
                ordre = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self.send_error(400)
            telec.ordonner(ordre)
            self._envoyer(200, "application/json", b'{"ok":true}')

        def do_GET(self):
            chemin = urlparse(self.path).path
            if chemin in ("/telecommande", "/telecommande/"):
                return self._envoyer(200, "text/html; charset=utf-8", page_telec)
            if chemin in ("/telecommande/flux", "/telecommande/apercu.jpg", "/telecommande/code"):
                if not self._code_bon():
                    return self._envoyer(403, "text/plain; charset=utf-8", "code faux".encode())
                if chemin == "/telecommande/flux":
                    return self._flux_telecommande()
                if chemin == "/telecommande/code":
                    return self._envoyer(200, "application/json", b'{"ok":true}')
                if not etat.apercu:
                    return self.send_error(404)
                return self._envoyer(200, "image/jpeg", etat.apercu)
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
    etat.telec.demarrer()
    demarrer_decouverte(a.port)
    print(f"Pont VideoPsalm -> OBS : http://localhost:{a.port}/  (Ctrl+C pour arrêter)", flush=True)
    print(f"Télécommande : http://<adresse de ce PC>:{a.port}/telecommande   code {etat.code}", flush=True)
    creer_serveur(etat, a.port).serve_forever()


if __name__ == "__main__":
    main()
