"""Offline read-only proposal consumer. Separates the four-bit selector from later observations."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import struct
from tempfile import TemporaryDirectory

from bundle import ROOT, sources
from field import SIZES, FIELDS, KINDS, canon, digest, layouts, need, read, solve
from envelope import envelope
from offline import PHYSICAL, jobs, check_rust

REPORT = ROOT.parents[2]/'research/hcsn_owner_pft_20261228'
PANEL = '949923c50c96d23fbca57347405a540e350f7c66589a70d3e0b6508e3604e67b'
INDEX = '86b992542566fbc38a8ac65244b7ffe5781d9c2f0b66390e8c15fe16e72cc886'
HEAD = {'0.1B':'f91c4a8b9c688baee04ee227e69e836640cc447c55cb00d58e8f8474951b7bc6',
        '0.5B':'40529d48d9e5921c2bdd49a4277cd1d122777693087bf339fe568cba61bddea5',
        '1B':'9f786d44696aefab2df2ecbffe3d2e0ff83a023c1fcb006f872f22fa8762dab3'}
BIAS = '1dc5c8e021c663cd8f7ecf1fb0c6d4112bc8d7f3c9e0095cd26bd7af7b8d7f13'


def reference(size, base, generation, prefix):
    need(type(prefix) in (tuple, list) and len(prefix) == 4 and
         all(type(b) is int and b in (0,1) for b in prefix), 'exactly four visible binary observations')
    need(type(generation) is int and generation == 1, 'expected generation 1')
    need(size in SIZES, 'unknown model')
    facts = json.loads(read(REPORT/'PHYSICAL.json', PHYSICAL))
    fact, = [v for v in facts['profiles'] if v['size'] == size]
    need(base == fact['base'], 'wrong parent')
    records = [json.loads(line) for line in read(REPORT/'CANDIDATES.jsonl', INDEX).splitlines()]
    row, = [v for v in records if (v['size'],v['successes']) == (size, sum(prefix))]
    return fact, row


def lookup(folder, size, base, generation, prefix):
    """Only fixed filenames are consumed. The untrusted dispatch JSON supplies no expectations."""
    fact, row = reference(size, base, generation, prefix)
    d, s = SIZES[size], row['successes']
    wm = read(folder/'edit.bin', row['manifest'])
    wh = read(folder/'handoff.bin', row['handoff'])
    wire = b'hepta.pft.parameter-shards.v1\0'
    bound = b'hepta.pft.boundary-handoff.v1\0\0'
    need(wm.startswith(wire) and len(wm) == len(wire)+120+192, 'manifest')
    need(wh.startswith(bound) and len(wh) == len(bound)+544+64, 'solution')
    need(struct.unpack('>8Q', wh[-64:]) == (2,1,2,d+1,1,1,2,d+1), 'handoff counts')
    ids = [wh[j:j+32].hex() for j in range(len(bound),len(wh)-64,32)]
    need(ids[0] == digest(f'local-pred-{size}-s{s}'.encode()) and ids[12] == digest(wm), 'operation')
    binding = dict(zip(FIELDS, ids[1:12]))
    need(binding['base'] == base, 'base mismatch')
    controls = {k:json.loads(read(folder/f'control-{k}.json', v))
                for k,v in binding.items() if k != 'base'}
    need(controls['dataset'] == dict(schema='binary-prefix-4/v1',successes=s,labels_after_4=False), 'prefix')
    need(controls['layout'] == layouts(fact), 'row addresses')
    for kind, pin in zip(KINDS, ids[13:]):
        read(folder/f'{kind}.json', pin)
    fields = wm[len(wire):]
    need(fields[:96] == b''.join(bytes.fromhex(binding[k]) for k in ['base','graph','layout']), 'links')
    need(struct.unpack('>3Q', fields[96:120]) == (2, 2, d+1), 'generation')
    parts = []
    for i, desc in enumerate(layouts(fact)):
        entry = fields[120+i*96:216+i*96]
        n = desc['elements']
        need(struct.unpack('>4Q', entry[:32]) == (i,n,4*n,1), 'binary layout')
        need(entry[32:64].hex() == digest(canon(desc)), 'layout reference')
        blob = read(folder/f'p{i}.f32', entry[64:].hex())
        need(len(blob) == 4*n, 'shard length')
        parts.append(blob)
    patch = b''.join(parts)
    need(digest(patch) == row['patch'], 'patch')
    return patch, row


def proposal(folder, size, base, generation, prefix, weight, bias):
    """Take immutable bytes of two entire original PRED tensors, return two fresh tensors only."""
    patch, row = lookup(folder, size, base, generation, prefix)
    need(type(weight) is bytes and type(bias) is bytes and
         digest(weight)==HEAD[size] and digest(bias)==BIAS, 'require exact complete PRED tensors')
    stop = SIZES[size]*4
    original = weight[:stop]+bias[:4]
    expected, _ = solve(original, row['successes'])
    need(patch == expected, 'independent local equation')
    return (patch[:-4]+weight[stop:], patch[-4:]+bias[4:]), row


def materialize(root, rust, repo):
    (root/'src').mkdir()
    for name, data in sources(rust, repo).items():
        ((root/'src' if name.endswith('.rs') else root)/name).write_bytes(data)
    expected = jobs(root)
    need(b''.join(canon(row) for row in expected.values()) == read(REPORT/'CANDIDATES.jsonl',INDEX), 'replay')
    return expected


def compare_log(path, expected):
    header, *rows = [json.loads(line) for line in path.read_bytes().splitlines()]
    check_rust(rows, expected)
    need(header['cases']==digest(canon(list(expected.values()))) and
         header['rows']==digest(canon(rows)) and header['physical']==PHYSICAL, 'Rust readback')
    return dict(rows=len(rows), probes=sum(r['q24_probes'] for r in rows),
                stream=sum(r['stream_rejections'] for r in rows),
                boundary=sum(r['boundary_rejections'] for r in rows),
                cross=sum(r['cross_rejections'] for r in rows),
                layout_only_sibling_accepts=sum(r['sibling_layout_accepted'] for r in rows))


def tally(root, repo, history=None):
    panel = json.loads(read(repo/'research/hcsn_owner_tick_20261228/panel.json', PANEL))
    profiles = json.loads(read(REPORT/'PHYSICAL.json', PHYSICAL))['profiles']
    base = profiles[0]['base']
    resolved = {}
    for row in panel:
        if row.get('missing'):
            continue
        visible = row['y'][:4]
        _, job = lookup(root/f'0.1B.s{sum(visible)}', '0.1B', base, 1, visible)
        resolved[row['repo']] = job
    result = dict(prefix_counts=dict(Counter(v['successes'] for v in resolved.values())),
                  missing=len(panel)-len(resolved), eligible=len(resolved))
    if history:
        host = repo/'tools/hcsn/owner_tick_20261228'
        read(host/'control.rs', 'aba406052f14fd932641386dcbc6aa2df51360d3448416a073f1f83e0bb21809')
        read(host/'successor.py', '1eb34286ff6af5e873831e03141dc1f8928244fb5247ce4c78a1c2fd4fba98d3')
        records = [json.loads(line) for line in history.read_bytes().splitlines()]
        need(len(records)==len(resolved) and {r['repo'] for r in records}==set(resolved), 'all eligible owners')
        takes = stable_take = stable_retain = 0
        for rec in records:
            cand = resolved[rec['repo']]['physical_child']
            a,b = rec['qualify']
            need(len(a)==len(b)==2 and all(x<y for x,y in zip(b,a)) == rec['take'], 'historical gate')
            need(rec['candidate']==cand and rec['active']==(cand if rec['take'] else base), 'historical child')
            need(rec['first_prediction_q24']==2*rec['last_parent_q24']-(1<<24), 'forecast lag')
            takes += int(rec['take'])
            s = resolved[rec['repo']]['successes']
            threshold = envelope('0.1B', s, 8)['brier_and_root_bound_exclusive']+1e-10
            gap = min(x-y for x,y in zip(a,b))
            stable_take += int(gap > threshold)
            stable_retain += int(gap < -threshold)
        result['posthoc'] = dict(active_child=takes, active_base=len(records)-takes,
                                  matched_heads=len(records), journal_verified=False,
                                  readonly_stable_take=stable_take, readonly_stable_retain=stable_retain,
                                  undecided=len(records)-stable_take-stable_retain)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rust', type=Path)
    parser.add_argument('repo', type=Path)
    parser.add_argument('--rust-log', type=Path)
    parser.add_argument('--history', type=Path)
    parser.add_argument('--export', type=Path, help='New empty directory for inspection only')
    args = parser.parse_args()
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        if args.export:
            args.export.mkdir()
            folder = args.export
        expected = materialize(folder, args.rust, args.repo)
        log = compare_log(args.rust_log, expected) if args.rust_log else None
        runs = tally(folder, args.repo, args.history)
        coverage = 0
        for spec in json.loads(read(REPORT/'PHYSICAL.json', PHYSICAL))['profiles']:
            size = spec['size']
            for values in product((0,1), repeat=4):
                patch, row = lookup(folder/f'{size}.s{sum(values)}', size, spec['base'], 1, values)
                need(row == expected[size,sum(values)], 'field selection')
                coverage += 1
        print(json.dumps(dict(binary_prefixes=coverage, archived_panel=runs, rust=log,
                        selection_authority=False, published=False), indent=2))


if __name__ == '__main__':
    main()
