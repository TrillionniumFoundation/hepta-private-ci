"""Maintainer-only regeneration of the public synthetic readout targets."""
import json
from pathlib import Path
from hashlib import sha256

def main(archive, source, pin):
    data = Path(archive).read_bytes()
    raw = Path(source).read_bytes()
    samples = json.loads(raw)
    frames = samples["control"]
    if frames != samples["resumed"] or len(frames) != 4:
        raise ValueError("synthetic control")
    print(json.dumps(dict(size=len(data), expected_sha256=sha256(data).hexdigest(),
        pin=Path(pin).read_bytes().hex(),frame_sha256=[f["checkpoint"] for f in frames],
        frames=frames, sample_sha256=sha256(raw).hexdigest()), indent=2, sort_keys=True))

if __name__ == "__main__":
    import sys
    main(*sys.argv[1:])
