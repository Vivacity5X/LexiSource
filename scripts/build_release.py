"""Stage a versioned, source-complete LexiSource release without local state."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import tomllib
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RELEASE_ITEMS = (
    ".python-version",
    ".gitignore",
    "pyproject.toml",
    "uv.lock",
    "README.md",
    "CHANGELOG.md",
    "install.ps1",
    ".env.example",
    "app",
    "corpus",
    "docs",
    "scripts",
    "tests",
)
IGNORE_PATTERNS = shutil.ignore_patterns(
    ".env",
    ".venv",
    ".git",
    "__pycache__",
    ".pytest_cache",
    ".ruff_cache",
    ".uv-cache",
    "*.pyc",
    "*.sqlite",
    "*.sqlite3",
    "*.db",
)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source_file:
        for block in iter(lambda: source_file.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _version() -> str:
    with (ROOT / "pyproject.toml").open("rb") as project_file:
        return tomllib.load(project_file)["project"]["version"]


def build(output: Path | None = None) -> Path:
    version = _version()
    release_label = version.replace("rc", "-rc")
    target = (output or ROOT / "dist" / f"LexiSource-{release_label}").resolve()
    dist_root = (ROOT / "dist").resolve()
    if target != dist_root and dist_root not in target.parents:
        raise ValueError("Release output must be inside the project's dist directory")
    if target.exists():
        raise FileExistsError(f"Release output already exists: {target}; choose another version or remove it manually")

    target.mkdir(parents=True)
    for item in RELEASE_ITEMS:
        source = ROOT / item
        if not source.exists():
            raise FileNotFoundError(f"Required release item is missing: {item}")
        destination = target / item
        if source.is_dir():
            shutil.copytree(source, destination, ignore=IGNORE_PATTERNS)
        else:
            shutil.copy2(source, destination)

    files = []
    for path in sorted(target.rglob("*")):
        if path.is_file() and path.name != "release-manifest.json":
            files.append(
                {
                    "path": path.relative_to(target).as_posix(),
                    "size_bytes": path.stat().st_size,
                    "sha256": _sha256(path),
                }
            )
    manifest = {
        "name": "LexiSource",
        "version": version,
        "artifact_kind": "source-bundle-staging-directory",
        "built_at_utc": datetime.now(UTC).isoformat(),
        "includes_corpus": True,
        "includes_local_database": False,
        "includes_environment_secrets": False,
        "file_count": len(files),
        "files": files,
    }
    (target / "release-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        help="Optional new output directory inside dist (the default is dist/LexiSource-<version>)",
    )
    args = parser.parse_args()
    target = build(args.output)
    print(f"Staged LexiSource {_version()} source release: {target.relative_to(ROOT)}")
    print("The folder is ready for the owner to zip after completing the planned manual answer review.")


if __name__ == "__main__":
    main()
