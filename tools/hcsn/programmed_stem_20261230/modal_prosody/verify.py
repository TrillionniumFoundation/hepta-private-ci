"""Use a single frozen revision, without access to other children's test scores."""
from hashlib import sha256
from pathlib import Path
import json
import sys

import numpy as np

D = Path(__file__).resolve().parent
sys.path[:0] = [str(D.parent), str(D)]
from protocol import HELD, STRESS, NEW, Trial, measure, Factory, compare, decision
from modal_words import NAMES_EN, MESSAGES
from modal_words.ear import PAIRS


def run(path):
    data = (D/'DEVELOPMENT.json').read_bytes()
    dev = json.loads(data)
    for file, pin in dev['pins'].items():
        assert sha256((D/file).read_bytes()).hexdigest() == pin
    assert len(set(HELD)) == 129 and set(HELD).isdisjoint(PAIRS)
    parent, child = Trial('parent'), Trial(dev['selected'])
    assert child.head == dev['variants'][dev['selected']]['head']
    protected = [*NAMES_EN, *dict.fromkeys(MESSAGES.values()), 'What name?']
    assert all(parent.say(text) == child.say(text) for text in protected)
    factory = Factory(path)
    report = {}
    try:
        for mode, labels in [('dry',HELD), ('slow',STRESS), ('fast_noise',STRESS)]:
            a, b = [measure(factory, voice, labels, NEW, mode) for voice in (parent,child)]
            diff = {s:compare(labels, a['heard'][s], b['heard'][s]) for s in NEW}
            report[mode] = dict(names=labels, parent=a, child=b, changes=diff)
    finally:
        factory.close()
    result = decision(dev, report)
    restored = child.rollback()
    assert restored.head == parent.head and restored._weights.tobytes() == parent._weights.tobytes()
    for key in PAIRS:
        assert restored.say('Maybe '+key) == parent.say('Maybe '+key)
    return dict(development_sha256=sha256(data).hexdigest(), selected=dev['selected'],
                decision=result, conditions=report, unchanged_non_marker=len(protected),
                decoder_starts=factory.calls, restored_parent=True)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    print(json.dumps(run(sys.argv[1]), sort_keys=True, indent=2))
