"""One offline digit API. The record contains sensor data only."""
import base64
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path
import sys
import wave

import numpy as np

ENGINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ENGINE))
from audio_v2 import transfer as sound
from compiled_use import propose, verify
from native_head.head import NativeHead


def _optical_module():
    # The original optical scripts use sibling absolute imports. Bind those
    # siblings during module initialization only, never audio_v2.transfer.
    from optical import decode
    old = {name: sys.modules.get(name) for name in ('decode','transfer')}
    try:
        sys.modules['decode'] = decode
        from optical import transfer
        sys.modules['transfer'] = transfer
        from optical import use
        return use
    finally:
        for name, module in old.items():
            if module is None:
                sys.modules.pop(name,None)
            else:
                sys.modules[name] = module


opt = _optical_module()
MODES = ('pen','optical','voice')
POLICY = 'midrank-0-to-18.strict-agreement.v1'
PINS = {
    'PEN_LOCK.json':'129c8e1049758c686d08a8ad42d72cc97303ea80a50c338e1c698cd9a4e489a4',
    'check_paired.py':'de153154519ddaf54ee78f2c1e6304d5e90567bb527be306c8324ad54171ee5c',
    'native_head/head.py':'f34e70ea9ff69ba0b5f8eaa3e045fabc13b745771ffd056af3978223a72c30bc',
    'native_head/batch.c':'74417b3e7c95441077e3af7c2048b9d821019fd727b3cdc4c0696e9134b1d064',
    'hia_feedback/native.py':'7da7d4197a2bc9368beeb58d5c3966a07045ae9ad494d8de358bd65c3ff06fb5',
    'optical/use.py':'5e5c46a34d64aa60f9b28a73a45fb2103dde4d0a7fadaec5dca21cc039bf3e01',
    'optical/LOCK.json':'e161432a46845c6e7cc24174ca5d928d30af1b86e549526864a8189c253231c1',
    'optical/RESULTS.json':'fcb27b2e8b0e8f6c151f525121d66ff9bb826596ae4e5daf380856c1b78cb9b6',
    'audio_v2/LOCK.json':'13e01dbb953f0b4187b85286e53e9ee645e339e14c952823a34882e7c611ddf1',
    'compiled_use.py':'50f10526b8bcb7dd3b844b8bad9fcd5f18900bf0f9472701a1750407f308fb92',
}


def check(ok, reason='invalid pipeline evidence'):
    if not ok:
        raise ValueError(reason)


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(',',':'), allow_nan=False).encode()


def tag(data):
    return sha256(data).hexdigest()


def read_wave(path):
    with wave.open(str(path),'rb') as w:
        check((w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getcomptype())
              == (8000,1,2,'NONE'), 'expected mono 8 kHz PCM16')
        n = min(4096,w.getnframes())
        a = np.frombuffer(w.readframes(n),'<i2')
        check(len(a)==n and n>=200, 'truncated or short recording')
        return a


@dataclass(frozen=True)
class Record:
    pen: object = None       # 8 x 2 raw pen coordinates in [0,100], y up
    optical: object = None   # 8 x 8 integer block counts in [0,16]
    voice: object = None     # mono 8000 Hz signed PCM16, first 200..4096 values


def sensor(name, raw):
    a = np.asarray(raw)
    if name == 'pen':
        check(a.shape==(8,2) and a.dtype.kind in 'fiu' and np.isfinite(a).all()
              and a.min()>=0 and a.max()<=100 and np.ptp(a.astype(float),axis=0).max()>0,
              'invalid pen trace')
        return np.array(a,dtype='<f8',order='C',copy=True)
    if name == 'optical':
        check(a.shape==(8,8) and a.dtype.kind in 'iu' and 0<=int(a.min())<int(a.max())<=16,
              'invalid optical grid')
        return np.array(a,dtype='u1',order='C',copy=True)
    check(name=='voice' and a.ndim==1 and a.dtype.kind=='i' and len(a)>=200
          and int(a.min())>=-32768 and int(a.max())<=32767 and np.ptp(a[:4096].astype(float))>0,
          'invalid voice prefix')
    return np.array(a[:4096],dtype='<i2',order='C',copy=True)


def ranked(scores):
    a = np.asarray(scores)
    check(a.shape==(10,) and a.dtype.kind in 'fiu' and np.isfinite(a).all())
    low = (a[:,None]>a).sum(1)
    eq = (a[:,None]==a).sum(1)
    return tuple(map(int, 2*low+eq-1))


def unique(values):
    m = max(values)
    return values.index(m) if values.count(m)==1 else None


def evidence(mode, a, values, model):
    votes = ranked(values)
    check(sum(votes)==90 and min(votes)>=0 and max(votes)<=18)
    return dict(model=model, sensor_sha256=tag(mode.encode()+bytes(1)+a.tobytes()),
                votes=list(votes), leader=unique(votes))


def view(parts):
    votes = [sum(row['votes'][i] for row in parts) for i in range(10)]
    leaders = [row['leader'] for row in parts]
    top = unique(votes)
    check(sum(votes)==90*len(parts) and 0<=min(votes)<=max(votes)<=18*len(parts))
    if None in leaders:
        reason = 'ambiguous_sensor'
    elif len(parts) < 2:
        reason = 'single_sensor'
    elif len(set(leaders)) > 1:
        reason = 'conflict'
    else:
        check(top==leaders[0])
        reason = 'agreement'
    order = sorted(votes)
    return dict(candidate=top, rank_sum=votes, gap=order[-1]-order[-2],
                status=reason, accepted_digit=top if reason=='agreement' else None)


def combine(evidence_by_mode):
    keys = [k for k in MODES if k in evidence_by_mode]
    check(1 <= len(keys)==len(evidence_by_mode)<=3)
    views = {}
    for size in range(1,len(keys)+1):
        for subset in combinations(keys,size):
            views['+'.join(subset)] = view([evidence_by_mode[k] for k in subset])
    selected = '+'.join(keys)
    decision = views[selected]
    record_id = tag(encode([POLICY,evidence_by_mode]))
    frame = None
    if decision['accepted_digit'] is not None:
        # HCU1 syntax only. A local digest is not a device credential.
        cap = sha256(b'hepta.offline.digit.pipeline.v1\0'+bytes.fromhex(record_id)).digest()
        action = ('TypeText',str(decision['accepted_digit']))
        proposal = propose([action],3,cap,4)
        check(verify(proposal,3,cap,4)==(action,) and proposal.authority=='DENY_ALL')
        frame = dict(proposal_sha256=proposal.proposal_digest.hex(),
                     frame_base64=base64.b64encode(proposal.frames[0]).decode())
    return dict(record_id=record_id, policy=POLICY, authority='DENY_ALL', executed=False,
                evidence=evidence_by_mode, views=views, selected=selected, hcu1=frame)


class Pipeline:
    def __init__(self, data, weights=ENGINE/'weights'):
        for name,want in PINS.items():
            check(tag((ENGINE/name).read_bytes())==want,'unexpected source or model lock: '+name)
        data,weights = Path(data),Path(weights)
        self.pen = NativeHead.from_checkpoint(weights/'paired.npz')
        self.optical = opt.load('inherited',data,weights)
        self.audio, self.voice_weights = sound.load(sound.HERE)
        ref = json.loads((ENGINE/'optical/RESULTS.json').read_text())
        parent = json.loads((ENGINE/'PEN_LOCK.json').read_text())['heads']['paired']['deployed_research_copy']
        check(parent==ref['reads']['inherited']['source'])
        self.models = dict(pen=parent,optical=ref['fields']['inherited_clock']['field_sha256'],
                           voice=self.audio['summary']['full']['sha256'])

    def observe(self, records):
        check(type(records) in (list,tuple) and 1<=len(records)<=512)
        check(all(type(x) is Record and any(getattr(x,m) is not None for m in MODES) for x in records),
              'provide at least one sensor per record')
        result = [{} for _ in records]
        for key in MODES:
            indices = [i for i,x in enumerate(records) if getattr(x,key) is not None]
            if not indices:
                continue
            data = [sensor(key,getattr(records[i],key)) for i in indices]
            if key == 'pen':
                values = self.pen.predict_xy(np.stack(data)/50.-1)[0].class_scores
            elif key == 'optical':
                values = opt.apply(self.optical,np.stack(data))
            else:
                pcm = np.zeros((len(data),4096),np.float32)
                lengths = np.array([len(a) for a in data],np.int32)
                for v,a in zip(pcm,data):
                    v[:len(a)] = a.astype(np.float32)/32768
                d = sound.v1.drives(pcm,lengths)
                h = sound.encode(d,*self.audio['selected'][:2])
                values = sound.v1.score(h,self.voice_weights)
            for i,a,v in zip(indices,data,values,strict=True):
                result[i][key] = evidence(key,a,v,self.models[key])
        return result

    def __call__(self, record):
        return combine(self.observe([record])[0])

    def verify(self, record, report):
        # Re-evaluate the raw inputs, including all omitted/rejected modalities.
        check(encode(self(record))==encode(report),'altered or stale offline record')
        return True


def log_new(directory, reports):
    """Write independent, label-free and sensor-free JSONL logs. Never append or overwrite."""
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    for mode in (*MODES,'fusion'):
        with (directory/(mode+'.jsonl')).open('xb') as file:
            for report in reports:
                if mode == 'fusion':
                    line = {k:v for k,v in report.items() if k!='evidence'}
                elif mode in report['evidence']:
                    line = {'record_id':report['record_id'], **report['evidence'][mode]}
                else:
                    continue
                file.write(encode(line)+b'\n')
