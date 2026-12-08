# Recalprep

Préparer des Recalbox depuis son ordinateur (Windows, macOS, Linux) : choisir les jeux, copier
jeux et BIOS, régler la machine (borne, Free Play, rotation, sortie de jeu), configurer une
manette, sauvegarder ou cloner une Recalbox, et ajouter images et fiches aux jeux.

L'outil s'ouvre dans le navigateur, mais tout reste sur l'ordinateur : rien n'est envoyé sur
Internet, sauf le téléchargement d'images quand on le demande.

## Installation

1. Télécharger l'outil : sur la page GitHub du projet, bouton **Code** puis **Download ZIP**,
   et décompresser le dossier.
2. Installer **Python 3.8 ou plus récent** :
   - Windows : https://www.python.org/downloads/ (cocher « Add python.exe to PATH ») ;
   - macOS : https://www.python.org/downloads/ ;
   - Linux : en général déjà présent (`sudo apt install python3 python3-venv` sinon).
3. Mettre le dossier `recalprep` **à côté** du dossier `roms` de la collection, par exemple :

   ```
   ma_collection/
     roms/        (un sous-dossier par console : nes, snes, fbneo, psx…)
     bios/
     recalprep/   (cet outil)
   ```

   Si ce n'est pas le cas, le bouton « Changer… » permet de choisir la collection.
4. Lancer :
   - Windows : double-clic sur `lancer-windows.bat` ;
   - macOS : double-clic sur `lancer-mac.command` (la première fois : clic droit > Ouvrir) ;
   - Linux : `./lancer-linux.sh`.

   La première fois, l'outil prépare son environnement (une minute, il faut Internet). Laisser
   ensuite la fenêtre ouverte pendant l'utilisation.

## Se connecter à une Recalbox

Taper l'adresse IP de la Recalbox (Menu > Options réseau sur la Recalbox), puis « Connecter ».
Pas besoin de régler le partage réseau de l'ordinateur : l'outil parle directement à la Recalbox.

Autres possibilités : `\\IP\share`, `smb://IP/share`, ou un **dossier** (partage déjà ouvert,
ou carte SD de la Recalbox lue sur l'ordinateur : dossier `share`).

## Redémarrer ou éteindre la Recalbox

Le bouton « Redémarrer… », à droite de la connexion, redémarre ou éteint la Recalbox. L'outil le
propose aussi après chaque changement de configuration, de manette ou de profil, et après une copie
de jeux (la Recalbox ne montre les nouveaux jeux qu'après un redémarrage). Il refuse pendant une
copie, puis se reconnecte tout seul quand la Recalbox est revenue.

Cela passe par SSH, actif par défaut sur Recalbox (identifiants d'origine root / recalboxroot).
Si « Accès SSH » a été coupé dans la configuration, il faut redémarrer depuis le menu de la Recalbox.

## Onglets

**Jeux.** Filtres (console, écran vertical, joueurs, commande, boutons, genre, région, années,
éditeur, poids, puissance nécessaire…). Les jeux déjà sur la Recalbox sont cochés. La jauge
montre la place sur la carte avant et après. « Appliquer » copie les jeux cochés, les fichiers
requis par l'arcade (parent, BIOS Neo-Geo…), les BIOS utiles, et peut supprimer les jeux décochés.
Chaque copie est vérifiée et retirée si elle est incomplète. Une marge est toujours laissée libre.

**Configuration.** Menus, verrouillage pour borne publique, Kodi, format d'image, habillages,
consoles masquées, Free Play, rotation des jeux verticaux, façon de quitter un jeu (par exemple
« maintenir START 2 s » pour une borne sans SELECT ni HOTKEY). Une copie de `recalbox.conf` est
gardée sur l'ordinateur avant chaque enregistrement, et l'outil refuse d'écrire si la carte est
pleine ou si la configuration a été abîmée (bouton « Restaurer une sauvegarde »). Le Wi-Fi, les
mots de passe et le partage réseau ne sont jamais modifiés.

**Manettes.** Retrouve les manettes vues par la Recalbox et permet d'écrire leur configuration à
la main, avec une disposition « borne 4 boutons ». Le bouton « Appuyer » détecte une touche si la
même manette est branchée sur l'ordinateur.

**Préréglages.**
- *Sélections de jeux* : enregistrer les jeux cochés sous un nom, les recocher plus tard.
- *Profils de borne* : modèles fournis (borne publique 4 boutons, bartop 2 joueurs, table
  cocktail, atelier, salon) ou profils enregistrés depuis une Recalbox bien réglée.
- *Instantanés* : sauvegarde complète des réglages d'une Recalbox (configuration, manettes,
  réglages par console, liste des jeux). Sert à restaurer une machine, ou à **cloner** une borne
  sur une autre (« Jeux » coche sa liste de jeux, « Restaurer… » recopie ses réglages).

Les préréglages sont des fichiers JSON du dossier `profils`, et les instantanés des zip du
dossier `sauvegardes_recalbox` : ils se copient et se partagent.

**Images et infos.** Prépare la collection de l'ordinateur, une seule fois pour toutes les
Recalbox :
- fiches arcade intégrées (nom, année, fabricant, genre, joueurs), sans Internet ;
- images libretro-thumbnails (captures, écrans titres ou jaquettes), gratuites et sans compte ;
  les noms sont rapprochés automatiquement et les images allégées (largeur max, PNG ou JPEG selon
  le plus léger) ;
- ScreenScraper en option (expérimental) : demande des identifiants développeur ScreenScraper ;
  un compte utilisateur gratuit donne plus de requêtes.

Les informations déjà présentes dans les `gamelist.xml` sont gardées (une copie `.bak` est faite).
Pour envoyer images et fiches : onglet Jeux, « Listes de jeux et images » coché, puis Appliquer.

## Options de lancement

```
python -m recalprep --collection CHEMIN   # autre collection
python -m recalprep --port 9000           # autre port
python -m recalprep --lan                 # utilisable depuis une tablette du réseau
python -m recalprep --sans-navigateur
```

## Tests

```
python -m tests.test_core          # coeur, en mode dossier
python -m tests.test_presets
python -m tests.test_robust
python -m tests.test_scraper [--reseau]
python -m tests.test_server
```

Les tests tournent automatiquement sous Windows, macOS et Linux à chaque envoi sur GitHub.

## Ce que l'outil ne fait pas

Il ne fournit ni jeux ni BIOS : il copie ceux de ta collection. Il ne touche jamais au Wi-Fi,
aux mots de passe ni au partage réseau de la Recalbox.

## Données incluses

- `recalprep/data/arcade_meta.json` et `arcade_db.json` : noms, années, fabricants, genres,
  nombre de joueurs et fichiers requis des jeux d'arcade, tirés des listes (DAT) de
  [FinalBurn Neo](https://github.com/finalburnneo/FBNeo) et de
  [MAME 2003-Plus](https://github.com/libretro/mame2003-plus-libretro).
- `recalprep/data/freeplay_db.json` : réglages Free Play (DIP switches) tirés des sources de FinalBurn Neo.
- Les images sont téléchargées à la demande depuis
  [libretro-thumbnails](https://github.com/libretro-thumbnails) ; elles ne sont pas dans le dépôt.

## Licence

Recalprep est un logiciel libre sous licence **GNU GPL v3** (voir `LICENSE`).

Projet indépendant, sans lien officiel avec l'équipe Recalbox.
