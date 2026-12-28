# Pont VideoPsalm vers OBS

Affiche le verset projeté dans VideoPsalm en bandeau dans le direct OBS.

## PC de projection (Windows, VideoPsalm)
1. Lancer le pont en même temps que VideoPsalm.
2. Au premier lancement, Windows demande l'accès au réseau : cocher **Réseaux privés**, puis Autoriser.
3. Le Wi-Fi doit être en **Réseau privé** : Paramètres > Réseau et Internet > Wi-Fi > (nom du réseau) > Réseau privé.
4. Noter l'adresse du PC : Invite de commandes > `ipconfig` > « Adresse IPv4 ». La réserver dans la box pour qu'elle ne change pas.
5. Ne pas réduire VideoPsalm dans la barre des tâches : le pont lit son aperçu de projection (une autre fenêtre par-dessus ne gêne pas).

## PC live (MacBook, OBS)
1. Dans la scène caméra : + > **Navigateur** (pas « Capture de fenêtre »).
   - URL : `http://<adresse du PC de projection>:8765/`
   - Largeur 1920, hauteur 1080, CSS personnalisé vide
   - décocher « Arrêter la source quand elle n'est pas visible »
2. Mettre la source au-dessus de la caméra. Dans les autres scènes : + > Navigateur > Ajouter une source existante.
3. Si macOS demande « OBS souhaite trouver des appareils sur votre réseau local » : **Autoriser**.
   Si c'était refusé : Réglages Système > Confidentialité et sécurité > **Réseau local** > activer OBS, puis quitter OBS (Cmd+Q) et le relancer.

## Si le bandeau n'apparaît pas
- Ouvrir la même adresse dans Safari sur le Mac.
  - Safari affiche la page mais pas OBS : permission « Réseau local » d'OBS.
  - Rien ne répond : pare-feu ou Wi-Fi « Public » sur le PC de projection, ou pont pas lancé.
- `http://<adresse>:8765/etat` affiche le verset en cours en texte.

## Limites
- Texte exact seulement avec la Bible Segond 1910. Avec les autres Bibles, le texte est celui lu à l'écran.
- Les chants ne sont pas envoyés : le bandeau se cache.
