# KIPATO

KIPATO est une petite application privée de suivi financier pour commerce. Elle fonctionne localement sur l'appareil, sans compte, serveur, API ni connexion Internet après le premier chargement.

## Fonctions
- Enregistrement manuel des ventes, achats et bénéfices de chaque journée.
- Totaux sur la semaine, le mois, l'année ou depuis le début.
- Comparaison graphique des ventes de la semaine avec la semaine précédente.
- Caisse avec total des dépôts, total des retraits et solde disponible.
- Historique des journées et des opérations de caisse, avec modification ou suppression des enregistrements journaliers.
- Installation PWA et interface mise en cache pour le fonctionnement hors ligne.
- Données conservées localement dans IndexedDB.

- Gestion des dettes clients, remboursements partiels, recherche et suivi du solde restant.
- Les remboursements de dettes ne sont jamais ajoutés automatiquement à la caisse.

## Rappel de 21 h
Le rappel utilise les notifications du navigateur et un minuteur local. Pour une application web 100 % hors ligne, le rappel est déclenché lorsque KIPATO reste ouvert. Les navigateurs ne garantissent pas l'exécution d'un minuteur lorsque l'application est complètement fermée. Une notification garantie en arrière-plan nécessiterait une application Android native avec une alarme locale.

## Déploiement
Site statique : publier les fichiers de la racine du dépôt, sans commande de build.

## Données
Les données restent sur l'appareil et ne sont envoyées nulle part. Effacer les données du navigateur peut les supprimer ; prévoir une sauvegarde de l'appareil si une sauvegarde exportable est ajoutée ultérieurement.