"""Retrouve le verset exact de la Bible Segond 1910 à partir du texte lu à l'écran."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

from vp_json import lire_json_vp

BIBLE_LSG = Path(r"C:\Users\Public\Documents\VideoPsalm\Bibles\French Louis Segond (1910).json")


@dataclass
class Verset:
    livre: str
    chapitre: int
    verset: int
    texte: str
    norm: str


@dataclass
class Trouve:
    livre: str
    chapitre: int
    debut: int
    fin: int
    texte: str
    score: float

    @property
    def reference(self) -> str:
        v = f"{self.debut}" if self.debut == self.fin else f"{self.debut}-{self.fin}"
        return f"{self.livre} {self.chapitre}:{v}"


def normaliser(t: str) -> str:
    t = t.replace("œ", "oe").replace("Œ", "oe").replace("æ", "ae")
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9]+", " ", t)
    # l'OCR confond souvent « Il » et « II » : tout devient « il »
    return re.sub(r"\bii\b", "il", t).strip()


class Bible:
    def __init__(self, chemin: Path = BIBLE_LSG):
        b = lire_json_vp(chemin.read_text(encoding="utf-8-sig"))
        self.versets: list[Verset] = []
        for t in b["Testaments"]:
            for livre in t["Books"]:
                nc = 0
                for ch in livre["Chapters"]:
                    nc = ch.get("ID", nc + 1)
                    nv = 0
                    for v in ch["Verses"]:
                        nv = v.get("ID", nv + 1)
                        txt = v.get("Text", "")
                        self.versets.append(Verset(livre["Text"], nc, nv, txt, normaliser(txt)))
        self.index: dict[str, list[int]] = defaultdict(list)
        for i, v in enumerate(self.versets):
            for m in set(v.norm.split()):
                if len(m) >= 4:
                    self.index[m].append(i)
        self.livres = sorted({v.livre for v in self.versets}, key=len, reverse=True)

    def chercher(self, texte_lu: str, seuil: float = 0.72) -> Trouve | None:
        """Le passage (un ou plusieurs versets qui se suivent) le plus proche du texte lu."""
        lu = normaliser(re.sub(r"(?m)^\s*\d+\s+", " ", texte_lu))  # numéros de versets en tête de ligne
        mots = [m for m in set(lu.split()) if len(m) >= 4 and m in self.index]
        if len(lu) < 12 or not mots:
            return None
        # les mots rares comptent plus que les mots fréquents
        compte: Counter[int] = Counter()
        for m in mots:
            poids = 1.0 / (1 + len(self.index[m]) / 200)
            for i in self.index[m]:
                compte[i] += poids
        meilleur: Trouve | None = None
        for i, _ in compte.most_common(40):
            v = self.versets[i]
            fin, bloc = i, v.norm
            score = SequenceMatcher(None, lu, bloc, autojunk=False).ratio()
            # le texte lu peut contenir plusieurs versets : on prolonge tant que ça s'améliore
            while fin + 1 < len(self.versets):
                s = self.versets[fin + 1]
                if (s.livre, s.chapitre) != (v.livre, v.chapitre):
                    break
                essai = bloc + " " + s.norm
                sc = SequenceMatcher(None, lu, essai, autojunk=False).ratio()
                if sc <= score:
                    break
                fin, bloc, score = fin + 1, essai, sc
            if meilleur is None or score > meilleur.score:
                texte = " ".join(self.versets[k].texte for k in range(i, fin + 1))
                meilleur = Trouve(v.livre, v.chapitre, v.verset, self.versets[fin].verset, texte, score)
        return meilleur if meilleur and meilleur.score >= seuil else None
