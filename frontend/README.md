# SmartPark — Travail d’Eya, semaine 1

Ce dossier contient la structure des deux smartphones de vérification, le scanner QR, les sons de validation et d’erreur, une détection de passage par mouvement et une API simulée. Le parking accepte les clients avec réservation et sans réservation.

## Lancer sur l’ordinateur

Dans le terminal VS Code, ouvrir ce dossier puis exécuter

```bash
python -m http.server 8080
```

Ouvrir ensuite `http://localhost:8080` dans Chrome.

La page `qr-demo.html` affiche un QR valide à présenter devant la caméra pendant le test.

## Configurer les deux smartphones

- Smartphone d’entrée `?gate=entry`
- Smartphone de sortie `?gate=exit`

La version de semaine 1 utilise `sessionStorage`, donc le scénario complet doit être testé dans le même navigateur. La connexion au backend de Wiem permettra aux deux smartphones de partager le même état.

## Démonstration sans caméra

1. Choisir Entrée.
2. Garder le code `SPK1:DEMO-P01:VALID`.
3. Cliquer sur Vérifier ce code.
4. Écouter le son positif.
5. Cliquer sur Simuler le passage.
6. Choisir Sortie et refaire les étapes 3 à 5.

Tester ensuite les codes `EXPIRED` et `CANCELLED` pour entendre le son d’erreur.

## Contenu du dossier

- `index.html` interface mobile des deux bornes
- `qr-demo.html` QR code valide pour tester la caméra
- `app.js` caméra, scanner, sons et passage
- `mock-api.js` réponses simulées du backend
- `config.js` choix entre backend simulé et backend réel
- `api.js` communication avec le backend de Wiem
- `logic.js` format des messages envoyés au backend
- `CONTRAT_API_WIEM.md` document à valider avec Wiem
- `SCENARIOS_SEMAINE1.md` scénarios fonctionnels
- `manifest.webmanifest` et `service-worker.js` préparation PWA

## Livrables de la semaine 1 couverts

- Analyse des scénarios d’entrée et de sortie
- Format du QR et contrat des API
- Structure de l’application d’entrée
- Structure de l’application de sortie
- Scanner QR préparé
- Sons de validation et d’erreur
- Données simulées pour travailler avant le backend réel
- Ticket QR temporaire pour les clients sans réservation
- Calcul du paiement horaire et confirmation simulée à la sortie
- Calcul du supplément pour une réservation dépassée

Le tarif de démonstration est défini dans `config.js` avec `hourlyRateTnd`. Il peut être modifié sans changer la logique de l’application.

Pour tester le dépassement en mode simulé: faire d'abord une entrée avec `SPK1:DEMO-P01:OVERTIME`, simuler le passage, sélectionner Sortie, vérifier le même code puis confirmer le supplément affiché.

## Point technique à valider sur smartphone

La caméra du navigateur demande une page servie en HTTPS. Le test sur ordinateur fonctionne via `localhost`. Le déploiement HTTPS sera préparé avant le test réel sur les deux smartphones.
