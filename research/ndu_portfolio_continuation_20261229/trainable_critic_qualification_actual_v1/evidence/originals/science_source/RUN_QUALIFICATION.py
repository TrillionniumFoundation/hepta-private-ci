"""Launch only the frozen, uncached qualification package in this source tree."""

from pathlib import Path
import sys

if __name__ == "__main__":
    source_root = Path(__file__).resolve(strict=True).parent
    for directory in ("science_repo", "qualification_reference"):
        if any((source_root / directory).rglob("*.pyc")):
            raise RuntimeError("BYTECODE_CACHE_NOT_ALLOWED")
    if any(name == "trainable_critic_qualification_v1"
           or name.startswith("trainable_critic_qualification_v1.") for name in sys.modules):
        raise RuntimeError("PRELOADED_QUALIFICATION_PACKAGE")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source_root / "science_repo"))
    from trainable_critic_qualification_v1.qualify import main
    raise SystemExit(main())
