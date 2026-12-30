"""Generate public HCSQ input material from authored programs only."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from knowledge_hia.profile_hia import D, Q, ROOT, need, prepare, quant, read, trace


def samples(archive):
    models = prepare(archive)
    programs = D.programs()
    cases = []
    for mode, target, tag in [('pen', 2, 'Multimodal'), ('optical', 4, 'Image'), ('voice', 7, 'Audio')]:
        x, labels = programs[mode]
        index = int(np.flatnonzero(labels == target)[0])
        if mode == 'voice':
            index += 4  # central pitch and tract
        u = x[index:index + 1]
        h, _, calls = trace(u, 'hia48')
        w, y, pin = models[mode]
        v = quant(h)
        scores = read(v, quant(w), y)[0]
        lead = int(np.argmax(scores))
        need(lead == target and (scores == scores[lead]).sum() == 1)
        source = sha256(u.astype('>f8').tobytes()).hexdigest()
        coordinates = [[0, i, 0] if mode == 'optical' else [0, 0, i] for i in range(8)]
        cases.append(dict(mode=mode, modality=tag, digit=target, generation=1,
                          generator='knowledge_hia.full.hia48.q24.v1',
                          generator_sha256=sha256(Path(__file__).read_bytes()).hexdigest(),
                          profile_sha256=sha256(Path(__file__).with_name('profile_hia.py').read_bytes()).hexdigest(),
                          rows=8, width=48,
                          authored_template_index=index, drive_sha256_be_f64=source,
                          hia_scalar_calls=calls, weight_fingerprint=pin,
                          values_q24=v[0].tolist(), mask=[1]*8, coordinates=coordinates,
                          vector_sha256_be_i64=sha256(v.astype('>i8').tobytes()).hexdigest(),
                          scores_q48=scores.tolist(), leader=lead))
    return dict(examples=cases, authority='DENY_ALL', clock='synthetic', scale=Q,
                source='authored_templates', sequence_identity_supplied=False)


if __name__ == '__main__':
    archive = Path(sys.argv[1]) if len(sys.argv) == 2 else ROOT/'knowledge_weights'
    print(json.dumps(samples(archive), sort_keys=True, separators=(',', ':')))
