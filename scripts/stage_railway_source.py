"""Copy only deployable Part 6 files onto a native Linux filesystem for Railway."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile


def stage_source(destination: Path | None = None) -> dict:
    source = Path(__file__).resolve().parents[1] / "06-lab-complete"
    if destination is None:
        destination = Path(tempfile.mkdtemp(prefix="day14-railway-", dir="/tmp"))
    else:
        destination.mkdir(parents=True, exist_ok=False)
    files = [Path(name) for name in (
        "Dockerfile", ".dockerignore", ".env.example", "railway.toml", "render.yaml", "requirements.txt",
    )]
    files += [path.relative_to(source) for folder in ("app", "utils")
              for path in sorted((source / folder).rglob("*.py"))]
    checksums = {}
    for relative in files:
        data = (source / relative).read_bytes()
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        target.chmod(0o644)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        assert digest == hashlib.sha256(data).hexdigest()
        checksums[str(relative)] = digest
    return {"staging_directory": str(destination), "file_count": len(files), "sha256": checksums}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="New destination directory; default: a new directory in /tmp")
    parser.add_argument("--manifest", type=Path, help="Optional JSON manifest output")
    args = parser.parse_args()
    try:
        result = stage_source(args.out)
    except FileExistsError:
        parser.error("The destination already exists; use a new directory")
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(result["staging_directory"])


if __name__ == "__main__":
    main()
