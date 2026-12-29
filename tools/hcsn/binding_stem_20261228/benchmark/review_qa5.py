"""Post-freeze aggregate consistency check for QA5. No text or row IDs emitted.

Evaluate each declared transfer support against the query arguments. Separately
check whether a later event in the same prefix binds the same arguments to a
different response. No prediction changes, rescoring, filtering or refitting.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
from symbolic_bind import Ledger


def compare(base, predictions, renamed=False):
    meta = json.loads((base/'manifest.json').read_bytes())
    def load(name):
        data = (base/name).read_bytes()
        if sha256(data).hexdigest() != meta['output_sha256'][name]:
            raise ValueError('digest mismatch')
        return json.loads(data)
    prefix = 'renamed_' if renamed else ''
    episodes = load(prefix+'stories.json')
    gold = load(prefix+'gold.json')
    index = load('provenance.json')
    pred = json.loads(predictions.read_bytes())
    if len(pred) != len(index) or len(index) != len(gold):
        raise ValueError('row count mismatch')
    meta = Counter()
    by_form = {}
    for got, answer, (task, story, turn, _, refs, *_) in zip(pred, gold, index, strict=True):
        if task != 5:
            continue
        events = episodes[story]
        question = events[turn-1]
        # Each fresh ledger sees exactly one fact. A nonempty response proves
        # that the isolated statement binds the arguments in this query.
        candidates = {}
        for line, event in enumerate(events[:turn-1], 1):
            if event.endswith('?'):
                continue
            one = Ledger()
            one.update(event)
            value = one.query(question)
            if value:
                candidates[line] = value
        target = answer.casefold()
        observed = (got or '').casefold().strip()
        support_ok = any(candidates.get(line) == target for line in refs)
        newest = max(candidates, default=0)
        latest = candidates.get(newest)
        repeated = len(set(candidates.values())) > 1
        after_support = newest > max(refs)
        form = 'item' if question.casefold().startswith('what ') else 'person'
        out = by_form.setdefault(form,Counter())
        for counter in (meta, out):
            counter['n'] += 1
            counter['support_yields_gold'] += int(support_ok)
            counter['multiple_distinct_responses_in_prefix'] += int(repeated)
            counter['more_recent_match_than_support'] += int(after_support)
            counter['newest_match_is_gold'] += int(latest == target)
            counter['prediction_matches_newest'] += int(observed == latest)
            counter['prediction_matches_gold'] += int(observed == target)
            counter['error_where_support_is_older_and_later_response_differs'] += int(
                observed != target and support_ok and after_support and latest != target and observed == latest)
            counter['other_errors'] += int(observed != target and not (
                support_ok and after_support and latest != target and observed == latest))
    return dict(overall=meta, by_response=by_form)


if __name__ == '__main__':
    directory = Path(__file__).resolve().parent
    args = list(map(Path, sys.argv[1:])) if sys.argv[1:] else [directory/'controls'/f'full_{name}.json' for name in ('original','renamed')]
    a, b = args
    result = dict(scope='Post hoc, descriptive, no prediction or label changes.',
        script_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
        original=compare(directory/'prepared', a),
        renamed=compare(directory/'prepared', b, True))
    print(json.dumps(result, indent=2))
