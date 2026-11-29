# SmartPark — Scénarios de contrôle d’accès

## S01 — Entrée autorisée

1. Le client présente le QR de sa réservation.
2. Le smartphone d’entrée lit le QR.
3. Le backend confirme que la réservation est valide.
4. Le smartphone émet le son positif.
5. La caméra surveille le passage.
6. La voiture passe.
7. L’application confirme le passage au backend.
8. La réservation passe de `RESERVED` à `INSIDE`.

## S02 — Entrée refusée

Le QR est inconnu, expiré, annulé ou déjà utilisé. Le smartphone émet le son d’erreur, affiche le motif et n’active pas la détection du passage.

## S03 — Sortie autorisée

Le QR correspond à une réservation en état `INSIDE`. Le smartphone de sortie émet le son positif, détecte le véhicule puis confirme la sortie. La session passe à `CLOSED`.

## S04 — Sortie refusée

La sortie est refusée si aucune entrée n’a été enregistrée, si la session est clôturée ou si le QR est invalide. Le smartphone émet le son d’erreur.

## S05 — QR scanné plusieurs fois

Le backend garde une seule entrée et une seule sortie. Une seconde tentative reçoit un refus clair.

## S06 — Voiture absente après validation

Le QR peut être valide sans passage immédiat. L’application attend le véhicule. Une autorisation doit expirer côté backend après un délai défini avec Wiem.

## S07 — Connexion indisponible

L’application affiche « Serveur indisponible » et demande de réessayer. Aucun accès n’est enregistré localement comme définitif.

## S08 — Caméra indisponible

L’application affiche un message demandant de vérifier l’autorisation de la caméra. Le responsable peut utiliser la simulation pendant la démonstration.

## S09 — Passage détecté

Après une validation réussie, un mouvement important et continu dans l’image déclenche la confirmation de passage.

## S10 — Entrée sans réservation

Le smartphone d’entrée demande au backend une place disponible. Le backend crée une session `WALK_IN`, attribue une place et renvoie un ticket QR temporaire. Le client photographie ce ticket. Après la détection de la voiture, la session passe à `INSIDE`.

## S11 — Sortie sans réservation

Le client présente son ticket QR temporaire au smartphone de sortie. Le backend vérifie que la session est en état `INSIDE`, calcule la durée et le montant horaire. Après confirmation du paiement puis détection du véhicule, la session passe à `CLOSED`.

## S12 — Réservation dépassée

Le client réservé présente son QR à la sortie. Si l'heure actuelle dépasse l'heure de fin de réservation, le backend calcule les heures supplémentaires entamées. La sortie reste bloquée jusqu'à la confirmation du paiement. Après paiement puis détection du véhicule, la réservation passe à `CLOSED`.
