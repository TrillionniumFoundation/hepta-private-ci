"""In-memory physical and host paths. Does not require external ASR resources."""
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

D = Path(__file__).resolve().parent
sys.path[:0] = [str(D.parent), str(D)]
from modal_words import Speaker, scores, read, text_units, NAMES_EN, MESSAGES, wav
from modal_words.tract import speech, Q
from build import targets, compile_head, WORDS, direct

PINS = {
    '__init__.py':'89cf2ee9ee9135c21ea3952c03a4558993242365122ea69f63761e50953153dc',
    'tract.py':'298c89ae7acd411ea74070eaee9c47a95e929e167fa87df4be2d99ca057627ce',
    'HEAD.json':'a88565554793cf406a998460c37515a3124b69dff8bcfd0d2cea5bd337cd310c',
    'build.py':'aef99d0794b7c6fb94bad686e27f346bc472f655b557038d44ae5423c2d342dd',
    'ear.py':'e191f85aa49bd57e5c80fb2bbc33c60147351fce85bbc9c34bb51e73b681fb21',
    '../modal_voice/source.py':'7c170c5a064a555f3e5da0fa4ad513fdf82eba51625c68d986bf94b22ed891cd',
}


def integer(a, b, t):
    return (a*(Q-t)+b*t)//Q


def rejected(fn, sample):
    try:
        fn(sample)
    except ValueError:
        return 1
    raise AssertionError('unexpected accept')


def compare(voice):
    names = list(NAMES_EN)
    utterances = names + ['Maybe '+x+'.' for x in names]
    utterances += list(dict.fromkeys(MESSAGES.values())) + ['What name?']
    # Unregistered compositions of existing words use the plain speech API only.
    other = ['Pine Crown', 'Mira City', 'Silver Lake', 'Amber Recorder',
             'Cedar Harbor', 'Opal Mark', 'Lark Union', 'Lumen Port']
    ledger = []
    calls = 0
    for text in utterances + other:
        units, ask = text_units(text)
        direct_plan = tuple(map(direct, units))
        assert voice._plan(text) == (direct_plan, ask)
        raw = voice.say(text)
        pcm, n = speech(direct_plan, ask, integer)
        assert wav(pcm) == raw
        assert np.isfinite(pcm).all() and np.max(np.abs(pcm.astype(int))) == 26900
        assert pcm[0] == pcm[-1] == 0
        calls += n
        ledger.append([text, len(pcm), sha256(raw).hexdigest()])
    return dict(exact_direct_pcm=len(ledger), unseen_pair_compositions=len(other),
                hia_calls_per_pass=calls, samples_and_wav_sha256=ledger)


def edit(voice):
    original = targets()
    weights = compile_head(original)
    assert weights.tobytes() == voice._weights.tobytes()
    table = original.transpose(2, 1, 0)
    baseline = scores(weights, range(128))
    assert np.min(baseline * table) > .94
    reset = scores(weights, range(128), reset=True)
    j, k = map(WORDS.index, ('crown','mark'))
    next_table = original.copy()
    next_table[:, :, j] = original[:, :, k]
    child = compile_head(next_table)
    assert np.flatnonzero(np.any(child != weights, axis=(0,1))).tolist() == [j]
    assert np.min(scores(child, range(128)) * next_table.transpose(2,1,0)) > .94
    moved = kept = 0
    for label in [*NAMES_EN, 'Pine Crown', 'Cedar Crown', 'Maybe Amber Crown.']:
        keys, question = text_units(label)
        plans = read(scores(child, [WORDS.index(s) for s in keys]))
        changed = wav(speech(plans, question, voice._lerp)[0])
        assert changed == voice.say(label.replace('Crown','Mark'))
        assert (changed != voice.say(label)) == ('Crown' in label)
        moved += 'Crown' in label
        kept += 'Crown' not in label
    changed_count = int((weights != child).sum())
    child[:, :, j] = weights[:, :, j]
    assert child.tobytes() == weights.tobytes()
    return dict(output_f32_bytes=weights.nbytes, packed_table_bytes=original.size//8,
                checked_bits=original.size, reset_wrong=int((reset*table <= 0).sum()),
                edit_changed_f32=changed_count, edited_outputs=moved, retained=kept,
                other_changed_bits=0, rollback_exact=True)


def interface(voice):
    base = dict(authority='DENY_ALL', external_actions=0)
    inputs = [dict(status='hypothesis', answer=x, **base) for x in NAMES_EN]
    inputs += [dict(status=k, answer=None, **base) for k in MESSAGES]
    for r in inputs:
        a = voice.from_answer(r)
        b = voice.from_answer(r, payload=True)
        raw = base64.b64decode(b.pop('base64'), validate=True)
        assert a == b and voice.say(a['spoken']) == raw
        assert a['digest'] == sha256(raw).hexdigest()
        assert a['spoken'] == (MESSAGES[r['status']] if r['answer'] is None else
                               'Maybe '+r['answer']+'.')
    changed = [dict(status='conflict'), dict(authority='ALLOW'), dict(external_actions=1),
               dict(external_actions=False), dict(status='ok'), dict(answer='Please repeat'),
               dict(answer=None), dict(answer='Pine Crown'), dict(answer='青贝')]
    bad = sum(rejected(voice.from_answer, inputs[0] | x) for x in changed)
    bad += sum(rejected(voice.say, s) for s in
               ('', ' Mira', 'Mira ', 'Mira  Lake', 'Mira\nLake', 'Hello', 'Mira '*6, None))
    return dict(accepted_records=len(inputs), invalid_rejected=bad)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    for name, pin in PINS.items():
        assert sha256((D/name).read_bytes()).hexdigest() == pin
    speaker = Speaker()
    print(json.dumps(dict(head=speaker.head, vocabulary=len(WORDS), signal=compare(speaker),
                          edit=edit(speaker), interface=interface(speaker)), sort_keys=True, indent=2))
