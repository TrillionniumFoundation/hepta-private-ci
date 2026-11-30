"""Make a compact, independently sortable run index and hash manifest."""
import hashlib
import json
from pathlib import Path
import platform

import numpy as np
import scipy
import torch


ROOT = Path(__file__).resolve().parent


def main():
    paths = sorted((ROOT/'run').glob('*.npy'))
    if len(paths) != 48:
        raise ValueError(f"Expected 46 model scores and two label files; got {len(paths)}")
    checks = json.loads((ROOT/'verification.json').read_text())
    result = json.loads((ROOT/'results.json').read_text())
    crossed = json.loads((ROOT/'crossed.json').read_text())
    if len(checks) != 23:
        raise ValueError('Expected verification of 23 model pairs')
    for record in checks.values():
        if record['fully_recomputed_per_class_ap_max_difference'] >= 1e-10:
            raise ValueError('Independent AP exceeded the numerical tolerance')
    result_rows = []
    for name, record in {**result['results'], **crossed['results']}.items():
        result_rows.append(dict(
            arm=name, speech_to_image_macro_ap=record['speech_to_image']['macro_ap'],
            image_to_speech_macro_ap=record['image_to_speech']['macro_ap'],
            speech_top1=record.get('speech_accuracy',record.get('speech_acc')),
            vision_top1=record.get('vision_accuracy',record.get('vision_acc')),
            mean_macro_ap=record.get('symmetric_macro_ap',record.get('symmetric_ap'))))
    labels = [np.load(ROOT/'run'/f'{m}_labels.npy',allow_pickle=False) for m in ['speech','vision']]
    if [len(x) for x in labels] != [2200,1797]:
        raise ValueError('Official held rows differ')
    out=dict(rows=result_rows,runtime=dict(python=platform.python_version(),numpy=np.__version__,
             scipy=scipy.__version__,torch=str(torch.__version__)),
             prediction_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths},
             held_sizes=[len(x) for x in labels],verified_per_digit_directional_ap=23*10*2)
    (ROOT/'summary.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')


if __name__=='__main__':
    main()
