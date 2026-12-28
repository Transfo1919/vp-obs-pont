"""Lecture du JSON « relâché » de VideoPsalm (clés sans guillemets)."""


class _Lecteur:
    def __init__(self, texte: str):
        self.t = texte
        self.i = 0

    def _espaces(self):
        t, n = self.t, len(self.t)
        while self.i < n and t[self.i] in " \t\r\n\ufeff":
            self.i += 1

    def valeur(self):
        self._espaces()
        c = self.t[self.i]
        if c == "{":
            return self._objet()
        if c == "[":
            return self._liste()
        if c == '"':
            return self._chaine()
        return self._mot()

    def _objet(self):
        self.i += 1
        obj = {}
        while True:
            self._espaces()
            if self.t[self.i] == "}":
                self.i += 1
                return obj
            if self.t[self.i] == '"':
                cle = self._chaine()
            else:
                debut = self.i
                while self.t[self.i] not in ":":
                    self.i += 1
                cle = self.t[debut:self.i].strip()
            self._espaces()
            self.i += 1  # ':'
            obj[cle] = self.valeur()
            self._espaces()
            if self.t[self.i] == ",":
                self.i += 1

    def _liste(self):
        self.i += 1
        liste = []
        while True:
            self._espaces()
            if self.t[self.i] == "]":
                self.i += 1
                return liste
            liste.append(self.valeur())
            self._espaces()
            if self.t[self.i] == ",":
                self.i += 1

    def _chaine(self):
        self.i += 1
        morceaux = []
        t = self.t
        while True:
            c = t[self.i]
            if c == '"':
                self.i += 1
                return "".join(morceaux)
            if c == "\\":
                s = t[self.i + 1]
                if s == "u":
                    morceaux.append(chr(int(t[self.i + 2:self.i + 6], 16)))
                    self.i += 6
                    continue
                morceaux.append({"n": "\n", "t": "\t", "r": "\r"}.get(s, s))
                self.i += 2
                continue
            morceaux.append(c)
            self.i += 1

    def _mot(self):
        debut = self.i
        while self.i < len(self.t) and self.t[self.i] not in ",}] \t\r\n":
            self.i += 1
        mot = self.t[debut:self.i]
        if mot in ("true", "false"):
            return mot == "true"
        if mot == "null":
            return None
        try:
            return int(mot)
        except ValueError:
            try:
                return float(mot)
            except ValueError:
                return mot


def lire_json_vp(texte: str):
    return _Lecteur(texte).valeur()
