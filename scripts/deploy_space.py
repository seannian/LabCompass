"""Publish this repo to a Hugging Face Space (Docker SDK).

Run by .github/workflows/deploy-space.yml on every push to main. It needs an
HF_TOKEN with write access in the environment. The Space is created as private
the first time (owner = the token's account) and updated in place after that.

    HF_TOKEN=... python scripts/deploy_space.py                # deploy
    python scripts/deploy_space.py --dry-run --out /tmp/space  # build the upload folder only
"""

from __future__ import annotations

import argparse
import os
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IGNORE = shutil.ignore_patterns(".git", ".github", ".venv", ".claude", "__pycache__", ".pytest_cache",
                                "cache", "embeddings_*.npy", ".DS_Store")

# Spaces read their settings from YAML front matter at the top of README.md.
FRONT_MATTER = """---
title: LabCompass
emoji: 🧭
colorFrom: blue
colorTo: yellow
sdk: docker
app_port: 7860
pinned: false
short_description: Match research interests to UIUC CS faculty
---

"""


def stage(out: Path) -> Path:
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(ROOT, out, ignore=IGNORE)
    readme = out / "README.md"
    readme.write_text(FRONT_MATTER + readme.read_text())
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--space", default=os.environ.get("HF_SPACE_NAME") or "labcompass",
                    help="Space name, or owner/name")
    ap.add_argument("--public", action="store_true", help="create the Space as public (default: private)")
    ap.add_argument("--dry-run", action="store_true", help="only build the upload folder")
    ap.add_argument("--out", default=None, help="where to build the upload folder")
    args = ap.parse_args()

    folder = stage(Path(args.out) if args.out else Path(tempfile.mkdtemp()) / "space")
    files = [p for p in folder.rglob("*") if p.is_file()]
    print(f"staged {len(files)} files ({sum(p.stat().st_size for p in files) / 1e6:.1f} MB) in {folder}")
    if args.dry_run:
        return

    from huggingface_hub import HfApi

    api = HfApi(token=os.environ["HF_TOKEN"].strip())
    repo_id = args.space if "/" in args.space else f"{api.whoami()['name']}/{args.space}"
    api.create_repo(repo_id, repo_type="space", space_sdk="docker", private=not args.public, exist_ok=True)
    api.upload_folder(repo_id=repo_id, repo_type="space", folder_path=folder,
                      commit_message=f"Deploy {os.environ.get('GITHUB_SHA', 'local')[:7]} from GitHub",
                      delete_patterns=["*"])  # mirror the repo: remove files deleted on GitHub
    print(f"deployed to https://huggingface.co/spaces/{repo_id}")


if __name__ == "__main__":
    main()
