"""Replay disjoint-node role plans and independently reconstruct the permitted input summaries."""
from train_roles import *
from support import account, new, groups, edge, stats_matrix, rowcheck, active, multi
from indirect import flags
from pathlib import Path
import argparse, subprocess, shutil, tempfile

def stats(x):
    rowcheck(x)
    z = stats_matrix(x)
    ok = z[:, 0].astype(bool)
    c = z[:, 1]
    issued = np.array([edge(a) for a in x])
    e = flags['identity_item']
    co = flags['block']

    def ids(m):
        return np.flatnonzero(m).tolist()
    return (z, dict(hit=int(ok.sum()), active=int((ok & active).sum()), multi=int((ok & multi).sum()), false=int((~active & (c > 0)).sum()), calls=int(c.sum()), net=float(ok.sum() - c.sum() / 16), edge=groups(ok & e), co_block=groups(ok & co), issued=int(issued.sum()), wrong_edge=int((issued & ~e).sum()), wrong_program=int((issued & e & ~ok).sum()), novel=groups(ok & new), both=groups(ok & new & e), edge_ids=ids(ok & e), novel_ids=ids(ok & new)))

def inspect(split):
    records, paths = json.loads(gzip.decompress((HERE / f'role{split}.gz').read_bytes()))
    assert len(records) == 20 and set(paths) == {m + str(th) for m in orders for th in thresholds}
    nrows = []
    links = []
    seen = []
    for no, rec in enumerate(records):
        assert rec['fold'] == no and rec['split'] == split
        ia, ib, te = splits(no, split)
        for label, ix, allowed in [('left', ia, left), ('right', ib, right)]:
            v, c, p = features(ix, projection(ix, allowed), allowed)
            z = rec[label]
            assert len(ix) == z['rows'] and v.sum(0).tolist() == z['actions']
            assert np.array_equal(c, z['before']) and np.array_equal(p, z['returns'])
            assert sorted(set(t[ix])) == z['teacher'] and len(set(g[ix])) == z['accounts']
        nrows.append((len(ia), len(ib)))
        seen.append((sum(rec['left']['actions'][:2]), rec['right']['actions'][1]))
        empty = np.zeros((0, R))
        a = (empty, empty, rec['left'])
        b = (empty, empty, rec['right'])
        ev = []
        for m in ('path', 'prior'):
            actual = route(a, b, m)[-1]
            assert actual == rec[m]
            ev.append(int(np.asarray(actual['inferred'])[1:3, 4:6].sum()))
        links.append(ev)
    scores = {}
    all_rows = {}
    for k, x in paths.items():
        z, d = stats(x)
        scores[k] = d
        all_rows[k] = z
    for key in ('left25', 'left55', 'right25', 'right55'):
        assert scores[key]['issued'] == 0
    return (dict(rows=nrows, identity_and_order_targets=seen, inferred=links, scores=scores), all_rows)

def aggregate(panels):
    result = {}
    # Per-row expectations under a uniformly chosen role split; no oracle union.
    for m in panels[0]:
        z = np.stack([a[m] for a in panels])
        hit = z[:, :, 0]
        cost = z[:, :, 1]
        e = flags['identity_item']
        every = np.all(hit == 1, axis=0)
        result[m] = dict(mean=float(hit.sum(1).mean()), mean_calls=float(cost.sum(1).mean()), mean_net=float((hit - cost / 16).sum(1).mean()), edge=[int(x[e].sum()) for x in hit], novel=[int(x[new].sum()) for x in hit], overlap=[int(x[new & e].sum()) for x in hit], robust=groups(every & e), robust_novel=groups(every & new), common_edge=np.flatnonzero(every & e).tolist(), common_new=np.flatnonzero(every & new).tolist())
    diffs = {}
    for th in thresholds:
        for alt in ['plain', 'direct', 'prior', 'left', 'right']:
            x = 'path' + str(th)
            y = alt + str(th)
            gain = np.mean([s[x] - s[y] for s in panels], axis=0)
            hit = gain[:, 0]
            net = hit - gain[:, 1] / 16
            allrows = np.ones(N, bool)
            diffs[x + '-' + y] = dict(hit=float(hit.sum()), net=float(net.sum()), ci=account(hit, allrows), net_ci=account(net, allrows), edge_ci=account(hit, flags['identity_item']))
    return (result, diffs)

def rebuild():
    with tempfile.TemporaryDirectory(dir=HERE) as td:
        src = Path(td) / 'roles'
        src.mkdir()
        for entry in HERE.parent.glob('*.py'):
            (Path(td) / entry.name).symlink_to(entry)
        shutil.copyfile(HERE / 'train_roles.py', src / 'train_roles.py')
        # Resolve imported parent scripts at their original location, retaining the sibling data package.
        for p in ['flow.py', 'indirect.py', 'atoms.py']:
            assert (Path(td) / p).exists()
        subprocess.run([sys.executable, '-B', 'train_roles.py', '0', '1'], cwd=src, check=True)
        for split in range(6):
            name = f'role{split}.gz'
            assert gzip.decompress((HERE / name).read_bytes()) == gzip.decompress((src / name).read_bytes())

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--record', action='store_true')
    parser.add_argument('--train', action='store_true')
    args = parser.parse_args()
    if args.train:
        rebuild()
    data = []
    matrices = []
    for i in range(6):
        a, z = inspect(i)
        data.append(a)
        matrices.append(z)
        print('Checked', i, flush=True)
    summary, diffs = aggregate(matrices)
    for k, v in summary.items():
        print(k, round(v['mean'], 2), v['edge'], v['novel'], v['overlap'])
    result = dict(results=data, summary=summary, differences=diffs)
    path = HERE / 'role_results.json'
    if args.record:
        path.write_text(json.dumps(result, separators=(',', ':')))
    else:
        assert json.loads(path.read_text()) == json.loads(json.dumps(result))
    print('Paired roles verified')
if __name__ == '__main__':
    main()
