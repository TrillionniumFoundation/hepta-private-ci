"""Questions-only inference. Frozen response bits are the sole main operation/digit source."""
from pathlib import Path
from collections import Counter
import sys, base64, zlib
sys.path.insert(0, str(Path(__file__).resolve().parent))
from protocol import (E, N, VERSIONS, ARMS, PARENT, CHILD, EDITS, PROTOCOL,
                      threads, need, pack, h, parse, save, show, open_view)
threads()
import numpy as np
C = E/'confluence'
sys.path.insert(0, str(C))
import panels
from reader import Readout, DecimalRead
pf = panels.d.pf

def models(folder):
    dense = parse((C/'DENSE.json').read_bytes())
    child = parse((C/'CHILD.json').read_bytes())
    forward = parse((C/'DESCENDANTS.json').read_bytes())
    expected = child['metadata']['target']
    need(expected == CHILD == forward['child'] == child['history']['joint'])
    need(dense['decoded'] == PARENT == forward['parent'] == child['history']['parent'])
    need(child['metadata']['parent'] == dense['manifest'])
    need(min(dense['min_margin']) > .90 and forward['legal_min'] > .90)
    need(max(dense['illegal_max'],forward['illegal_max']) < .01)
    p = Readout.open(folder/'decoded.u8')
    q = Readout((folder/'child.u8').read_bytes(), expected)
    delta = {(int(i),int(j)): (int(p.decisions[i,j]),int(q.decisions[i,j]))
             for i,j in zip(*np.where(p.decisions != q.decisions), strict=True)}
    need(delta == EDITS and p.decisions[3,46] == q.decisions[3,46] == 0)
    need(np.array_equal(p.numeric[:,:,5:],q.numeric[:,:,5:]))
    need(np.count_nonzero(p.array != q.array) == 13 and p.array[21,787,19] == 0
         and q.array[21,787,19] == 1)
    return {'parent':p, 'child':q}

def signs(folder):
    """Optional local check against the two original F32 score fields."""
    pair = models(folder)
    out = {}
    for label, file, doc in [('parent','logits.f32','DENSE.json'),
                              ('child','child.f32','DESCENDANTS.json')]:
        blob = (folder/file).read_bytes()
        need(h(blob) == parse((C/doc).read_bytes())['score'])
        a = np.frombuffer(blob, '<f4').reshape(32,1024,28)
        margin = float(abs(a[:24]).min())
        illegal = float(abs(a[24:]).max())
        need(margin > .90 and illegal < .01 and np.array_equal(a[:24] > 0,pair[label].array))
        out[label] = dict(field=pair[label].digest, logits=h(blob), margin=margin,
                          illegal=illegal, checked_bits=int(a[:24].size))
    return out

def old_head():
    # 'previous' in Readout holds the story_tier action head, not the revised comparator.
    image = parse((E/'story_frames/IMAGES.json').read_bytes())['revised']
    raw = zlib.decompress(base64.b64decode(image['data'],validate=True))
    need(h(raw) == image['weight'])
    ids, audit = panels.d.run(np.frombuffer(raw,'<f4').reshape(5,11,128))
    need(audit['weight'] == image['weight'] and np.array_equal(ids, panels.d.labels(pf.refined.rule2)))
    return ids, image['weight']

def inspect(record, plan, arm, failure):
    answer, _, log = record
    if answer is not None:
        return 'answered'
    if not plan.events:
        return 'no_plan'
    if len(plan.events) > 1 and arm == 'single':
        return 'multi_disabled'
    need(log)
    if log[-1][2] == 'stop':
        return 'stop'
    return 'numeric' if failure else 'screen'

def replay(model, plans, ids, arm):
    # Reuse the frozen executor. Observe numerical failure even on cache hits.
    cell = DecimalRead(model)
    events, reasons = [], []
    class Observed(dict):
        def __getitem__(self, key):
            result = super().__getitem__(key)
            self.rejected = result is None
            return result
    cache = Observed()
    for plan in plans:
        cache.rejected = False
        row = pf.execute(cell, cache, plan, ids, arm)
        reasons.append(inspect(row,plan,arm,cache.rejected))
        events.append(row)
    info = dict(distinct_numbers=len(cache), numeric_null=sum(v is None for v in cache.values()),
                commands=sum(len(row[2]) for row in events), reasons=dict(Counter(reasons)),
                stream=h(pack(events)), reject_stream=h(pack(reasons)))
    return dict(events=events, reasons=reasons), info

def compute(weights, texts):
    pair = models(weights)
    revised, coefficient = old_head()
    parser = pf.old.Roles()
    full = [pf.f.shared(t, parser) for t in texts]
    prior = [pf.refined.refine(t) for t in texts]
    info = {}
    streams = {}
    for name in VERSIONS:
        model = pair[name]
        # Do not alter the source call or substitute the diagnostics for the main.
        primary = panels.predict(model, {'panel':texts})['panel']
        for arm in ARMS:
            key = name+'_'+arm
            diagnostic = arm == 'revised'
            observed, report = replay(model, prior if diagnostic else full,
                                     revised if diagnostic else model.decisions, arm)
            if arm == 'main':
                need(pack(primary) == pack(observed['events']))
                observed['events'] = primary
            report['field'] = model.digest
            streams[key], info[key] = observed, report
    need(streams['parent_revised'] == streams['child_revised'])
    plans = [[p.name, [[int(i),int(j)] for i,j,_,_ in p.events]] for p in full]
    touched = [bool(set(map(tuple,slots)) & EDITS.keys()) for _,slots in plans]
    changes = [a[2] != b[2] for a,b in zip(streams['parent_main']['events'],
                                      streams['child_main']['events'], strict=True)]
    need(all(not changed or seen for changed,seen in zip(changes,touched,strict=True)))
    need(all(a == b or changed for a,b,changed in zip(streams['parent_main']['events'],
                                      streams['child_main']['events'], changes, strict=True)))
    meta = dict(arms=info, revised_f32=coefficient, plans=h(pack(plans)),
                primary_agreement=True, touched=sum(touched), changed_actions=sum(changes),
                clock_calls_per_initialization=parser.calls)
    return dict(streams=streams, plans=plans), meta

def predict(weights, folder):
    ticket, texts = open_view(folder)
    need(not (folder/'SEALED.json').exists() and not (folder/'events.json').exists())
    result, meta = compute(weights, texts)
    # No answer or reference file is opened here.
    seal = dict(protocol=PROTOCOL, n=N, ticket=h(pack(ticket)), questions=ticket['questions'],
                lock=ticket['lock'], response=save(folder/'events.json', result), **meta)
    digest = save(folder/'SEALED.json', seal)
    return dict(sha256=digest, report=seal)

if __name__ == '__main__':
    _, folder, source = sys.argv
    show(predict(Path(folder), Path(source)))
