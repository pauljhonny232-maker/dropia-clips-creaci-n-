#!/usr/bin/env python3
"""Decrypt a transfer manifest and reconstruct MP4s from GitHub Git Blob SHAs."""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

AAD = b"rubius-clips-01-19-transfer-v1"


def decrypt(encrypted_path: Path, private_key_path: Path) -> dict:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    enc = json.loads(encrypted_path.read_text(encoding="utf-8"))
    if enc.get("format") != "rubius-git-blob-transfer-v1":
        raise ValueError("formato de manifest no reconocido")
    private_key = serialization.load_pem_private_key(private_key_path.read_bytes(), password=None)
    key = private_key.decrypt(
        base64.b64decode(enc["wrapped_key_b64"]),
        padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()),
                     algorithm=hashes.SHA256(), label=None),
    )
    raw = AESGCM(key).decrypt(
        base64.b64decode(enc["nonce_b64"]),
        base64.b64decode(enc["ciphertext_b64"]),
        AAD,
    )
    return json.loads(raw.decode("utf-8"))


def fetch_blob(repo: str, sha: str) -> bytes:
    proc = subprocess.run(
        ["gh", "api", f"repos/{repo}/git/blobs/{sha}", "--jq", ".content"],
        check=True, capture_output=True,
    )
    encoded = b"".join(proc.stdout.split())
    return base64.b64decode(encoded, validate=True)


def git_blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True, type=Path)
    ap.add_argument("--private-key", required=True, type=Path)
    ap.add_argument("--salida", required=True, type=Path)
    ap.add_argument("--only", action="append", help="recuperar solo este nombre de MP4; se puede repetir")
    ap.add_argument("--write-manifest", type=Path, help="guardar metadata descifrada (ruta ignorada recomendada)")
    a = ap.parse_args()

    manifest = decrypt(a.manifest, a.private_key)
    repo = manifest["repo"]
    selected = manifest["media"]
    if a.only:
        unknown = sorted(set(a.only) - {item["name"] for item in manifest["media"]})
        if unknown:
            raise SystemExit(f"MP4 no presente en el manifest: {unknown}")
        selected = [item for item in manifest["media"] if item["name"] in set(a.only)]
    if not selected:
        raise SystemExit("no hay archivos seleccionados para recuperar")
    a.salida.mkdir(parents=True, exist_ok=True)
    if a.write_manifest:
        a.write_manifest.parent.mkdir(parents=True, exist_ok=True)
        a.write_manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    for item in selected:
        path = a.salida / item["name"]
        partial = path.with_name(path.name + ".partial")
        digest = hashlib.sha256()
        written = 0
        try:
            with partial.open("wb") as out:
                for chunk in sorted(item["chunks"], key=lambda c: c["index"]):
                    data = fetch_blob(repo, chunk["sha"])
                    if len(data) != chunk["size"]:
                        raise RuntimeError(f"tamaño incorrecto para bloque {chunk['index']} de {item['name']}")
                    if git_blob_sha(data) != chunk["sha"]:
                        raise RuntimeError(f"SHA Git inválido para bloque {chunk['index']} de {item['name']}")
                    out.write(data)
                    digest.update(data)
                    written += len(data)
                    print(f"Descargado {item['name']}: {written:,}/{item['size']:,} bytes", flush=True)
            if written != item["size"] or digest.hexdigest() != item["sha256"]:
                raise RuntimeError(f"verificación SHA/tamaño falló para {item['name']}")
            partial.replace(path)
        except Exception:
            partial.unlink(missing_ok=True)
            raise
        print(f"Verificado: {path} ({written:,} bytes)", flush=True)

    print(f"Recuperados {len(selected)} clips en {a.salida}")


if __name__ == "__main__":
    main()
