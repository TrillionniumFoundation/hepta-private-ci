"""Admit the new source closure and unchanged old computational interfaces."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import sw_contract as R


def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')


def pin(raw): return {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()}


def configure(root, source_sha, provider_root):
    root = Path(root).resolve(strict=True)
    old = root / 'dependencies/same_point'
    sys.path.insert(0, str(old / 'source'))
    import eg_sources
    own = eg_sources.inventory(root, source_sha)
    for p in (root / 'source').glob('*.py'):
        loaded = sys.modules.get(p.stem)
        if loaded is not None and Path(loaded.__file__).resolve() != p:
            raise ValueError('New source namespace belongs to another package')
    previous = eg_sources.configure(old, R.SAME_POINT_SOURCE, provider_root, R.PROVIDER_SOURCE)
    # The old provider admits its source, not a new F/R normal. This new
    # experiment has its own root review and environment contract below.
    return {'own': own, 'same_point_and_provider': previous}


def inventory(root, source_sha):
    from eg_sources import inventory as original
    return original(root, source_sha)
