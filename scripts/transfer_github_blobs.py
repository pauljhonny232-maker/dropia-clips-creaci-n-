#!/usr/bin/env python3
"""Temporarily transfer rendered MP4s through GitHub's Git Blob API.

The media is uploaded as unreferenced, chunked Git blobs (never added to a
branch tree). The blob SHA manifest is encrypted with a local RSA public key;
only the sandbox holding the matching private key can reconstruct the files.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

CHUNK_SIZE = 4 * 1024 * 1024
AAD = b"rubius-clips-01-19-transfer-v1"
API_VERSION = "2022-11-28"


def post_blob(repo: str, token: str, data: bytes) -> str:
    body = json.dumps({
        "content": base64.b64encode(data).decode("ascii"),
        "encoding": "base64",
    }).encode("utf-8")
    url = f"https://api.github.com/repos/{repo}/git/blobs"
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": API_VERSION,
        "Content-Type": "application/json",
        "User-Agent": "dropia-rubius-clip-transfer",
    }
    for attempt in range(5):
        req = urllib.request.Request(url, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=180) as response:
                result = json.loads(response.read().decode("utf-8"))
            sha = result.get("sha")
            if not sha:
                raise RuntimeError("GitHub no devolvió el SHA del blob")
            return sha
        except urllib.error.HTTPError as e:
            details = e.read().decode("utf-8", "replace")[:800]
            if e.code in (403, 429, 500, 502, 503, 504) and attempt < 4:
                wait = min(60, 2 ** (attempt + 1))
                print(f"Git Blob API HTTP {e.code}; reintento en {wait}s", flush=True)
                time.sleep(wait)
                continue
            raise RuntimeError(f"Git Blob API HTTP {e.code}: {details}") from e
        except (TimeoutError, urllib.error.URLError) as e:
            if attempt < 4:
                wait = min(60, 2 ** (attempt + 1))
                print(f"Git Blob API temporalmente no disponible; reintento en {wait}s", flush=True)
                time.sleep(wait)
                continue
            raise RuntimeError(f"Git Blob API no respondió: {e}") from e
    raise RuntimeError("no se pudo guardar el blob tras varios intentos")


def encrypt_manifest(data: dict, public_key_path: Path) -> dict:
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    public_key = serialization.load_pem_public_key(public_key_path.read_bytes())
    key = os.urandom(32)
    nonce = os.urandom(12)
    plaintext = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    ciphertext = AESGCM(key).encrypt(nonce, plaintext, AAD)
    wrapped_key = public_key.encrypt(
        key,
        padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()),
                     algorithm=hashes.SHA256(), label=None),
    )
    return {
        "format": "rubius-git-blob-transfer-v1",
        "algorithm": "RSA-OAEP-SHA256 + AES-256-GCM",
        "aad": AAD.decode("ascii"),
        "wrapped_key_b64": base64.b64encode(wrapped_key).decode("ascii"),
        "nonce_b64": base64.b64encode(nonce).decode("ascii"),
        "ciphertext_b64": base64.b64encode(ciphertext).decode("ascii"),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--videos", required=True, type=Path)
    ap.add_argument("--qa-manifest", required=True, type=Path)
    ap.add_argument("--public-key", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--max-file-mb", type=int, default=95)
    a = ap.parse_args()

    repo = os.environ.get("GITHUB_REPOSITORY")
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not repo or not token:
        raise SystemExit("GITHUB_REPOSITORY y GH_TOKEN/GITHUB_TOKEN deben estar definidos")
    if not a.videos.is_dir():
        raise SystemExit(f"no existe la carpeta de videos: {a.videos}")

    qa = json.loads(a.qa_manifest.read_text(encoding="utf-8"))
    clips_by_name = {c["archivo_final"]: c for c in qa.get("clips", [])}
    files = sorted(a.videos.glob("*.mp4"))
    expected = {f"Rubius_Final_Clip{i:02}_1440x2560_60fps.mp4" for i in range(1, 20)}
    found = {p.name for p in files}
    if found != expected:
        missing = sorted(expected - found)
        extra = sorted(found - expected)
        raise SystemExit(f"se requieren exactamente los 19 finales; faltan={missing}, sobran={extra}")
    if set(clips_by_name) != expected:
        raise SystemExit("el manifiesto de QA no contiene exactamente los clips 01–19")

    manifest = {
        "schema": "rubius-clips-transfer/1",
        "repo": repo,
        "run_id": os.environ.get("GITHUB_RUN_ID"),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "media": [],
    }
    total_bytes = 0
    for file in files:
        size = file.stat().st_size
        if size <= 0 or size >= a.max_file_mb * 1_000_000:
            raise SystemExit(f"{file.name} tiene tamaño inválido para Drive: {size} bytes")
        digest = hashlib.sha256()
        chunk_refs = []
        with file.open("rb") as f:
            index = 0
            while True:
                chunk = f.read(CHUNK_SIZE)
                if not chunk:
                    break
                digest.update(chunk)
                sha = post_blob(repo, token, chunk)
                chunk_refs.append({"index": index, "sha": sha, "size": len(chunk)})
                index += 1
                print(f"Transferido {file.name}: bloque {index} ({len(chunk):,} bytes)", flush=True)
                time.sleep(0.2)
        clip = clips_by_name.get(file.name, {})
        manifest["media"].append({
            "name": file.name,
            "size": size,
            "sha256": digest.hexdigest(),
            "chunks": chunk_refs,
            "clip": clip,
        })
        total_bytes += size

    encrypted = encrypt_manifest(manifest, a.public_key)
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(encrypted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Transferencia preparada: {len(files)} MP4, {total_bytes / 1_000_000:.1f} MB; "
          f"manifest cifrado en {a.output}", flush=True)


if __name__ == "__main__":
    main()
