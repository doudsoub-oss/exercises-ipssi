# Projet py_chat · un chat de groupe avec des sockets

## Objectif

Écrire un **chat de groupe** en Python, uniquement avec des **sockets TCP** et du **texte** :

- un **serveur** qui accepte plusieurs clients en même temps et garde la conversation ;
- un **client** qui se connecte au serveur et permet d'écrire un message ou de lire la conversation.

Pas de HTTP, pas de bibliothèque externe : seulement les modules `socket` et `threading`.

Tout se passe dans le terminal : un serveur, puis autant de clients que l'on veut, chacun dans son propre terminal.

## Fonctionnement

1. **Connexion.** Un client se connecte au serveur. Le serveur lui demande son pseudo.
2. **Pseudo.** Le client répond avec son pseudo. Un pseudo ne peut pas être vide.
3. **Arrivée.** Une fois le pseudo choisi, la conversation affiche que ce client s'est connecté.
4. **Menu.** Le serveur propose ensuite deux choix, en boucle :
   - `1` : écrire un message. Le serveur demande le message, le client le tape au clavier, et le message est ajouté à la conversation.
   - `2` : voir toute la conversation depuis le démarrage du serveur.
   - Tout autre choix : le serveur répond que le choix est invalide et repropose le menu.
5. **Départ.** Quand un client ferme la connexion (Ctrl+C, ou Ctrl+D sous Linux et macOS, ou Ctrl+Z puis Entrée sous Windows), la conversation affiche qu'il s'est déconnecté.

La conversation est gardée **en mémoire** par le serveur : elle est perdue quand le serveur s'arrête.

## Exemple

**Terminal 1 · serveur**
```
$ python serveur.py
Serveur en écoute sur 127.0.0.1:6000
*** alice s'est connecté(e)
[14:02] alice : salut tout le monde
*** bob s'est connecté(e)
[14:03] bob : salut alice
*** alice s'est déconnecté(e)
```

**Terminal 2 · alice**
```
$ python client.py
Choisissez un pseudo > alice
Bienvenue alice !
1 : écrire un message   2 : voir la conversation > 1
Votre message > salut tout le monde
Message envoyé.
1 : écrire un message   2 : voir la conversation > 2
--- conversation ---
*** alice s'est connecté(e)
[14:02] alice : salut tout le monde
*** bob s'est connecté(e)
[14:03] bob : salut alice
--- fin ---
1 : écrire un message   2 : voir la conversation > ^C
```

**Terminal 3 · bob**
```
$ python client.py
Choisissez un pseudo > bob
Bienvenue bob !
1 : écrire un message   2 : voir la conversation > 3
Choix invalide.
1 : écrire un message   2 : voir la conversation > 1
Votre message > salut alice
Message envoyé.
1 : écrire un message   2 : voir la conversation >
```

## Protocole

Client et serveur échangent des **lignes de texte** en UTF-8, chacune terminée par un retour à la ligne.

**Le serveur pose les questions, le client répond.**

- Chaque réponse du serveur se termine par une **invite** : une ligne qui finit par ` >`.
- Le client lit les lignes du serveur et les affiche jusqu'à recevoir une invite. Il affiche l'invite, lit une ligne au clavier et l'envoie au serveur.
- Le client ne connaît pas les règles du chat : il affiche ce qu'il reçoit et envoie ce qu'on tape. C'est le serveur qui décide.

Lignes envoyées par le serveur, à reproduire exactement :

| quand | lignes envoyées |
|---|---|
| connexion | `Choisissez un pseudo >` |
| pseudo vide | `Pseudo invalide.` puis `Choisissez un pseudo >` |
| pseudo accepté | `Bienvenue alice !` puis le menu |
| menu | `1 : écrire un message   2 : voir la conversation >` |
| choix `1` | `Votre message >` |
| message reçu | `Message envoyé.` puis le menu |
| message vide | `Message vide.` puis le menu |
| choix `2` | `--- conversation ---`, une ligne par élément, `--- fin ---`, puis le menu |
| conversation vide | `--- conversation ---`, `(vide)`, `--- fin ---`, puis le menu |
| autre choix | `Choix invalide.` puis le menu |

Lignes de la conversation :

| événement | ligne |
|---|---|
| arrivée | `*** alice s'est connecté(e)` |
| message | `[14:02] alice : salut tout le monde` (heure et minutes de réception) |
| départ | `*** alice s'est déconnecté(e)` |

Le serveur retire les `>` et les espaces à la fin d'un message : aucune ligne de la conversation ne doit ressembler à une invite. Un message vide n'est pas ajouté.

Le serveur affiche aussi chaque nouvelle ligne de la conversation dans son propre terminal.

## Fichiers à rendre

| fichier | contenu |
|---|---|
| `serveur.py` | accepte les clients, un thread par client ; demande le pseudo, gère le menu, garde la conversation |
| `client.py` | se connecte, affiche ce que le serveur envoie, envoie ce que l'on tape |

Adresse et port : `127.0.0.1`, port `6000`.

## Étapes

1. **Serveur qui écoute.** Le serveur accepte un client et affiche chaque ligne qu'il reçoit.
2. **Client qui envoie.** Le client se connecte et envoie chaque ligne tapée au clavier.
3. **Plusieurs clients.** Un thread par client : deux clients peuvent être connectés en même temps.
4. **Invite.** Le serveur envoie `Choisissez un pseudo >`. Le client affiche les lignes reçues jusqu'à l'invite, puis envoie la réponse.
5. **Pseudo.** Le serveur refuse un pseudo vide. Pseudo accepté : `Bienvenue …`, et l'arrivée est ajoutée à la conversation.
6. **Menu.** Choix `1`, `2`, ou invalide.
7. **Conversation.** Une seule conversation, partagée par tous les threads. Les messages et les arrivées y sont ajoutés ; le choix `2` l'envoie en entier.
8. **Départ.** Quand la connexion d'un client se ferme, son départ est ajouté à la conversation, et le serveur continue de fonctionner pour les autres.

Tester à chaque étape avec trois terminaux : un serveur et deux clients.

## Lancer

```
terminal 1 :  python serveur.py
terminal 2 :  python client.py
terminal 3 :  python client.py
```

Toujours le serveur d'abord. `Connexion refusée` côté client : le serveur n'est pas lancé.

## Bonus

- **Sauvegarde.** Enregistrer la conversation dans une base SQLite `chat.db`, et la recharger au démarrage du serveur. Elle n'est plus perdue quand le serveur s'arrête.
- **Pseudos uniques.** Refuser un pseudo déjà utilisé par un client connecté : `Ce pseudo est déjà connecté.` puis `Choisissez un pseudo >`.
- **Choix `3` : qui est là.** Afficher la liste des pseudos connectés.
