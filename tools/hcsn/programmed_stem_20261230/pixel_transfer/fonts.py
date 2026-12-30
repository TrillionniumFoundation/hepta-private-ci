"""Known, fixed system and package resources only. Never enumerate fonts."""
from pathlib import Path
import hashlib
import importlib.util

SYSTEM=Path("/usr/share/fonts/truetype")


def bundled(package,relative):
    origin=Path(importlib.util.find_spec(package).origin).resolve()
    return origin.parent/relative


def sources():
    return [
        SYSTEM/"dejavu/DejaVuSans.ttf",
        SYSTEM/"dejavu/DejaVuSans-Oblique.ttf",
        SYSTEM/"liberation/LiberationSans-Regular.ttf",
        SYSTEM/"liberation/LiberationSerif-Italic.ttf",
        SYSTEM/"liberation/LiberationMono-Bold.ttf",
        SYSTEM/"noto/NotoSans-Regular.ttf",
        SYSTEM/"noto/NotoSerif-Regular.ttf",
        bundled("reportlab","fonts/Vera.ttf"),
        bundled("matplotlib","mpl-data/fonts/ttf/STIXGeneral.ttf"),
        bundled("matplotlib","mpl-data/fonts/ttf/cmr10.ttf"),
    ]


def read():
    for p in sources():
        path=p.resolve(strict=True)
        if not str(path).startswith(("/usr/","/opt/")):
            raise ValueError("Only fixed system resources are supported")
        yield p.name,path.read_bytes()


def digests():
    return {name:hashlib.sha256(raw).hexdigest() for name,raw in read()}
