"""Search old scored windows at ALL byte offsets of the other 50 historical files."""
import argparse
import json
from pathlib import Path
from overlap import HERE, ROWS, check_records, cohorts, encode, gains, norm, need
from legacy import verify, read_folder

KEYS = ['whole_raw', 'whole_normalized', 'suffix_raw', 'suffix_normalized']


def extract(corpus, ids, getter):
    matches = {name: [] for name in KEYS}
    targets = []
    for i, blocks in enumerate(corpus):
        for j in range(len(blocks)//2, len(blocks)):
            x = blocks[j]
            targets.append((i, j, (x, norm(x), x[65:], norm(x[65:]))))
    for h in ids:
        doc = getter(h)
        need(verify(ROWS[h], doc) == corpus[h], 'old windows')
        folded = norm(doc)
        for i, j, targets4 in targets:
            if h == i:
                continue
            for name, query, source in zip(KEYS, targets4, (doc, folded, doc, folded), strict=True):
                p = source.find(query)
                if p >= 0:
                    matches[name].append([i, j, h, p])
    return {name: sorted(items) for name, items in matches.items()}


def summarize(matches):
    check_records()
    out = {}
    rows = dict(matches)
    rows['either_whole'] = matches['whole_raw'] + matches['whole_normalized']
    rows['any_test'] = sum((matches[k] for k in KEYS), [])
    for name, pairs in rows.items():
        out[name] = {}
        for group, ids in cohorts():
            n = {i: (len(ROWS[i]['offsets'])+1)//2 for i in ids}
            selected = {(i, j, h) for i, j, h, _ in pairs if i in ids}
            flags = {(i, j) for i, j, h in selected}
            cross = {(i, j) for i, j, h in selected if ROWS[i]['group'] != ROWS[h]['group']}
            from_dev = {(i, j) for i, j, h in selected if h < 5 <= i}
            peers = {(i, j) for i, j, h in selected if ROWS[i]['group'] == ROWS[h]['group']}
            clean_counts = {i: n[i] - sum(k == i for k, j in flags) for i in ids}
            out[name][group] = dict(scored=sum(n.values()), windows=len(flags), same_project=len(peers),
                across_projects=len(cross), transfer_in_development=len(from_dev),
                files_with_under_four_remaining=sum(v < 4 for v in clean_counts.values()),
                original_results_only_no_match=gains([i for i in ids if clean_counts[i] == n[i]]),
                original_results_only_match=gains([i for i in ids if clean_counts[i] < n[i]]))
    return out


def check_stage(stream):
    """Optional in-memory, incremental check. No other-file body retained."""
    import sys
    data = json.load(stream)
    folder = HERE / '.old'
    need(folder.is_dir() and not folder.is_symlink(), 'folder')
    corpus = []
    for r in ROWS:
        buf = (folder / r['blob']).read_bytes()
        need(len(buf) == 385*len(r['offsets']), 'length')
        corpus.append([buf[k:k+385] for k in range(0, len(buf), 385)])
    ids = [i for i, r in enumerate(ROWS) if r['blob'] in data]
    need(len(ids) == len(data), 'ids')
    matches = extract(corpus, ids, lambda i: data[ROWS[i]['blob']].encode())
    expected = json.loads((HERE / 'FULL.json').read_bytes())
    for key in KEYS:
        need(matches[key] == [r for r in expected[key] if r[2] in ids], 'match list')
    print('verified', *ids)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw', type=Path)
    a = p.parse_args()
    corpus = read_folder(a.raw)
    pairs = extract(corpus, range(len(ROWS)), lambda i: (a.raw / (ROWS[i]['blob'] + '.hepta')).read_bytes())
    need(pairs == json.loads((HERE / 'FULL.json').read_bytes()), 'full file evidence')
    print(encode(summarize(pairs)), end='')
