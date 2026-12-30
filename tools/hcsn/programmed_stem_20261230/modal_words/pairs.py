"""Post-hoc intermediate language: arbitrary left and right names, optional maybe."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

D = Path(__file__).resolve().parent
sys.path[:0] = [str(D.parent), str(D)]
from assess import Ear, PHRASES, Speaker, summary
from ear import PAIRS, STATES
from check import PINS


def evaluate(root):
    for name, pin in PINS.items():
        assert sha256((D/name).read_bytes()).hexdigest() == pin
    first = sorted(set(x.split()[0] for x in PAIRS))
    last = sorted(set(x.split()[1] for x in PAIRS))
    new = [a+' '+b for a in first for b in last if a+' '+b not in PAIRS]
    voice = Speaker()
    reader = Ear(root, 'phrases')
    try:
        shape = ('[maybe] ('+' | '.join(first)+') ('+' | '.join(last)+')')
        text = ('#JSGF V1.0; grammar test; public <u> = ('+shape+') | '
                +' | '.join(STATES)+';')
        assert reader.ps.ps_set_jsgf_string(reader.d, b'mix', text.encode('ascii')) == 0
        assert reader.ps.ps_set_search(reader.d, b'mix') == 0
        result = []
        overall = sha256()
        for query in PHRASES + tuple(new):
            raw = voice.say(query + ('?' if query == 'what name' else ''))
            overall.update(sha256(raw).digest())
            result.append(reader.listen(np.frombuffer(raw, '<i2', offset=44)))
    finally:
        reader.close()
    old = summary(result[:len(PHRASES)])
    fresh = result[len(PHRASES):]
    misses = [[a,b] for a,b in zip(new,fresh) if a != b]
    return dict(left=first, right=last, choices=2*len(first)*len(last)+len(STATES),
                fixed=old, others=len(new), other_complete=len(new)-len(misses),
                other_no_hypothesis=fresh.count(''), other_errors=misses,
                all_wav_digest=overall.hexdigest())


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    print(json.dumps(evaluate(Path(sys.argv[1]).resolve()), indent=2, sort_keys=True))
