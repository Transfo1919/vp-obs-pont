# Pont VideoPsalm vers OBS

Affiche le verset projeté dans VideoPsalm en bandeau dans le direct OBS.

![Le bandeau dans le direct](apercu/1-exode.png)

## Installer (PC de projection, Windows)
1. Télécharger `Installer-Pont-VideoPsalm-OBS-1.0.exe` dans la page **Releases** du dépôt, puis le lancer.
   - Si Windows affiche « Windows a protégé votre ordinateur » : Informations complémentaires > Exécuter quand même (le logiciel n'est pas signé).
2. L'installateur met une icône sur le Bureau et ouvre le pare-feu pour les réseaux privés. Rien d'autre à installer.
3. Le Wi-Fi du PC doit être en **Réseau privé** : Paramètres > Réseau et Internet > Wi-Fi > (nom du réseau) > Réseau privé.
4. Réserver l'adresse du PC dans la box, pour qu'elle ne change pas d'un dimanche à l'autre.

## Pendant le culte
Ouvrir **Pont VideoPsalm OBS** en même temps que VideoPsalm et laisser la fenêtre ouverte.

![La fenêtre du pont](apercu/fenetre.png)

- **VideoPsalm** : vert quand le pont lit l'écran. Orange si VideoPsalm est fermé ou réduit dans la barre des tâches (une autre fenêtre par-dessus ne gêne pas).
- **OBS** : nombre de bandeaux reliés. Vert dès qu'OBS est branché.
- **Adresse à mettre dans OBS** : celle à taper sur le Mac, avec le bouton Copier.
- **Voir le bandeau** : ouvre la page du bandeau dans le navigateur, pour vérifier.

## PC live (MacBook, OBS)
1. Dans la scène caméra : + > **Navigateur** (pas « Capture de fenêtre »).
   - URL : l'adresse affichée dans la fenêtre du pont, par exemple `http://192.168.1.20:8765/`
   - Largeur 1920, hauteur 1080, CSS personnalisé vide
   - décocher « Arrêter la source quand elle n'est pas visible »
2. Mettre la source au-dessus de la caméra. Dans les autres scènes : + > Navigateur > Ajouter une source existante.
3. Si macOS demande « OBS souhaite trouver des appareils sur votre réseau local » : **Autoriser**.
   Si c'était refusé : Réglages Système > Confidentialité et sécurité > **Réseau local** > activer OBS, puis quitter OBS (Cmd+Q) et le relancer.

## Si le bandeau n'apparaît pas
- La fenêtre du pont indique « aucun bandeau relié » : ouvrir la même adresse dans Safari sur le Mac.
  - Safari affiche la page mais pas OBS : permission « Réseau local » d'OBS.
  - Rien ne répond : Wi-Fi « Public » sur le PC de projection, ou les deux machines ne sont pas sur le même réseau.
- `http://<adresse>:8765/etat` affiche le verset en cours en texte.
- Le journal du pont est dans `%APPDATA%\Pont VideoPsalm OBS\journal.txt`.

## Limites
- Texte exact seulement avec la Bible Segond 1910. Avec les autres Bibles, le texte est celui lu à l'écran.
- Les chants ne sont pas envoyés : le bandeau se cache.

## Fabriquer le logiciel
```
python -m venv .venv
.venv\Scripts\pip install customtkinter pillow uiautomation comtypes pyinstaller winrt-runtime winrt-Windows.Media.Ocr winrt-Windows.Graphics.Imaging winrt-Windows.Storage.Streams winrt-Windows.Globalization winrt-Windows.Foundation winrt-Windows.Foundation.Collections
.venv\Scripts\pyinstaller --noconfirm --onefile --windowed --noupx --name "Pont VideoPsalm OBS" --icon ressources/icone.ico --version-file version_info.txt --add-data "bandeau.html;." --add-data "ressources/icone.ico;." --collect-data customtkinter --collect-all winrt --collect-all uiautomation --collect-submodules comtypes app.py
ISCC installateur.iss
```
Le logiciel et l'installateur sont dans `dist\`. Sans fenêtre : `python pont.py` (affiche les versets dans la console).
