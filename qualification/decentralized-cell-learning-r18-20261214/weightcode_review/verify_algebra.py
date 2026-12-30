"""Exact scalar checks and grammar counting only; no model/NumPy imports."""
import argparse
import ast
from fractions import Fraction as F
import hashlib
from itertools import product
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
GRAMMAR_U = ['walk', 'look', 'run', 'jump']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_inputs():
    freeze = json.loads((HERE / 'SOURCE_MANIFEST.json').read_bytes())
    for name, want in freeze['files'].items():
        raw = (HERE / name).read_bytes()
        require(len(raw) == want['bytes'] and sha(raw) == want['sha256'], 'source '+name)
    output = {}
    for name, want in json.loads((HERE / 'INPUTS.json').read_bytes())['files'].items():
        raw = (HERE.parent / name).read_bytes()
        require(len(raw) == want['bytes'] and sha(raw) == want['sha256'], 'input '+name)
        output[name] = raw
    return output


def _commands():
    vs = []
    for d in GRAMMAR_U + ['turn']:
        for dirn in ['left', 'right']:
            vs += [d + ' opposite ' + dirn, d + ' around ' + dirn, d + ' ' + dirn]
    vs += GRAMMAR_U
    ss = []
    for v in vs:
        ss += [v, v + ' twice', v + ' thrice']
    cs = list(ss)
    for a in ss:
        for b in ss:
            cs.append(a + ' and ' + b)
            cs.append(a + ' after ' + b)
    return cs


def first_max(values):
    return min(i for i, value in enumerate(values) if value == max(values))


def row_rule(values, j, replacement):
    other = [i for i in range(len(values)) if i != j]
    best = min(other, key=lambda i: (-values[i], i))
    return j if replacement > values[best] or (replacement == values[best] and j < best) else best


def relu(t):
    return max(F(0), t)


def r(t):
    return relu(t-1) - F(3, 2)*relu(t-F(4, 3)) + F(1, 2)*relu(t-2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    inputs = read_inputs()
    upstream = ast.parse(inputs['r18_weightcode/upstream_review/centroid_meanrow_floor.py'])
    own = ast.parse(Path(__file__).read_text())
    function = lambda tree: next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == '_commands')
    require(ast.dump(function(upstream), include_attributes=False)
            == ast.dump(function(own), include_attributes=False), 'grammar AST differs')
    u = next(n for n in upstream.body if isinstance(n, ast.Assign)
             and any(isinstance(t, ast.Name) and t.id == 'GRAMMAR_U' for t in n.targets))
    require(ast.literal_eval(u.value) == GRAMMAR_U, 'primitive vocabulary differs')
    counts, ties, old_j = {}, 0, 0
    for k in range(2, 6):
        count = 0
        for values in product((-1, 0, 1), repeat=k):
            for j in range(k):
                for replacement in (-1, 0, 1):
                    changed = list(values)
                    changed[j] = replacement
                    require(row_rule(values, j, replacement) == first_max(changed), 'argmax formula')
                    count += 1
                    ties += int(replacement == max(values[c] for c in range(k) if c != j))
                    old_j += int(first_max(values) == j)
        counts[str(k)] = count
    require(sum(counts.values()) == 4914, 'argmax coverage count')

    first = [F(2), F(1), F(0), F(-4), F(-4), F(-4), F(-4)]
    second = [F(1), F(1), F(1), F(-4), F(-4), F(-4), F(11, 10)]
    floor = max(first)-sum(first[:3])/3
    bump = F(9, 10)*floor
    changed = []
    for values in (first, second):
        after = list(values)
        after[3] = sum(values[:3])/3+bump
        changed.append(dict(before=first_max(values), after=first_max(after), jump_score=str(after[3])))
    require(floor == 1 and bump == F(9, 10), 'subset floor arithmetic')
    require(changed[0]['before'] == changed[0]['after'] == 0
            and changed[1]['before'] == 6 and changed[1]['after'] == 3, 'subset floor counterexample')

    t, p, j = [F(0), F(0), F(0), F(-4), F(1), F(-4), F(-4)], list(first), 3
    a = max(t[c] for c in range(7) if c != j)-sum(t[:3])/3
    b = p[0]-sum(p[:3])/3
    t[j], p[j] = sum(t[:3])/3+1, sum(p[:3])/3+1
    require(a == b == 1 and first_max(t) == j and first_max(p) == 0, 'tie-only feasible endpoint')
    relu_values = {str(x):str(r(x)) for x in (F(0), F(1), F(3), F(4, 3), F(2))}
    require(all(r(x) == 0 for x in (F(0), F(1), F(3), F(2)))
            and r(F(4, 3)) == F(1, 3), 'ReLU counterexample')

    commands = _commands()
    jump_free = [c for c in commands if 'jump' not in c.split()]
    jump_composed = [c for c in commands if 'jump' in c.split() and c != 'jump']
    probes = jump_composed[::8]
    primitive, reference = GRAMMAR_U[:3], []
    for c in probes:
        words = c.split()
        absent = [q for q in primitive if q not in words]
        require(bool(absent), 'missing absent primitive')
        chosen = absent[0]
        reference.append(' '.join(chosen if word == 'jump' else word for word in words))
    v, vf = 6*(len(GRAMMAR_U)+1)+len(GRAMMAR_U), 6*len(GRAMMAR_U)+len(GRAMMAR_U)-1
    s, sf = 3*v, 3*vf
    require(v == 34 and s == 102 and vf == 27 and sf == 81, 'grammar productions')
    require(len(commands) == len(set(commands)) == s+2*s*s == 20910, 'full grammar count')
    require(len(jump_free) == sf+2*sf*sf == 13203
            and len(jump_composed) == 7706 and len(probes) == 964, 'filtered grammar counts')
    free_set = set(jump_free)
    require(all('jump' not in c.split() and c in free_set for c in reference), 'reference grammar')
    require(max(len(c.split()) for c in commands) == 9, 'maximum command length')
    private = json.loads(inputs['r18_weightcode/upstream_review/private.json'])
    layout = json.loads(inputs['r18_weightcode/upstream_review/model_spec.json'])
    run = json.loads(inputs['r18_weightcode/upstream_review/run.json'])
    require(layout['classes'] == ['I_WALK','I_LOOK','I_RUN','I_JUMP','I_TURN_LEFT','I_TURN_RIGHT','END'],
            'actual class order')
    require(layout['input']['shape'] == [59] and layout['input']['vocab_size'] == 17, 'input layout')
    embeddings = [l for l in layout['layers'] if l['op'] == 'embedding']
    heads = [l for l in layout['layers'] if l['op'] == 'linear']
    attentions = [l for l in layout['layers'] if l['op'] == 'attention']
    require(embeddings[0]['shape_w'] == [17, 128] and heads[-1]['shape_w'] == [7, 128]
            and len(attentions) == 4, 'static architecture')
    require(all('bidirectional' in l['mask'] for l in attentions), 'attention mask')
    require(private['n_replay'] == 64 and run['queries_used'] == 3, 'author metadata counts')
    ceil = lambda x, y: (x+y-1)//y
    grammar_calls = ceil(len(jump_free), 2048)
    grammar_chunks = sum(ceil(min(2048, len(jump_free)-s), 512) for s in range(0, len(jump_free), 2048))
    forward_rows = len(jump_free)+2*len(probes)+private['n_replay']
    chunks = grammar_chunks+2*ceil(len(probes), 512)+ceil(private['n_replay'], 512)
    require(forward_rows == 15195 and chunks == 31 and grammar_calls+3 == 10, 'conditional logical cost')
    result = dict(
        schema='hepta.r18.weightcode-theory-exact-checks.v1', passed=True,
        source_files_checked=len(inputs), grammar_AST_matches_pinned_function=True,
        argmax=dict(cases_by_K=counts, total=sum(counts.values()), new_J_ties=ties, old_winner_J_cases=old_j),
        subset_counterexample=dict(m_floor=str(floor), b=str(bump), positions=changed),
        strict_interval_endpoint_counterexample=dict(A='1', B='1', bias='1', tie_feasible=True, strict_interval_empty=True),
        relu_counterexample=relu_values,
        grammar=dict(V=v, S=s, C=len(commands), jump_free_V=vf, jump_free_S=sf,
                     jump_free_C=len(jump_free), jump_composed=len(jump_composed), selected_probes=len(probes),
                     reference_rows=len(reference), distinct_reference_commands=len(set(reference)), max_words=9),
        conditional_source_cost=dict(assumed_experience_old_rows=64, program_forward_calls=10,
            logical_rows=forward_rows, internal_forward_chunks=chunks, metadata_external_queries=3,
            actual_model_execution_observed=False),
        model_or_numpy_imported=False, checkpoint_loaded=False, model_forward_executed=False,
        provider_requested=False, new_empirical_samples=0, paper_reproduction_success_inferred=False,
        scope='All-input implications are in REVIEW; exact checks cover only these scalar/grammar cases.')
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps(result, sort_keys=True))


if __name__ == '__main__':
    main()
