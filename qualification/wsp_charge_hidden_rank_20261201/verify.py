"""Independent original-checkpoint and exact-rational determinant readback."""
from fractions import Fraction as F
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
import time
import zipfile

import numpy as np


def run(original, checkpoint, graph_archive, input_archive, output):
    started = time.process_time()
    sys.path.insert(0, str(original/'authenticated_v1/044/outer/source/reference'))
    import value_graph as vg
    model_raw = checkpoint.read_bytes()
    assert hashlib.sha256(model_raw).hexdigest() == 'b412cd6743563caaa57d66399c46afdd7394bfd4fe4c964a84e221b3c23ffd24'
    model = json.loads(gzip.decompress(model_raw))
    certificate = json.loads((output/'CERTIFICATE.private.json').read_text())
    with np.load(output/'WITNESS.private.npz', allow_pickle=False) as a:
        pairs = a['pairs'].copy()
    matrix, inputs = [], []
    with zipfile.ZipFile(graph_archive) as gz, zipfile.ZipFile(input_archive) as xz:
        for row_number, witness in enumerate(certificate['witnesses']):
            ordinal = witness['ordinal']
            graph = json.loads(gzip.decompress(gz.read(f'repair/confirmation/world_{ordinal:03}/graph.private.json.gz')))
            with np.load(BytesIO(gz.read(f'repair/confirmation/world_{ordinal:03}/arrays.private.npz')), allow_pickle=False) as a:
                hidden = a['hidden']
                actual = hidden[[witness['anchor'], witness['other']], :48]
            assert actual.tobytes() == pairs[row_number].tobytes()
            left, right = [dict(graph['states'][witness[name]]) for name in ('anchor', 'other')]
            assert left.pop('charges') != right.pop('charges') and left == right
            with np.load(BytesIO(xz.read(f'world_{ordinal:03}.source.private.npz')), allow_pickle=False) as a:
                source_inputs = a['inputs'][[witness['anchor'], witness['other']]].copy()
            assert np.delete(source_inputs[0], 3).tobytes() == np.delete(source_inputs[1], 3).tobytes()
            inputs.extend(source_inputs)
            scale = int(certificate['row_denominators'][row_number])
            row = [(F(float(b))-F(float(a)))*scale for a, b in actual.T]
            assert all(v.denominator == 1 for v in row)
            assert [str(v.numerator) for v in row] == certificate['scaled_integer_matrix'][row_number]
            matrix.append(row)
    hidden = vg.strict_hidden(model, np.asarray(inputs))[:, :48]
    assert hidden.tobytes() == pairs.reshape(-1, 48).tobytes()
    determinant = F(1)
    a = [row[:] for row in matrix]
    for column in range(48):
        pivot = next(row for row in range(column, 48) if a[row][column] != 0)
        if pivot != column:
            a[column], a[pivot] = a[pivot], a[column]
            determinant = -determinant
        coefficient = a[column][column]
        determinant *= coefficient
        for row in range(column+1, 48):
            ratio = a[row][column]/coefficient
            for j in range(column, 48):
                a[row][j] -= ratio*a[column][j]
    assert determinant.denominator == 1 and determinant != 0
    assert str(determinant.numerator) == certificate['exact_scaled_determinant']
    result = {'status': 'INDEPENDENT_CHECKPOINT_AND_RATIONAL_RANK_READBACK_VERIFIED',
              'witness_rows': 48, 'actual_original_hidden_rows_recomputed': len(inputs),
              'noncharge_input_words_equal': True, 'captured_hidden_words_equal_recomputed_original_checkpoint': True,
              'exact_rational_Gaussian_determinant_matches_Bareiss': True, 'determinant_nonzero': True,
              'fixed_H_affine_hidden_coefficient_nullspace_dimension': 0,
              'rounded_sigmoid_and_action_invariance_not_excluded': True,
              'new_worlds': 0, 'new_training_steps': 0, 'cpu_seconds': time.process_time()-started}
    (output/'INDEPENDENT_READBACK.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    run(*(Path(x) for x in sys.argv[1:]))
