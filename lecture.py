"""Lit ce que VideoPsalm projette : capture de son aperçu de projection + reconnaissance du texte.

VideoPsalm (1.27) n'a pas d'API et dessine le texte projeté comme une image : on capture donc
l'aperçu de projection de sa fenêtre principale (même cachée derrière une autre fenêtre) et on lit
le texte avec l'OCR intégré à Windows (français).
"""
from __future__ import annotations

import asyncio
import ctypes
import hashlib
import re
from ctypes import wintypes
from dataclasses import dataclass

import uiautomation as auto
from PIL import Image
from winrt.windows.globalization import Language
from winrt.windows.graphics.imaging import BitmapAlphaMode, BitmapPixelFormat, SoftwareBitmap
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.storage.streams import DataWriter

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
H = ctypes.c_void_p
for f, args, res in [
    (user32.GetWindowDC, [H], H), (user32.ReleaseDC, [H, H], ctypes.c_int),
    (user32.PrintWindow, [H, H, ctypes.c_uint], wintypes.BOOL),
    (user32.GetWindowRect, [H, ctypes.c_void_p], wintypes.BOOL),
    (user32.IsIconic, [H], wintypes.BOOL), (user32.IsWindow, [H], wintypes.BOOL),
    (gdi32.CreateCompatibleDC, [H], H), (gdi32.CreateCompatibleBitmap, [H, ctypes.c_int, ctypes.c_int], H),
    (gdi32.SelectObject, [H, H], H), (gdi32.DeleteObject, [H], wintypes.BOOL), (gdi32.DeleteDC, [H], wintypes.BOOL),
    (gdi32.GetDIBits, [H, H, ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint], ctypes.c_int),
]:
    f.argtypes, f.restype = args, res

TITRE_BIBLE = re.compile(r"^(?P<livre>.+?) (?P<ch>\d+):(?P<v>[\d\-, ]+) \((?P<version>[^)]+)\)$")


@dataclass
class Lecture:
    texte: str           # corps de l'écran (strophe ou verset)
    entete: str          # petit texte du haut (référence)
    pied: str            # petit texte du bas (version de la Bible, titre du chant)
    titre_panneau: str   # titre du panneau des diapositives, ex. « Genèse 1:1-31 (LSG) »


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", ctypes.c_long), ("biYPelsPerMeter", ctypes.c_long),
                ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


def capturer_fenetre(hwnd: int) -> tuple[Image.Image, tuple[int, int]] | None:
    """Image de la fenêtre (PrintWindow : marche même si elle est recouverte) et sa position écran."""
    r = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(r))
    w, h = r.right - r.left, r.bottom - r.top
    if w <= 0 or h <= 0 or user32.IsIconic(hwnd):
        return None
    hdc = user32.GetWindowDC(hwnd)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mem, bmp)
    user32.PrintWindow(hwnd, mem, 2)  # PW_RENDERFULLCONTENT : inclut la partie WPF
    bi = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mem)
    user32.ReleaseDC(hwnd, hdc)
    return Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB"), (r.left, r.top)


class Ocr:
    def __init__(self):
        self.moteur = OcrEngine.try_create_from_language(Language("fr-FR"))
        if self.moteur is None:
            raise RuntimeError("La reconnaissance de texte en français n'est pas installée dans Windows.")
        self.boucle = asyncio.new_event_loop()

    def lire(self, img: Image.Image, agrandir: float = 2.0) -> list[str]:
        if agrandir != 1:
            img = img.resize((int(img.width * agrandir), int(img.height * agrandir)), Image.BICUBIC)
        data = img.convert("RGBA").tobytes("raw", "BGRA")
        dw = DataWriter()
        dw.write_bytes(data)
        sb = SoftwareBitmap.create_copy_from_buffer(dw.detach_buffer(), BitmapPixelFormat.BGRA8,
                                                    img.width, img.height, BitmapAlphaMode.PREMULTIPLIED)
        res = self.boucle.run_until_complete(self.moteur.recognize_async(sb))
        return [l.text for l in res.lines]


class VideoPsalm:
    """Retrouve la fenêtre, l'aperçu de projection et le titre du panneau des diapositives."""

    def __init__(self):
        self.ocr = Ocr()
        self.hwnd = 0
        self.apercu = None      # rectangle écran de l'aperçu (gauche, haut, droite, bas)
        self.panneau = None     # contrôle UIA du panneau des diapositives
        self.derniere_empreinte = None
        self.empreinte_precedente = None
        self.image = None       # dernière image stable de l'aperçu (pour la télécommande)

    def localiser(self) -> bool:
        auto.SetGlobalSearchTimeout(1)
        win = auto.WindowControl(searchDepth=1, RegexName=r".* - VideoPsalm \d")
        if not win.Exists(0):
            self.hwnd = 0
            return False
        self.hwnd = win.NativeWindowHandle
        meilleur = None
        for c, _ in auto.WalkControl(win, maxDepth=7):
            if c.ClassName == "ScreenControl" and c.AutomationId == "userControl":
                b = c.BoundingRectangle
                if b.width() > 50 and (meilleur is None or b.width() * b.height() > meilleur[2] * meilleur[3]):
                    meilleur = (b.left, b.top, b.width(), b.height())
            if c.Name == "Barre d'outils de vidéoprojection":
                self.panneau = c.GetParentControl()
        if meilleur:
            l, t, w, h = meilleur
            self.apercu = (l, t, l + w, t + h)
        return self.apercu is not None

    def titre_panneau(self) -> str:
        try:
            return self.panneau.Name if self.panneau else ""
        except Exception:
            return ""

    def lire(self) -> Lecture | None:
        """None si VideoPsalm est absent ou si l'image n'a pas changé depuis la dernière lecture."""
        if not self.hwnd or not user32.IsWindow(self.hwnd):
            if not self.localiser():
                return None
        cap = capturer_fenetre(self.hwnd)
        if cap is None:
            return None
        img, (ox, oy) = cap
        l, t, r, b = self.apercu
        zone = img.crop((l - ox, t - oy, r - ox, b - oy))
        empreinte = hashlib.md5(zone.resize((64, 36)).tobytes()).digest()
        # on attend que l'image soit stable (pas au milieu d'un fondu) et qu'elle ait changé
        stable = empreinte == self.empreinte_precedente
        self.empreinte_precedente = empreinte
        if not stable or empreinte == self.derniere_empreinte:
            return None
        self.derniere_empreinte = empreinte
        self.image = zone
        w, h = zone.size
        haut, bas = int(h * 0.09), int(h * 0.92)
        entete = " ".join(self.ocr.lire(zone.crop((int(w * 0.55), 0, w, haut)), 3))
        corps = "\n".join(self.ocr.lire(zone.crop((0, haut, w, bas)), 2))
        pied = " ".join(self.ocr.lire(zone.crop((0, bas, w, h)), 3))
        return Lecture(corps.strip(), entete.strip(), pied.strip(), self.titre_panneau())
