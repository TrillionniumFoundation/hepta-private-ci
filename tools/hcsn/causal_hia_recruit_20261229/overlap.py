"""Post-hoc contamination diagnostics on old selected HIA windows. No model selection."""
from collections import Counter, defaultdict
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

from legacy import HERE, ROWS, need, check_records, crosscheck, read_folder

GROUPS = ('development', 'HeptaBao', 'HeptaKernel')
MASK = {g: sum(1 << i for i, r in enumerate(ROWS) if r['group'] == g) for g in GROUPS}
PUBLISHED = json.loads((HERE / 'PUBLISHED.json').read_bytes())


def check_results(base=None):
    if base is not None:
        def old(module):
            return json.loads((base / ('causal_' + module + '_20261229') / 'RESULTS.json').read_bytes())
        q24, q48 = old('role_state'), old('role_precision')
        out = []
        for g in GROUPS:
            for a, b in zip(q24['groups'][g]['files'], q48['groups'][g]['files'], strict=True):
                need(b['index'] == len(out) and a['windows'] == b['windows'], 'index')
                out.append([a['blob'], a['windows'], a['whole'][1] - a['whole'][0],
                            b['reset_fade']['whole']['q48'] - b['warm_fade']['whole']['q48']])
        need(out == PUBLISHED, 'published data')
    for p, r in zip(PUBLISHED, ROWS, strict=True):
        need(p[:2] == [r['blob'], len(r['offsets'])], 'record')
    need(sum(p[2] > 1e-10 for p in PUBLISHED) == sum(p[3] > 1e-10 for p in PUBLISHED) == 48, 'wins')


def gains(indices):
    out = dict(files=len(indices))
    for key, col in [('q24', 2), ('q48', 3)]:
        values = [PUBLISHED[i][col] for i in indices]
        out[key] = dict(wins=sum(x > 1e-10 for x in values), losses=sum(x < -1e-10 for x in values),
                        mean=math.fsum(values)/len(values) if values else None)
    return out


def cohorts():
    for name, gset in [('all', GROUPS), ('transfer', GROUPS[1:])] + [(g, (g,)) for g in GROUPS]:
        yield name, [i for i, r in enumerate(ROWS) if r['group'] in gset]


def norm(x):
    return re.sub(rb'\s+', b' ', re.sub(rb'[0-9]+', b'#', x))


def digest(x):
    return hashlib.sha256(x).digest()


def repeated(corpus, cut):
    """Whole selected blocks, or just 320-byte predicted portions. Symmetric duplicate mask."""
    owners = defaultdict(list)
    for i, blocks in enumerate(corpus):
        for j, block in enumerate(blocks):
            x = block[cut:]
            for lab, data in [('raw', x), ('normalized', norm(x))]:
                owners[lab, digest(data)].append((i, j))
    flags = defaultdict(set)
    for (lab, _), pairs in owners.items():
        if len(pairs) < 2:
            continue
        for i, j in pairs:
            if j < len(corpus[i])//2:
                continue
            for h, k in pairs:
                if (h, k) == (i, j):
                    continue
                kind = 'pilot' if k < len(corpus[h])//2 else 'other_scored'
                origin = ('other_project' if ROWS[h]['group'] != ROWS[i]['group'] else
                          'other_file' if i != h else 'earlier' if k < j else 'later')
                for key in (lab, 'either', lab + '_' + kind, lab + '_' + origin):
                    flags[key].add((i, j))
    result = {}
    for g, ids in cohorts():
        n = {i: (len(corpus[i])+1)//2 for i in ids}
        marked = Counter(i for i, _ in flags['either'] if i in ids)
        kept = {i: n[i]-marked[i] for i in ids}
        result[g] = dict(scored=sum(n.values()), kept=sum(kept.values()), min_kept=min(kept.values()),
            files_under_four=sum(v < 4 for v in kept.values()),
            unmarked_files=gains([i for i in ids if not marked[i]]),
            marked={key: sum(i in ids for i, _ in flags[key]) for key in
                    ['either'] + [a + b for a in ('raw', 'normalized')
                                  for b in ('', '_pilot', '_other_scored', '_other_project',
                                            '_other_file', '_earlier', '_later')]})
    return result


def coverage(bits, sid, width):
    """Each set bit is the start of a match wholly inside the 320-byte scored suffix."""
    mask = ((1 << width)-1) << sid
    return bits | mask


def subblocks(corpus, width):
    # Unhashed byte keys are compared by value. A file contributes a single bit to each key.
    index = {}
    for i, blocks in enumerate(corpus):
        for block in blocks:
            for k in range(386-width):
                word = block[k:k+width]
                index[word] = index.get(word, 0) | (1 << i)
    cats = ('own_pilot', 'own_prior_score', 'own_earlier', 'own_future', 'other_file_same_project',
            'other_project', 'development_elsewhere', 'external_file', 'any_other_window')
    rows = []
    edges = set()
    for i, blocks in enumerate(corpus):
        group = ROWS[i]['group']
        record = {cat: Counter() for cat in cats}
        first = {}
        last = {}
        for j, block in enumerate(blocks):
            for k in range(386-width):
                word = block[k:k+width]
                first.setdefault(word, j)
                last[word] = j
        pilot = len(blocks)//2
        past_scored = set()
        for j, block in enumerate(blocks):
            if j < pilot:
                continue
            matched = {cat: 0 for cat in cats}
            peers = 0
            for offset in range(321-width):
                word = block[65+offset:65+offset+width]
                others = index[word] & ~(1 << i)
                peers |= others
                flags = (first[word] < pilot, word in past_scored, first[word] < j, last[word] > j,
                         others & MASK[group], others & ~MASK[group], others & MASK['development'],
                         others, others or first[word] < j or last[word] > j)
                for cat, flag in zip(cats, flags, strict=True):
                    if flag:
                        matched[cat] = coverage(matched[cat], offset, width)
            for z in range(len(corpus)):
                if peers & (1 << z):
                    edges.add(tuple(sorted((i, z))))
            for cat, value in matched.items():
                if value:
                    record[cat].update(windows=1, byte_union=value.bit_count(),
                                       initial=(value & ((1 << 64)-1)).bit_count(), tail=(value >> 256).bit_count())
            past_scored.update(block[k:k+width] for k in range(386-width))
        rows.append(record)
    result = {}
    for g, ids in cohorts():
        n = sum((len(corpus[i])+1)//2 for i in ids)
        inside = [(i, j) for i, j in edges if i in ids and j in ids]
        components = [{k} for k in ids]
        for i, j in sorted(inside):
            a = next(x for x in components if i in x)
            b = next(x for x in components if j in x)
            if a != b:
                a.update(b)
                components.remove(b)
        data = dict(scored_windows=n, scored_bytes=n*320, within_graph_edges=len(inside),
                    component_sizes=sorted(map(len, components), reverse=True))
        for cat in cats:
            total = sum((rows[i][cat] for i in ids), Counter())
            data[cat] = {k: total[k] for k in ('windows', 'byte_union', 'initial', 'tail')}
            data[cat]['files'] = sum(bool(rows[i][cat]) for i in ids)
            if cat in ('own_earlier', 'external_file', 'any_other_window'):
                data[cat]['no_match_files'] = gains([i for i in ids if not rows[i][cat]])
        result[g] = data
    return result


def audit(corpus):
    check_records()
    check_results()
    for b, r in zip(corpus, ROWS, strict=True):
        need(len(b) == len(r['offsets']) and all(len(x) == 385 for x in b), 'window sizes')
    identity = hashlib.sha256()
    for doc, r in zip(corpus, ROWS, strict=True):
        identity.update(bytes.fromhex(r['blob']))
        for offset, block in zip(r['offsets'], doc, strict=True):
            identity.update(offset.to_bytes(8, 'big') + digest(block))
    return dict(scope='old windows only, no new scores or new project bodies', windows=1413, evaluated=708,
                order_digest=identity.hexdigest(), old_results={g: gains(ids) for g, ids in cohorts()},
                complete=repeated(corpus, 0), suffix_only=repeated(corpus, 65),
                exact_substrings={str(k): subblocks(corpus, k) for k in (32, 64, 128)})


def encode(data):
    return json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + '\n'


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw', type=Path, help='directory of 51 earlier <git-blob>.hepta files')
    parser.add_argument('--base', type=Path, help='optional tools/hcsn revision for ledger cross-check')
    args = parser.parse_args()
    if args.base:
        crosscheck(args.base)
        check_results(args.base)
    print(encode(audit(read_folder(args.raw))), end='')
