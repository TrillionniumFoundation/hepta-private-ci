"""Compare the later, separately solved main-branch 25-column R3 fields."""
from io import BytesIO
import json
import struct
from zipfile import ZipFile

from route_belief import (HERE, augment, constraints, digest, dual_bound, inputs, pair_sum,
                          require, rms, sparse)
from math import sqrt


def check_main(root):
    base = root/'task_margin_edit_20261230_r3/results'
    report = json.loads(digest((base/'BELIEF_REACHABILITY_V1.json').read_bytes(),
                               '3d102c2effd58e3e15fc882a0ed3e7e279350e1f70b1a7d3d59533924287dfc1'))
    bundle = digest((base/'BELIEF_REACHABILITY_V1.zip').read_bytes(),
                    '38b42e729a0da642cbdfcc2caedb637480bd4aee8ed02f2f4c5dc7e3339a76f7')
    with ZipFile(BytesIO(bundle)) as z:
        fields = z.read('results/science/FIELDS.npz')
    ours = json.loads(digest((HERE/'route_belief.json').read_bytes(),
                             'e4bda66bf0508b812d2d6d76c353260956c95c5f8277b590a7b3ae6abbfa605a'))
    rows, prior, old = inputs(root)
    m = [r['scores']['unknown_bayes'] for r in rows]
    results = {}
    with ZipFile(BytesIO(fields)) as z:
        for rep in ('hcsn', 'ewma'):
            probe, independent = report['probes'][rep], ours['probes'][rep]['m']
            H = [augment(r['features'][rep], x, [(4,)]) for r, x in zip(rows, m)]
            scales = [rms(col) for col in zip(*H)]
            scales[-1] = sqrt(pair_sum([x*x for x in m])/len(rows))
            con = constraints(rows, rep, prior[rep], old[rep])
            require(scales == probe['rms'] and con == (probe['old_constraint_row_indices'],
                    probe['constraint_signs'], probe['required_margins']), 'coordinate mismatch')
            args = H, con, prior[rep]+[0.], scales
            main = dual_bound(*args, probe['exact_required_margin_dual']['unscaled_nonnegative_multipliers'])
            branch = dual_bound(*args, sparse(independent['dual'], 354))
            require(main['excludes4'] and branch['excludes4'], 'budget')
            data = z.read(rep+'_belief_probe.npy')
            require(data[:8] == b'\x93NUMPY\x01\x00' and b"'descr': '<f4'" in data[:128], 'layout')
            raw = digest(data[128:], probe['stored_field_sha256'])
            published = struct.unpack('<50f', raw)
            pos = sparse(independent['positive_f32'], 25, f32=True)
            rebuilt = tuple([-x for x in pos]+pos)
            require(rebuilt == published, 'different values')
            signed_zero = sum(struct.pack('<f', x) != struct.pack('<f', y)
                              for x, y in zip(published, rebuilt) if x == y == 0.)
            results[rep] = dict(equal_values=50, signed_zero_differences=signed_zero,
                                main=main, branch=branch)
    return results


if __name__ == '__main__':
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=HERE.parent)
    args = parser.parse_args()
    print(json.dumps(check_main(args.root), sort_keys=True))
