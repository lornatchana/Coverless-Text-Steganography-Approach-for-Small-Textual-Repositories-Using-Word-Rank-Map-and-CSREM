"""
rsa_file_oaep.py

Chiffrement du fichier de reconstruction pour le projet de stéganographie.

Principe :
1. Le programme crée d'abord un fichier reconstruction.json en clair
   contenant le triplet CSRE et les valeurs ASCII.
2. Le fichier entier est lu sous forme d'octets.
3. Son contenu est chiffré avec AES-256-GCM.
4. La clé AES aléatoire est chiffrée avec RSA-OAEP/SHA-256.
5. Le résultat est enregistré dans reconstruction.enc.json.
6. Le fichier clair peut ensuite être supprimé.

A l'extraction :
1. La clé AES est récupérée avec la clé privée RSA.
2. Le contenu chiffré est déchiffré avec AES-GCM.
3. Le fichier reconstruction.json est recréé.
4. Le triplet CSRE et les valeurs ASCII sont relus depuis ce fichier.
"""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path
from typing import Optional, Tuple, List, Any, Iterable

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


AAD = b"STEGANOGRAPHY-CSRE-FILE-v1"


def _b64e(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def _b64d(data: str) -> bytes:
    return base64.b64decode(data.encode("ascii"))


def generate_rsa_keypair(
    private_key_path: str = "private directory/receiver_private_key.pem",
    public_key_path: str = "private directory/receiver_public_key.pem",
    password: Optional[str] = None,
    key_size: int = 3072,
) -> Tuple[str, str]:
    if key_size < 2048:
        raise ValueError("RSA key_size must be at least 2048 bits.")

    private_path = Path(private_key_path)
    public_path = Path(public_key_path)

    private_path.parent.mkdir(parents=True, exist_ok=True)
    public_path.parent.mkdir(parents=True, exist_ok=True)

    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=key_size,
    )

    if password:
        private_encryption = serialization.BestAvailableEncryption(
            password.encode("utf-8")
        )
    else:
        private_encryption = serialization.NoEncryption()

    private_path.write_bytes(
        private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=private_encryption,
        )
    )

    public_path.write_bytes(
        private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )

    return str(private_path), str(public_path)


def load_public_key(public_key_path: str):
    return serialization.load_pem_public_key(
        Path(public_key_path).read_bytes()
    )


def load_private_key(
    private_key_path: str,
    password: Optional[str] = None,
):
    password_bytes = password.encode("utf-8") if password else None

    return serialization.load_pem_private_key(
        Path(private_key_path).read_bytes(),
        password=password_bytes,
    )


def create_reconstruction_file(
    triplet: Iterable[int],
    ascii_values: Iterable[Any],
    output_file: str = "private directory/reconstruction.json",
) -> str:
    """
    Crée explicitement le fichier de reconstruction en clair.
    """
    triplet_list = [int(x) for x in triplet]

    if len(triplet_list) != 3:
        raise ValueError(
            "The CSRE triplet must contain exactly 3 values."
        )

    payload = {
        "version": 1,
        "triplet": triplet_list,
        "ascii_values": list(ascii_values),
    }

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return str(output_path)


def encrypt_file(
    input_file: str,
    public_key_path: str,
    output_file: str = "private directory/reconstruction.enc.json",
) -> str:
    """
    Chiffre le contenu complet du fichier input_file.

    Le fichier est lu comme une suite d'octets.
    AES-256-GCM chiffre ces octets.
    RSA-OAEP/SHA-256 chiffre uniquement la clé AES.
    """
    input_path = Path(input_file)

    if not input_path.exists():
        raise FileNotFoundError(
            f"Input file not found: {input_file}"
        )

    plaintext = input_path.read_bytes()

    public_key = load_public_key(public_key_path)

    aes_key = AESGCM.generate_key(bit_length=256)
    aesgcm = AESGCM(aes_key)

    nonce = os.urandom(12)

    ciphertext = aesgcm.encrypt(
        nonce,
        plaintext,
        AAD,
    )

    encrypted_aes_key = public_key.encrypt(
        aes_key,
        padding.OAEP(
            mgf=padding.MGF1(
                algorithm=hashes.SHA256()
            ),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )

    envelope = {
        "version": 1,
        "scheme": "RSA-OAEP-SHA256 + AES-256-GCM",
        "source_filename": input_path.name,
        "encrypted_key": _b64e(encrypted_aes_key),
        "nonce": _b64e(nonce),
        "ciphertext": _b64e(ciphertext),
    }

    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    output_path.write_text(
        json.dumps(envelope, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return str(output_path)


def decrypt_file(
    encrypted_file: str,
    private_key_path: str,
    output_file: Optional[str] = None,
    password: Optional[str] = None,
) -> str:
    """
    Déchiffre reconstruction.enc.json et recrée le fichier clair.
    """
    encrypted_path = Path(encrypted_file)

    envelope = json.loads(
        encrypted_path.read_text(encoding="utf-8")
    )

    private_key = load_private_key(
        private_key_path,
        password=password,
    )

    encrypted_aes_key = _b64d(
        envelope["encrypted_key"]
    )
    nonce = _b64d(envelope["nonce"])
    ciphertext = _b64d(
        envelope["ciphertext"]
    )

    aes_key = private_key.decrypt(
        encrypted_aes_key,
        padding.OAEP(
            mgf=padding.MGF1(
                algorithm=hashes.SHA256()
            ),
            algorithm=hashes.SHA256(),
            label=None,
        ),
    )

    aesgcm = AESGCM(aes_key)

    try:
        plaintext = aesgcm.decrypt(
            nonce,
            ciphertext,
            AAD,
        )
    except InvalidTag as exc:
        raise ValueError(
            "Decryption failed: wrong key, corrupted file, "
            "or modified ciphertext."
        ) from exc

    if output_file is None:
        source_name = envelope.get(
            "source_filename",
            "reconstruction.json"
        )
        output_path = encrypted_path.parent / source_name
    else:
        output_path = Path(output_file)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(plaintext)

    return str(output_path)


def read_reconstruction_file(
    reconstruction_file: str,
) -> Tuple[Tuple[int, int, int], List[Any]]:
    """
    Lit le fichier reconstruction.json après déchiffrement.
    """
    payload = json.loads(
        Path(reconstruction_file).read_text(
            encoding="utf-8"
        )
    )

    triplet_values = payload.get("triplet")
    ascii_values = payload.get(
        "ascii_values",
        [],
    )

    if (
        not isinstance(triplet_values, list)
        or len(triplet_values) != 3
    ):
        raise ValueError(
            "Malformed reconstruction file."
        )

    triplet = tuple(
        int(x) for x in triplet_values
    )

    return triplet, ascii_values


def remove_plain_file(file_path: str) -> None:
    """
    Supprime le fichier clair après chiffrement ou après utilisation.
    """
    path = Path(file_path)
    if path.exists():
        path.unlink()
