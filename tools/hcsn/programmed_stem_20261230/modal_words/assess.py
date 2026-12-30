"""Score a fixed inventory under two shared decoding grammars. No fitting."""
import json
from pathlib import Path
import sys

import numpy as np

D = Path(__file__).resolve().parent
sys.path[:0] = [str(D.parent), str(D)]
from ear import Ear, PHRASES, WORDS, COMMIT
from modal_words import Speaker, NAMES_EN, MESSAGES
from modal_words.tract import speech


def distance(s, t):
    front = list(range(len(t)+1))
    for i, a in enumerate(s, 1):
        row = [i]
        for j, b in enumerate(t, 1):
            row.append(min(row[-1]+1, front[j]+1, front[j-1]+(a != b)))
        front = row
    return front[-1]


def summary(predictions):
    assert len(predictions) == len(PHRASES)
    bits = [int(a == b) for a,b in zip(PHRASES, predictions)]
    return dict(exact=sum(bits), plain=sum(bits[:14]), marked=sum(bits[14:28]),
                messages=sum(bits[28:]), no_hypothesis=predictions.count(''),
                word_edits=sum(distance(a.split(), b.split()) for a,b in zip(PHRASES, predictions)),
                heard=predictions)


def clips(speaker):
    spoken = list(NAMES_EN) + ['Maybe '+x for x in NAMES_EN]
    spoken += list(dict.fromkeys(MESSAGES.values())) + ['What name?']
    assert tuple(x.rstrip('?.').lower() for x in spoken) == PHRASES
    groups = {name:[] for name in ('main', 'flat', 'step', 'slower', 'reverse')}
    for text in spoken:
        words, question = speaker._plan(text)
        original = np.frombuffer(speaker.say(text), '<i2', offset=44)
        groups['main'].append(original)
        groups['reverse'].append(original[::-1].copy())
        for name, kw in [('flat', dict(stress=False)), ('step', dict(smooth=False)),
                         ('slower', dict(rate=.86))]:
            groups[name].append(speech(words, question, speaker._lerp, **kw)[0])
    return groups


def run(folder):
    voice = Speaker()
    groups = clips(voice)
    out = dict(order=PHRASES, reference_words=sum(len(p.split()) for p in PHRASES),
               grammar_vocabulary=len(WORDS), acoustic_commit=COMMIT,
               voice_head=voice.head, human_listeners=0)
    for scope in ('phrases', 'words'):
        decoder = Ear(folder, scope)
        try:
            result = {k:summary([decoder.listen(v) for v in waves])
                      for k, waves in groups.items()}
            second = [decoder.listen(w) for w in reversed(groups['main'])][::-1]
            result['reverse_order_disagreements'] = sum(a != b for a,b in zip(
                result['main']['heard'], second))
            result['silent_output'] = decoder.listen(np.zeros(20000, '<i2'))
            out[scope] = result
        finally:
            decoder.close()
    return out


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    print(json.dumps(run(Path(sys.argv[1]).resolve()), sort_keys=True, indent=2))
