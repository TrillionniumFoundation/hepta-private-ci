"""Typed interface test via a separate offline Qt process, Linux, PyQt5."""
import argparse
import json
import os
from pathlib import Path
import random
import subprocess
import tempfile
import numpy as np
from sklearn.datasets import load_digits
import forward
import ink
import organ as o
from hia_q38 import CarryNative, CarryAssembly
from signals import fixture_audio, samples


def exchange(p,args):
    p.stdin.write(json.dumps(args)+'\n')
    p.stdin.flush()
    return json.loads(p.stdout.readline())


def trial(root,preset,native,worker,child=None):
    engine = CarryNative() if native else CarryAssembly()
    data = load_digits()
    ids = np.random.default_rng(12741).choice(len(data.images),60,replace=False)
    rng = random.Random(571229)
    trials = []
    for touch in (False, True):
        rows = []
        for j,idx in enumerate(ids):
            rows.append(dict(image=(data.images[idx].ravel()*15).astype(int).tolist(),
                sound=fixture_audio((j*7+3)%10,j),word=['sum','difference','加','减'][j%4],
                order=rng.sample(range(10),10)))
        with tempfile.TemporaryDirectory() as temp:
            env = dict(os.environ, QT_QPA_PLATFORM='offscreen', XDG_RUNTIME_DIR=temp)
            env.pop('PYTHONPATH',None)
            with subprocess.Popen([worker,str(Path(__file__).with_name('qt_panel.py'))],
                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,env=env) as p:
                try:
                    info = exchange(p,dict(rows=rows,touch=touch))
                    observed = info['observations']
                    images = np.array([r['image'] for r in observed]).reshape(-1,8,8)
                    events = ink.features(images)
                    if touch:
                        if not np.array_equal(events, saved):
                            raise ValueError('device image mismatch')
                    else:
                        if child:
                            from perception import predict
                            full,cheap=predict(root,preset,images/240.,child)
                        else:
                            _,full,_ = forward.run(root,preset,events)
                            cheap = ink.cheap(events)
                        saved = events.copy()
                    answers,controls,tones = [],[],[]
                    for j,obs in enumerate(observed):
                        sound = samples(obs['sound'])
                        y = o.decide(engine,full[j],sound,obs['word'],reverse=touch)
                        answer = o.emit(y)
                        heard = int(o.acoustic(answer['pcm']/32768).argmax())
                        if heard!=int(answer['text']) or not np.array_equal(
                                answer['display'],answer['frames'][-1]):
                            raise AssertionError('signal disagreement')
                        answers.append(answer['text'])
                        controls.append(int(o.decide(engine,cheap[j],sound,obs['word'],
                                                     reverse=touch).argmax()))
                        tones.append(int(o.acoustic(sound).argmax()))
                    receipts = exchange(p,answers)
                    if receipts!=answers or p.wait(timeout=15)!=0:
                        raise AssertionError('interaction failed')
                finally:
                    if p.poll() is None:
                        p.terminate()
        for j,idx in enumerate(ids):
            d = (j*7+3)%10
            expected = (int(data.target[idx]) + (d if j%2==0 else -d))%10
            trials.append(dict(index=int(idx),touch=touch,expected=expected,
                sent=int(receipts[j]),cheap=controls[j],tone_sensed=tones[j]==d))
    return dict(qt=info['version'],generation=int(bool(child)),mode='offline QTest mouse and touch / same 60 tasks per profile',
        physical_devices=0,backend=engine.backend,preset=preset,hia_calls=engine.calls,
        weights=o.signature(),trials=trials,dispatched=len(trials),
        tone_correct=sum(r['tone_sensed'] for r in trials),
        full_correct=sum(r['sent']==r['expected'] for r in trials),
        cheap_correct=sum(r['cheap']==r['expected'] for r in trials))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('--size',default='0.1B')
    p.add_argument('--native',action='store_true')
    p.add_argument('--worker',default='/usr/bin/python3')
    p.add_argument('--child',type=Path)
    a=p.parse_args()
    print(json.dumps(trial(a.root,a.size,a.native,a.worker,a.child),indent=1))
