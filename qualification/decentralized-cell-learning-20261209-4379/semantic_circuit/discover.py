"""Infer a small discrete sharing graph and expose failures of unwarranted transfer."""

from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
from random import Random
import sys

from slots import concepts, patch_semantics, visible


def partitions(xs):
    if not xs:
        yield ()
        return
    head, tail = xs[0], xs[1:]
    for rest in partitions(tail):
        yield ((head,),) + rest
        for i, group in enumerate(rest):
            yield rest[:i] + ((head,) + group,) + rest[i + 1:]


PARTITIONS = tuple(partitions(tuple(range(6))))
assert len(PARTITIONS) == 203 and len(set(PARTITIONS)) == 203


def compatible(tables, group):
    merged = {}
    for index in group:
        for symbol, value in tables[index].items():
            if symbol in merged and merged[symbol] != value:
                return None
            merged[symbol] = value
    return merged


def infer(tables, alphabets, cardinalities, topology_prior):
    # Finite concept alphabets and primitive-output cardinalities are explicit.
    # Distinct declared output types cannot be pooled. No bijection is assumed.
    groups = {g for p in PARTITIONS for g in p}
    maps = {g: compatible(tables, g) for g in groups
            if len({alphabets[i] for i in g}) == 1}
    weighted = []
    for p in PARTITIONS:
        if topology_prior == 'independent' and len(p) != len(tables):
            continue
        if topology_prior == 'pairs' and any(len(g) != 2 for g in p):
            continue
        if any(maps.get(g) is None for g in p):
            continue
        # Under a shared table of iid uniform primitive outputs, the likelihood
        # is K^(-number of distinct observed keys) per group. Integer scores
        # differ from likelihood by a constant common to all partitions.
        score = 1
        model = [None] * len(tables)
        for group in p:
            k = cardinalities[alphabets[group[0]]]
            redundant = sum(len(tables[i]) for i in group) - len(maps[group])
            score *= k ** redundant
            for i in group:
                model[i] = maps[group]
        weighted.append((score, p, model))
    return weighted


def decision(models, role, symbol, k):
    # Uniform probability on every output if this group has never seen the key.
    # Utility is +1 correct, -1 wrong, 0 abstain. Strict >1/2 avoids tie choices.
    known = Counter()
    unseen = total = 0
    for score, _, maps in models:
        total += score
        if symbol in maps[role]:
            known[maps[role][symbol]] += score
        else:
            unseen += score
    passing = [v for v, weight in known.items() if 2 * (k * weight + unseen) > k * total]
    assert len(passing) <= 1
    return passing[0] if passing else None


def historical(path, evidence):
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == 'f2747bda8f716d4ad374aa83b16dbbefb97dfc6efb93cfc391a3faa6399b77c1'
    old = evidence.read_bytes()
    assert sha256(old).hexdigest() == '35a2826ffb17687bdbefb5521ce3afd3734bb08eccf2b6dfe043ff94fbdc293e'
    previous = json.loads(old)
    splits = json.loads(raw)['splits']
    roles = [('interval', 0), ('interval', 1), ('unique', 0), ('unique', 1), ('counts', 0), ('missing', 0)]
    types = ['operator', 'operator', 'boolean', 'boolean', 'count-select', 'missing-select']
    sizes = {'operator': 2, 'boolean': 2, 'count-select': 4, 'missing-select': 4}
    tables = [dict() for _ in roles]
    for row, teacher in zip(splits['router_fit'], previous['fit_records'], strict=True):
        assert row['observation_digest'] == teacher['observation']
        assert len(teacher['passing']) == 1
        contract, candidates = visible(row['original_encoding_cost']['observation'])
        kind, symbols = concepts(contract)
        fields = patch_semantics(kind, candidates[teacher['passing'][0]])
        for j, (symbol, value) in enumerate(zip(symbols, fields, strict=True)):
            t = tables[roles.index((kind, j))]
            assert t.setdefault(symbol, value) == value
    models = infer(tables, types, sizes, 'all')
    predictions = []
    for row in splits['router_select']:
        contract, actions = visible(row['original_encoding_cost']['observation'])
        kind, symbols = concepts(contract)
        guess = []
        for j, symbol in enumerate(symbols):
            role = roles.index((kind, j))
            guess.append(decision(models, role, symbol, sizes[types[role]]))
        options = [a for a, code in actions.items() if patch_semantics(kind, code) == tuple(guess)]
        predictions.append(options[0] if len(options) == 1 else None)
    # A historical alignment check only, after model choices; no fresh grading.
    prior_choices = [r['choice'] for r in previous['results']['shared']['rows']]
    same = [a == b for a, b in zip(predictions, prior_choices, strict=True)]
    return {'roles': roles, 'typed_partition_count': len(models),
            'posterior_mass_integer_denominator': sum(m[0] for m in models),
            'partitions': [{'numerator': weight, 'groups': groups} for weight, groups, _ in models],
            'choices': predictions, 'match_previous_shared_choices': same,
            'additional_historical_public_grades': 0, 'exposed_select_used_in_design': True}


def synthetic(seed, world, density):
    # Independent fixed seeds per condition and replication; one trajectory per
    # world is evaluated exhaustively over all its unobserved role/symbol pairs.
    rng = Random(seed)
    roles = list(range(6))
    rng.shuffle(roles)
    hidden = [None] * 6
    true_groups = []
    for i in range(0, 6, 2 if world == 'paired' else 1):
        group = roles[i:i + (2 if world == 'paired' else 1)]
        table = [rng.randrange(4) for _ in range(6)]
        true_groups.append(group)
        for role in group:
            hidden[role] = table
    training = []
    for role in range(6):
        seen = rng.sample(range(6), density)
        training.append({key: hidden[role][key] for key in sorted(seen)})
    queries = [(i, x) for i in range(6) for x in range(6) if x not in training[i]]
    output = {}
    for prior in ['independent', 'all', 'pairs']:
        models = infer(training, [0] * 6, {0: 4}, prior)
        correct = wrong = abstain = 0
        for i, x in queries:
            answer = decision(models, i, x, 4)
            if answer is None:
                abstain += 1
            elif answer == hidden[i][x]:
                correct += 1
            else:
                wrong += 1
        true_links = {tuple(sorted(p)) for g in true_groups for p in combinations(g, 2)}
        links = set()
        posterior_mass = sum(m[0] for m in models)
        for a, b in combinations(range(6), 2):
            together = sum(weight for weight, p, _ in models if any(a in g and b in g for g in p))
            if 2 * together > posterior_mass:
                links.add((a, b))
        output[prior] = [correct, wrong, abstain, correct - wrong, int(not models),
                         len(true_links & links), len(links - true_links), len(true_links - links)]
        assert correct + wrong + abstain == len(queries)
    return output


def main(path, evidence):
    result = {'schema': 'hepta.discrete-sharing-discovery.v1', 'historical': historical(path, evidence),
              'columns': ['correct', 'wrong', 'abstain', 'net', 'inconsistent_worlds',
                          'true_links', 'false_links', 'missed_links'], 'synthetic': [],
              'new_user_tasks': 0, 'new_model_calls': 0, 'new_semantic_entry_sources': 0}
    for wi, world in enumerate(['paired', 'independent']):
        for density in [1, 2, 3, 4, 5]:
            base = 437900000 + wi * 100000 + density * 1000
            runs = [synthetic(base + r, world, density) for r in range(64)]
            summary = {}
            for prior in ['independent', 'all', 'pairs']:
                summary[prior] = [sum(v) for v in zip(*(r[prior] for r in runs), strict=True)]
            result['synthetic'].append({'world': world, 'seed_start': base, 'observed_per_role': density,
                                        'replications': 64, 'queries': 64 * 6 * (6 - density),
                                        'totals': summary, 'replicate_outcomes': runs})
    print(json.dumps(result, ensure_ascii=False, separators=(',', ':')))


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
