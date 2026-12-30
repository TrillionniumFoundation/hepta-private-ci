"""In-memory self-test against the unchanged V2 auditory classifier. No WAV artifacts."""
from hashlib import sha256
from pathlib import Path
import json
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE.parent
sys.path.insert(0,str(ENGINE))
from voice_output import synthesize
from voice_output.synthesis import PIN, RATE, _render
from audio_v2 import transfer


PINS = {
    'audio_v2/LOCK.json':'13e01dbb953f0b4187b85286e53e9ee645e339e14c952823a34882e7c611ddf1',
    'audio_v2/weights.json':'abde07fd88913db6bc2459eee7b308e75138da07ff5c097a8687f893f9437e9b',
    'audio_v2/transfer.py':'8809b14d837637c3298ace19abaf7835f523cb8bfcd7619775a495bae52f2a1c',
    'voice_output/WEIGHTS.json':PIN,
    'voice_output/PROTOCOL_ZH.md':'a7ac2a139a4285a0c19de9cf5cd306ed517c2e04c9bb434c4bd33260670490ff',
    'voice_output/synthesis.py':'d8034b1b8d654cf7f812fb56da5d696076e4fc5eaf2f0e502c3b51a5f2c5b8ab',
}


def check(ok):
    if not ok:
        raise ValueError('voice output replay mismatch')


def verify_sources():
    for name,identity in PINS.items():
        check(sha256((ENGINE/name).read_bytes()).hexdigest()==identity)
    lock,w = transfer.load(transfer.HERE)
    return lock['summary']['full']['sha256']


def score(rows):
    x = np.zeros((len(rows),4096),np.float32)
    lengths = np.array(list(map(len,rows)),np.int32)
    h = sha256()
    for i,a in enumerate(rows):
        check(a.ndim==1 and a.dtype==np.dtype('<i2') and 200<=len(a)<=4096)
        check(a[0]==a[-1]==0 and int(np.abs(a.astype(int)).max())==27000)
        x[i,:len(a)] = a.astype(np.float32)/32768.
        h.update(len(a).to_bytes(2,'big') + a.tobytes())
    z = transfer.logits(x,lengths)
    check(z.shape==(10,10) and np.isfinite(z).all())
    pred = z.argmax(1)
    rank = 1 + (z > np.diag(z)[:,None]).sum(1)
    gap = np.sort(z,axis=1)[:,-1]-np.sort(z,axis=1)[:,-2]
    check(np.all(gap>0))
    return dict(predictions=pred.tolist(), correct=int((pred==np.arange(10)).sum()),
                expected_label_rank=rank.tolist(), top3=int((rank<=3).sum()),
                top_two_gap=gap.tolist(), length_prefixed_pcm_sha256=h.hexdigest())


def run():
    voice_id = verify_sources()
    base = [synthesize(i) for i in range(10)]
    check(all(np.array_equal(synthesize(j),base[j]) for j in reversed(range(10))))
    variants = {
        'authored':base,
        'duration_only':[_render(i,neutral=True) for i in range(10)],
        'waveform_reversed':[a[::-1].copy() for a in base],
        'phonemes_reversed':[_render(i,reverse_phones=True) for i in range(10)],
        'bypass_envelope':[_render(i,stateful=False) for i in range(10)],
        'lower':[_render(i,pitch_scale=.92,tract_scale=.96,seed_offset=1) for i in range(10)],
        'higher':[_render(i,pitch_scale=1.08,tract_scale=1.04,seed_offset=2) for i in range(10)],
    }
    trials = {k:score(v) for k,v in variants.items()}
    delta = [a.astype(float)-b for a,b in zip(base,variants['bypass_envelope'])]
    check(all(np.any(d) for d in delta))
    differences = dict(changed_samples=[int(np.count_nonzero(d)) for d in delta],
                       relative_l2=[float(np.linalg.norm(d)/np.linalg.norm(a.astype(float)))
                                    for d,a in zip(delta,base)],
                       changed_predictions=sum(x!=y for x,y in zip(trials['authored']['predictions'],
                           trials['bypass_envelope']['predictions'])))
    for bad in (-1,10,True,1.0,'two',None):
        try:
            synthesize(bad)
        except ValueError:
            continue
        raise AssertionError('invalid digit accepted')
    check(verify_sources()==voice_id)
    return dict(source_sha256=PINS,classifier_readout_sha256=voice_id, sample_rate=RATE,
                samples=[len(a) for a in base], channels=1, format='s16le',
                peak=27000, rms=[float(np.mean(a.astype(float)**2)**.5) for a in base],
                independently_regenerated=10, rejected_digits=6, human_judgments=0,
                source_recordings_used_for_synthesis=0, classifier_changed=False,
                waveform_files_written=0, numpy=np.__version__, trials=trials,
                envelope_ablation=differences)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
