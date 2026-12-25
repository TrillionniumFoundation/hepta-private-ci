"""Recreate conditional heads and archive index. Run once before the R26 sweep."""
from .fit import heads,digest,here
import json
if __name__=='__main__':
    replay=json.loads((here/'REPLAY.json').read_text())
    (here/'ATTRIBUTION.json').write_text(json.dumps(dict(model=digest((here/'CROSSED.npz').read_bytes()),runs=replay['cross'],diagnostics=replay['swaps']),allow_nan=False))
