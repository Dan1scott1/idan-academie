# iDan Académie

Plateforme de formations en ligne de Dan Ilunga, à Kinshasa.

Le site est statique (GitHub Pages). Les données des apprenants, les demandes d'accès,
les résultats et les attestations sont gérés côté serveur par un script Google Apps Script privé.
Les cours payants sont chiffrés (AES-GCM) ; leur clé n'est remise qu'aux apprenants
autorisés, après connexion par code e-mail.

Ce dépôt ne contient aucun secret.

## Sécurité

Ce dépôt est public et ne contient aucun secret : ni clé de formation, ni mot de passe, ni code du script serveur. Le contenu payant des formations est chiffré (AES-GCM, clé dérivée par PBKDF2). Les clés ne sont remises par le serveur qu'aux apprenants autorisés, après connexion par code envoyé par e-mail.

La page publiée applique une politique de sécurité du contenu (CSP) par empreintes de scripts, refuse l'affichage dans un cadre et limite le référent. Le serveur vérifie lui-même chaque permission, journalise les actions sensibles et sauvegarde ses données chaque nuit.

Pour signaler une faille : voir `.well-known/security.txt`.
