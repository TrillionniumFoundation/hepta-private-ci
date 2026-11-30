"""Bind selected checkpoints to fixed cohort, sources, code, budget and development score."""
import hashlib
import json
import math
from pathlib import Path

ROOT=Path(__file__).parent
ARM_SET=('price','price_off','lif','transformer')
SEED_SET=(17,41,73)
POINTS=(64,128,256)


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as data:
        for chunk in iter(lambda:data.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()


def binding():
    subset=ROOT/'working/train_dev.npz';report=json.loads((ROOT/'working/train_dev_binding.json').read_text());h=digest(subset)
    if h!=report['train_dev_sha256'] or digest(ROOT/'source.json')!=report['source_sha256']:
        raise ValueError('training cohort identity changed')
    return dict(prepared_train_dev=h,cohort_sha256=report['cohort_sha256'],source_sha256=report['source_sha256'],
                code={name:digest(ROOT/name) for name in ('model.py','fit.py','binding.py','prepare_split.py','quotes.json')})


def selected_step(record):
    curves=record['curves']
    if [x['step'] for x in curves]!=list(POINTS):raise ValueError('wrong validation schedule')
    for row in curves:
        dev=row['dev']
        for key in ('image_to_text','text_to_image','text_to_image_caption_weighted','mean'):
            values=dev[key]
            if len(values)!=3 or any(not math.isfinite(x) or not 0<=x<=1 for x in values):
                raise ValueError('invalid development recall')
            if any(prev>current+1e-12 for prev,current in zip(values,values[1:])):
                raise ValueError('recall decreases with rank')
        for left,right,mean in zip(dev['image_to_text'],dev['text_to_image'],dev['mean']):
            if abs((left+right)/2-mean)>1e-10:raise ValueError('inconsistent bidirectional recall')
    return max(curves,key=lambda x:x['dev']['mean'][1])['step']


def validate(folder,arm,seed,expected):
    r=json.loads((folder/'seal.json').read_text());step=selected_step(r)
    if (r['arm'],r['seed'],r['batch'],r['steps'],r['selected'])!=(arm,seed,32,256,step):raise ValueError('record identity or budget mismatch: '+folder.name)
    if r['binding']!=expected:raise ValueError('code or cohort mismatch: '+folder.name)
    if r['selected_sha256']!=digest(folder/'selected.pt'):raise ValueError('selected file altered')
    hashes={row['step']:row['weights_sha256'] for row in r['curves']}
    if hashes[step]!=r['selected_sha256']:raise ValueError('wrong selected checkpoint')
    return r
