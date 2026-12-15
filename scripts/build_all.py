"""Build one jar per Minecraft version listed in versions/."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GRADLEW = ROOT / ("gradlew.bat" if os.name == "nt" else "gradlew")


def main() -> None:
	for file in sorted((ROOT / "versions").glob("*.properties")):
		print(f"== Minecraft {file.stem}", flush=True)
		result = subprocess.run([str(GRADLEW), "build", f"-Pmc={file.stem}", *sys.argv[1:]], cwd=ROOT)
		if result.returncode != 0:
			raise SystemExit(f"Build failed for Minecraft {file.stem}")


if __name__ == "__main__":
	main()
