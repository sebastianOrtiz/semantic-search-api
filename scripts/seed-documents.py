#!/usr/bin/env python3
"""
Sube los READMEs de cada proyecto del ecosistema sebasing.dev a la API de
búsqueda semántica para indexar la base de conocimiento.

Uso:
    python scripts/seed-documents.py                          # localhost:8082
    python scripts/seed-documents.py --url https://nexus-crm-semantic-search-api.sebasing.dev

El script borra todos los documentos existentes antes de subir los nuevos.
"""

import argparse
import shutil
import sys
import tempfile
from pathlib import Path
from urllib import error, request
from urllib.parse import urljoin
import json

WORKSPACE = Path(__file__).resolve().parent.parent.parent.parent

READMES = [
    ("nexus-crm-api", "apps/nexus-crm-api/README.md"),
    ("event-driven-service", "apps/event-driven-service/README.md"),
    ("semantic-search-api", "apps/semantic-search-api/README.md"),
    ("nexus-crm-dashboard", "apps/nexus-crm-dashboard/README.md"),
    ("portfolio-web", "apps/portfolio-web/README.md"),
]

RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RESET = "\033[0m"


def api_get(base_url: str, path: str) -> dict:
    req = request.Request(urljoin(base_url, path))
    with request.urlopen(req, timeout=10) as res:
        return json.loads(res.read())


def api_delete(base_url: str, path: str) -> None:
    req = request.Request(urljoin(base_url, path), method="DELETE")
    try:
        with request.urlopen(req, timeout=10):
            pass
    except error.HTTPError:
        pass


def api_upload(base_url: str, filepath: Path, filename: str) -> dict:
    boundary = "----SeedBoundary"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: text/plain\r\n\r\n"
    ).encode() + filepath.read_bytes() + f"\r\n--{boundary}--\r\n".encode()

    req = request.Request(
        urljoin(base_url, "/api/v1/documents/upload"),
        data=body,
        method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    with request.urlopen(req, timeout=30) as res:
        return json.loads(res.read())


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed search API with project READMEs")
    parser.add_argument(
        "--url",
        default="http://localhost:8082",
        help="Base URL of the semantic search API (default: http://localhost:8082)",
    )
    args = parser.parse_args()
    base_url = args.url.rstrip("/")

    # Health check
    print(f"\n{YELLOW}Connecting to {base_url}...{RESET}")
    try:
        health = api_get(base_url, "/health")
        print(f"  {GREEN}OK{RESET} — {health}\n")
    except Exception as e:
        print(f"  {RED}FAILED{RESET} — {e}")
        print(f"  Make sure the semantic search API is running at {base_url}")
        sys.exit(1)

    # Delete existing documents
    print(f"{YELLOW}Cleaning existing documents...{RESET}")
    try:
        docs = api_get(base_url, "/api/v1/documents")
        items = docs.get("items", [])
        for doc in items:
            api_delete(base_url, f"/api/v1/documents/{doc['id']}")
            print(f"  {RED}Deleted{RESET} {doc['filename']}")
        if not items:
            print(f"  No documents to delete")
    except Exception as e:
        print(f"  {YELLOW}Warning: could not clean documents — {e}{RESET}")

    print()

    # Upload READMEs
    print(f"{YELLOW}Uploading READMEs...{RESET}\n")
    total_chunks = 0

    for project, readme_path in READMES:
        full_path = WORKSPACE / readme_path
        if not full_path.exists():
            print(f"  {RED}SKIP{RESET} {project} — {readme_path} not found")
            continue

        # Copy as .txt (API only accepts pdf/txt)
        tmp = Path(tempfile.mktemp(suffix=".txt"))
        shutil.copy2(full_path, tmp)

        try:
            filename = f"{project}-README.txt"
            result = api_upload(base_url, tmp, filename)
            chunks = result.get("chunkCount", 0)
            total_chunks += chunks
            print(f"  {GREEN}OK{RESET} {filename} — {chunks} chunks")
        except Exception as e:
            print(f"  {RED}FAILED{RESET} {project} — {e}")
        finally:
            tmp.unlink(missing_ok=True)

    print(f"\n{GREEN}Seed complete — {len(READMES)} documents, {total_chunks} chunks indexed.{RESET}\n")


if __name__ == "__main__":
    main()
