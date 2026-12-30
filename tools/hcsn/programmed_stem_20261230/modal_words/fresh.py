"""After detecting order dependence, allocate one PocketSphinx decoder per clip."""
from hashlib import sha256
import json
from pathlib import Path
import sys

D = Path(__file__).resolve().parent
sys.path[:0] = [str(D.parent), str(D)]
from assess import Ear, PHRASES, clips, summary, Speaker
from check import PINS


def one(root, scope, x):
    decoder = Ear(root, scope)
    try:
        return decoder.listen(x)
    finally:
        decoder.close()


def run(root):
    for name, pin in PINS.items():
        assert sha256((D/name).read_bytes()).hexdigest() == pin
    before = json.loads((D/'ASR.json').read_bytes())
    signals = clips(Speaker())
    result = {}
    for scope in ('phrases', 'words'):
        trial = {}
        for k in ('main', 'step', 'flat'):
            guesses = [one(root, scope, x) for x in signals[k]]
            trial[k] = summary(guesses)
            prior = before[scope][k]['heard']
            trial[k]['differences_from_stream'] = [j for j,(a,b) in enumerate(zip(guesses, prior)) if a != b]
        result[scope] = trial
    return dict(order=PHRASES, scopes=result)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    print(json.dumps(run(Path(sys.argv[1]).resolve()), sort_keys=True, indent=2))
