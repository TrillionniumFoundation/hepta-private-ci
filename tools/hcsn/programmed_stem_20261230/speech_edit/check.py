"""Cross-reader diagnostics, transfer gate, filter identities and byte-level rollback."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from speech_edit import Branch, ledger, PIN
from speech_edit.edit import (HERE, ENGINE, TARGETS, NORMAL, PARENT, DIRECT,
                              render, parameters, check, digest, coefficients, base)
from speech_edit.select_v2 import pack, margin, best, sources
from audio_v2 import transfer
import audio_cell as v1


V1 = {'audio_weights.json':'e1f166207acf5fbe44a047f0bada30e8a35b2bc25dff188b2c6d14bdbe7c4150',
      'audio_cell.py':'9d3724b2460fea10a10961926ae39c90811ce82daaa8dcb7f02ce606a6557392',
      'AUDIO_LOCK.json':'9ab426fbcd064e432ebdc8c3a9b9f48ee8543e9d0a4f9c751ae710ea5fa68d61'}
ARMS = ('full','raw','attention')


def verify():
    doc = ledger()
    check(doc['sources']==sources())
    check([best(doc['margins'][str(d)]) for d in TARGETS]==doc['selected'])
    for f,pin in V1.items():
        check(digest(ENGINE/f)==pin)
    check(v1.stamp()==json.loads(v1.LOCK.read_bytes())['sources'])
    for arm in ARMS:
        v1.parameters(arm)
    return doc


def pcm_hash(rows):
    return sha256(b''.join(len(w).to_bytes(2,'big')+w.tobytes() for w in rows)).hexdigest()


def summarize(scores):
    check(scores.shape==(10,10) and np.isfinite(scores).all())
    check(np.all(np.diff(np.sort(scores,axis=1)[:,-2:],axis=1)>0))
    pred = scores.argmax(1)
    return dict(predictions=pred.tolist(),correct=int((pred==np.arange(10)).sum()),
                target_margins=[margin(scores[d],d) for d in TARGETS])


def evaluate(rows):
    x,n = pack(rows)
    scores = {'v2':transfer.logits(x,n)}
    scores.update({'v1_'+arm:v1.logits(x,n,arm) for arm in ARMS})
    return {name:summarize(s) for name,s in scores.items()}


def filters(cfg):
    # Theoretical notch and unity-DC checks on the wet path, before crossfading.
    poles,zeros,dc = [],[],[]
    for digit in (7,9):
        for f,width,*_ in cfg[str(digit)]['shapes']:
            for _,scale,_ in cfg['development']+cfg['crossed']:
                r,c,g = coefficients(f*scale,width*scale)
                def response(z):
                    return g*(1-c*z+z*z)/(1-r*c*z+r*r*z*z)
                poles.append(float(r))
                zeros.append(float(abs(response(np.exp(-2j*np.pi*f*scale/base.RATE)))))
                dc.append(float(abs(response(1.)-1)))
    check(min(poles)>0 and max(poles)<1 and max(zeros)<1e-12 and max(dc)<1e-12)
    return dict(cases=len(poles),max_radius=max(poles),max_notch_residual=max(zeros),
                max_dc_error=max(dc))


def rollback(reference,versions):
    branch = Branch()
    denied = 0
    rows = {}
    state = branch.state
    for name in ('direct','selected'):
        old = state
        state = branch.change(state,name)
        current = [branch.synthesize(d) for d in range(10)]
        check(all(np.array_equal(a,b) for a,b in zip(current,versions[name])))
        for token,to in ((old,'parent'),(state,'unknown'),(state,name),
                         (state,'selected' if name=='direct' else 'direct')):
            try:
                branch.change(token,to)
            except ValueError:
                denied+=1
                check(branch.state==state)
            else:
                raise AssertionError('invalid checkout allowed')
        state = branch.change(state,'parent')
        restored = [branch.synthesize(d) for d in range(10)]
        check(all(np.array_equal(a,b) for a,b in zip(restored,reference)))
        rows[name] = dict(restored_matches=10,restored_sha256=pcm_hash(restored),state=state)
    return dict(branches=rows,rejected_transitions=denied)


def compare(trials,name):
    changes = {}
    passes = True
    any_loss = False
    for condition,trial in trials.items():
        a,b = trial['parent']['scores'],trial[name]['scores']
        changes[condition] = {}
        for arm in a:
            old,new = a[arm]['predictions'],b[arm]['predictions']
            wins = [d for d in range(10) if old[d]!=d and new[d]==d]
            losses = [d for d in range(10) if old[d]==d and new[d]!=d]
            changes[condition][arm] = dict(gained=wins,lost=losses)
            strict = condition=='normal' and arm in ('v2','v1_full')
            passes &= (len(wins)-len(losses)>=int(strict))
            any_loss |= bool(losses)
    return dict(by_condition=changes,passes_counts=passes,any_digit_regressed=any_loss,
                passes_all=passes and not any_loss)


def run():
    doc = verify()
    cfg = parameters()
    filters_report = filters(cfg)
    choices = {'parent':PARENT,'direct':DIRECT,'selected':tuple(doc['selected'])}
    conditions = {'normal':NORMAL,'low_pitch_high_formants':tuple(cfg['crossed'][0]),
                  'high_pitch_low_formants':tuple(cfg['crossed'][1])}
    trials = {}
    for situation,c in conditions.items():
        values = {name:[render(d,indices,c) for d in range(10)] for name,indices in choices.items()}
        parent = values['parent']
        trials[situation] = {}
        for name,rows in values.items():
            check(all(len(a)==len(b) for a,b in zip(rows,parent)))
            changed = [d for d in range(10) if not np.array_equal(rows[d],parent[d])]
            check(changed==[d for d,idx in zip(TARGETS,choices[name]) if idx>=0])
            scores = evaluate(rows)
            if situation=='normal':
                check(scores['v2']['target_margins']==
                      [doc['margins'][str(d)][idx+1][0] for d,idx in zip(TARGETS,choices[name])])
            trials[situation][name] = dict(pcm_sha256=pcm_hash(rows),changed_digits=changed,scores=scores)
        if situation=='normal':
            check(pcm_hash(parent)=='06dad89df27517581bd56df28289f81a40e7fa4d5cd0aad5b3a1a94e7f2f50ee')
            recovery = rollback(parent,values)
    gate = {name:compare(trials,name) for name in ('direct','selected')}
    check(verify()==doc)
    return dict(schema='hepta.digit.local-edit.transfer.v1',selected_sha256=PIN,
                verification_sha256={**V1,'speech_edit/check.py':digest(HERE/'check.py'),
                                     'speech_edit/__init__.py':digest(HERE/'__init__.py')},
                numpy=np.__version__,targets=TARGETS,versions=choices,conditions=conditions,
                trials=trials,gates=gate,rollback=recovery,wet_filter=filters_report,
                v1_used_for_selection=False,readers_share_training_examples=True,
                independent_human_ratings=0,production_adoption=False,audio_files_written=0)


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2,allow_nan=False))
