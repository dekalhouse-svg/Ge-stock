# GE-STOCK

Application privée de gestion de stock, achats, ventes, dépenses et statistiques, conçue pour Android et utilisable hors ligne.

## Fonctionnalités
- Stock local IndexedDB, sans compte ni backend.
- Approvisionnements suivis par lots.
- Coût des ventes calculé en FIFO.
- Ventes, dépenses et marge nette.
- Alertes de stock faible.
- Durée d'écoulement estimée à partir des ventes.
- Export CSV et sauvegarde/restauration JSON.
- PWA avec cache hors ligne et identité SVG noir et blanc.

## Déploiement
Site statique : publier le contenu de la racine du dépôt, sans commande de build.

## Données
Les données sont stockées dans IndexedDB sur le navigateur de l'appareil. Exporter régulièrement une sauvegarde JSON. Le service worker met en cache l'interface ; le premier chargement nécessite une connexion.
