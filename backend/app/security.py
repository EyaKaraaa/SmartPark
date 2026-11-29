"""Hachage des mots de passe (PBKDF2-SHA256, bibliothèque standard Python)."""
import hashlib
import hmac
import secrets

ITERATIONS = 120_000


def hacher_mot_de_passe(mot_de_passe: str) -> str:
    sel = secrets.token_hex(16)
    empreinte = hashlib.pbkdf2_hmac(
        "sha256", mot_de_passe.encode("utf-8"), bytes.fromhex(sel), ITERATIONS
    ).hex()
    return f"pbkdf2${ITERATIONS}${sel}${empreinte}"


def verifier_mot_de_passe(mot_de_passe: str, stocke: str) -> bool:
    try:
        _, iterations, sel, empreinte = stocke.split("$")
        calcule = hashlib.pbkdf2_hmac(
            "sha256", mot_de_passe.encode("utf-8"), bytes.fromhex(sel), int(iterations)
        ).hex()
        return hmac.compare_digest(calcule, empreinte)
    except (ValueError, AttributeError):
        return False
