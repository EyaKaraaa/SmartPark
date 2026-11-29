# SmartPark — Contrat Eya ↔ Wiem

## Règle du QR code

Le QR code contient uniquement un jeton opaque généré par le backend. Exemple de test `SPK1:DEMO-P01:VALID`.

L’application d’Eya envoie le jeton complet au backend sans le modifier. Le backend vérifie la réservation, sa date, son état, l’utilisation précédente du QR et l’autorisation d’entrée ou de sortie.

## 1. Vérifier un accès

`POST /api/access/validate`

```json
{
  "gateType": "ENTRY",
  "qrToken": "SPK1:DEMO-P01:VALID",
  "deviceId": "PHONE-ENTRY-01",
  "scannedAt": "2026-11-20T13:00:00Z"
}
```

Réponse autorisée

```json
{
  "authorized": true,
  "authorizationId": "AUTH-8f21",
  "reservationId": "RES-2026-0001",
  "spaceId": "P01"
}
```

Réponse refusée

```json
{
  "authorized": false,
  "reason": "Réservation expirée"
}
```

Les valeurs possibles de `gateType` sont `ENTRY` et `EXIT`.

## 2. Confirmer le passage de la voiture

Cette requête est envoyée après la validation du QR et la détection du véhicule par la caméra.

`POST /api/access/passage`

```json
{
  "gateType": "ENTRY",
  "authorizationId": "AUTH-8f21",
  "deviceId": "PHONE-ENTRY-01",
  "detectedAt": "2026-11-20T13:00:08Z"
}
```

Réponse

```json
{
  "recorded": true
}
```

## États attendus côté backend

| Événement | État avant | État après |
|---|---|---|
| Réservation créée | Aucun | `RESERVED` |
| Passage confirmé à l’entrée | `RESERVED` | `INSIDE` |
| Passage confirmé à la sortie | `INSIDE` | `CLOSED` |

Le backend refuse une deuxième entrée, une sortie sans entrée et toute nouvelle opération après l’état `CLOSED`.

## 3. Créer une entrée sans réservation

`POST /api/access/walk-in`

```json
{
  "gateType": "ENTRY",
  "deviceId": "PHONE-ENTRY-01",
  "createdAt": "2026-11-21T12:00:00Z"
}
```

Réponse si une place est disponible

```json
{
  "authorized": true,
  "authorizationId": "AUTH-9a42",
  "accessType": "WALK_IN",
  "sessionId": "WALKIN-2026-0001",
  "ticketToken": "SPK1:WALKIN:WALKIN-2026-0001",
  "spaceId": "P02"
}
```

Le ticket temporaire est présenté au client sous forme de QR. Il est vérifié à la sortie par la route `/api/access/validate` avec `gateType` égal à `EXIT`.

La réponse de validation à la sortie contient aussi le calcul du paiement

```json
{
  "authorized": true,
  "authorizationId": "AUTH-10b2",
  "accessType": "WALK_IN",
  "spaceId": "P02",
  "paymentRequired": true,
  "paymentStatus": "PENDING",
  "durationMinutes": 75,
  "billedHours": 2,
  "hourlyRate": 2,
  "amount": 4
}
```

## 4. Confirmer le paiement horaire

`POST /api/access/payment`

```json
{
  "authorizationId": "AUTH-10b2",
  "deviceId": "PHONE-EXIT-01",
  "paidAt": "2026-11-21T14:15:00Z"
}
```

Réponse

```json
{
  "paid": true,
  "paymentStatus": "PAID",
  "amount": 4
}
```

Le backend refuse la confirmation du passage à la sortie tant que le paiement du ticket horaire est en état `PENDING`.

## 5. Supplément d'une réservation dépassée

Pour une réservation en état `INSIDE`, la validation de sortie compare l'heure actuelle avec `endAt`. Si la voiture a dépassé l'heure réservée, la réponse contient:

```json
{
  "authorized": true,
  "authorizationId": "AUTH-11c3",
  "accessType": "RESERVATION",
  "spaceId": "P01",
  "paymentRequired": true,
  "paymentStatus": "PENDING",
  "paymentReason": "RESERVATION_OVERTIME",
  "durationMinutes": 75,
  "billedHours": 2,
  "hourlyRate": 2,
  "amount": 4
}
```

Le supplément est calculé par heure supplémentaire entamée. La même route `POST /api/access/payment` confirme le paiement. Le backend refuse ensuite le passage de sortie tant que ce supplément n'est pas payé.

## Motifs de refus à prévoir

- `QR_UNKNOWN`
- `RESERVATION_EXPIRED`
- `RESERVATION_CANCELLED`
- `ENTRY_ALREADY_RECORDED`
- `ENTRY_REQUIRED`
- `SESSION_CLOSED`
- `SERVER_UNAVAILABLE`
- `PARKING_FULL`
