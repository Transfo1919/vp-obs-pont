# Pont VideoPsalm vers OBS

Affiche le verset projeté dans VideoPsalm en bandeau dans le direct OBS.

![Le bandeau dans le direct](apercu/1-exode.png)

## Installer (PC de projection, Windows)
1. Télécharger `Installer-Pont-VideoPsalm-OBS-1.1.exe` dans la page **Releases** du dépôt, puis le lancer.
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

## Télécommande sur téléphone
Un téléphone branché sur le même Wi-Fi peut piloter VideoPsalm : voir ce qui est projeté, choisir un chant de l'agenda ou une diapositive, Suivant, Précédent, écran noir, texte masqué, bouclier.

![La télécommande](apercu/telecommande.png)

**Avec l'appli Android** (`Telecommande-Bethesda.apk`, dans la page Releases) : elle trouve toute seule le PC de projection sur le Wi-Fi, garde l'écran allumé, et les boutons de volume font Suivant (volume bas) et Précédent (volume haut).
- Installer : ouvrir l'APK sur le téléphone, autoriser l'installation depuis cette source si Android le demande.
- Si l'appli ne trouve pas le PC : taper l'adresse affichée dans la fenêtre du pont.

**Sans l'appli** (iPhone, ou tout autre téléphone) :

1. Sur le téléphone, ouvrir l'adresse affichée dans la carte **Télécommande** de la fenêtre du pont, par exemple `http://192.168.1.20:8765/telecommande`.
2. Taper le **code à 4 chiffres** affiché à côté. Le téléphone le garde. Le code empêche une autre personne sur le Wi-Fi de l'église de prendre la main ; pour le changer, effacer `%APPDATA%\Pont VideoPsalm OBS\code-telecommande.txt` et relancer le pont.
3. Astuce : ajouter la page à l'écran d'accueil du téléphone.

VideoPsalm n'a pas besoin d'être au premier plan. Il ne donne que les diapositives visibles dans sa liste (environ 6 autour de celle en cours) : pour un long passage, la liste du téléphone suit la diapositive en cours.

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
.venv\Scripts\pyinstaller --noconfirm --onefile --windowed --noupx --name "Pont VideoPsalm OBS" --icon ressources/icone.ico --version-file version_info.txt --add-data "bandeau.html;." --add-data "telecommande.html;." --add-data "ressources/icone.ico;." --collect-data customtkinter --collect-all winrt --collect-all uiautomation --collect-submodules comtypes app.py
ISCC installateur.iss
```
Le logiciel et l'installateur sont dans `dist\`. Sans fenêtre : `python pont.py` (affiche les versets dans la console).

Appli Android : dans `appli-android`, `flutter build apk --release`, puis copier `build/app/outputs/flutter-apk/app-release.apk` en `dist/Telecommande-Bethesda.apk`.
L'appli cherche le pont en envoyant `BETHESDA-PONT?` en UDP sur le port 8766 à tout le réseau ; le pont répond avec son nom et son port.
