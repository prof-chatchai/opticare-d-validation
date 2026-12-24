"""Download the public benchmark data used in the study (not redistributed here).

Nurse rostering instances 1-24 and their best-known solutions come from
schedulingbenchmarks.org; the aviation benchmark is the ML-KULeuven repository
pinned at the commit that was used. SHA-256 hashes are checked after download.
"""
import hashlib
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "evidence" / "AR8" / "local_data"
FILES = [
    ("DS-HC03/instances1_24.zip", "https://www.schedulingbenchmarks.org/nrp/data/instances1_24.zip",
     "43e0036d9111e352cfbc42d0f351a5a150e3d467b5366cc4176e9726515d01a7"),
    ("DS-NO01/instances1_24solutions.zip", "https://www.schedulingbenchmarks.org/nrp/data/instances1_24solutions.zip",
     "0ef6ad52f6bc0143693406a6b5c9075cb0ab54556cb1be975e1c612197b265ed"),
]
AVIATION_URL = "https://github.com/ML-KULeuven/Explainable-Workforce-Scheduling.git"
AVIATION_COMMIT = "4f51e9696f7f75450a98328aaea21ca3a6827660"

for rel, url, sha in FILES:
    dest = BASE / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        urllib.request.urlretrieve(url, dest)
    got = hashlib.sha256(dest.read_bytes()).hexdigest()
    print(rel, "OK" if got == sha else f"HASH MISMATCH {got}")

repo = BASE / "DS-AV01" / "repo"
if not repo.exists():
    subprocess.run(["git", "clone", AVIATION_URL, str(repo)], check=True)
subprocess.run(["git", "-C", str(repo), "checkout", AVIATION_COMMIT], check=True)
print("aviation repo at", AVIATION_COMMIT)
