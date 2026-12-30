"""Score exactly 19 x 12 fixed choices. No new sensory data or search outside this set."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import numpy as np
from choose import HERE,MODES,E,options,check,freeze,pack,key
from knowledge_distill.compress import compress,D,quant

SELECTION = '5ca29b27b135e43213b497ce8ab77beec70e118c1ed63c00c558aa238739100c'
PINS = {'rehearsal/path.py':'a7c421f534a281a7d8d5361a76214213f1099a4ef911de7537fb197c0fa16684',
        'rehearsal/PATH.json':'f7717c6b6e91e6a695356ce58b339c55d368f3cd76d43417c7c590af1b973d3d',
        'rehearsal/prefix_grid.py':'c75c4ca7c0fac224040fbf2323586af30af1af141f511dac81d7eedb09d583b8',
        'sensor_tiers/scan.py':'0f99eaa5e9ff3b69e6ccc6bbcfba4e063b2a8b34595fd5ab9740e1fee387cb18'}


def readout(x,full,ids,extra):
    base = E.scores(x,*E.table(full,ids,[]))
    w,y = full
    pred = [E.leaders(base)]
    for j in extra[1:]:
        trial = base.copy()
        trial[:,y[j]] = np.maximum(trial[:,y[j]],x@w[j])
        # Independent full recomputation. No cross-candidate cache for the check.
        check(np.array_equal(trial,E.scores(x,*E.table(full,ids,[j]))),'one extra key')
        pred.append(E.leaders(trial))
    return np.stack(pred)


def flows(x):
    before = x[0,0]
    return np.stack([np.sum(x&~before,-1),np.sum(before&~x,-1)],axis=-1)


def sensor_flows(z,gold):
    win = z==gold
    return np.stack([np.sum(win&~win[0],1),np.sum(win[0]&~win,1)],axis=-1)


def panel(votes,meta):
    from orbit_field import select_child as S
    from rehearsal.prefix_grid import grade
    y = np.asarray([m[0] for m in meta])
    p,o,v = votes
    correct,harms,sensors,valid = grade(votes,meta)
    actual = []
    add_drop = []
    for idx,ctl in enumerate(S.CONTROLS):
        perm = S.placement(meta,ctl)
        a,b,c = [perm[m] for m in MODES]
        agree = (p[:,None,a]==o[None,:,b])&(p[:,None,a]==v[0,c])&(v[0,c]>=0)
        matched = agree&((y[a]==v[0,c])&(y[b]==v[0,c])&(y[c]==v[0,c]))
        wrong = agree&~matched
        check(np.array_equal(wrong.sum(-1),harms[:,:,idx]),'wrong control')
        if idx==0:
            check(ctl=='aligned' and np.array_equal(correct,matched.sum(-1)),'correct control')
            aligned_flow = flows(matched)
        add_drop.append(flows(wrong))
        actual.append(wrong.sum(-1))
    individual = [sensor_flows(z,y) for z in votes]
    false_flow = np.sum(add_drop,axis=0)
    return correct,harms,sensors,valid,aligned_flow,false_flow,individual


def run(archive,data):
    raw = (HERE/'SELECTION.json').read_bytes()
    check(sha256(raw).hexdigest()==SELECTION and pack(freeze(archive))==raw,'selector')
    selected = json.loads(raw)
    rows = options()
    for f,pin in PINS.items():
        check(sha256((HERE.parent/f).read_bytes()).hexdigest()==pin,'score source')
    from sensor_tiers.scan import data_panels
    from rehearsal.path import read_probes
    from orbit_field import select_child as S
    full,ids,_,_ = compress(archive)
    probes = read_probes()
    probe_loss = {}
    for k,m in enumerate(MODES):
        synthetic = probes[:,k].reshape(20,384).astype('i8')
        pred = readout(synthetic,full[m],ids[m],rows[m])
        probe_loss[m] = sensor_flows(pred,np.tile(np.arange(10),2))[:,1]
    groups,_ = data_panels(data)
    check([len(meta) for _,meta in groups]==[500,480,480,240],'four panels')
    cases = [r for batch,_ in groups for r in batch]
    drives = (D.pen(np.stack([r.pen for r in cases])/50.-1),
              D.optical(np.stack([r.optical for r in cases])),D.voice([r.voice for r in cases]))
    votes = [readout(quant(D.field(x,'full')),full[m],ids[m],rows[m])
             for x,m in zip(drives,MODES,strict=True)]
    used = {v[2] for _,meta in groups for v in meta}
    xy,gold = D.pen_cell.read_rows(data,'test')
    extra = sorted(set(range(len(gold)))-used)
    check(len(used)==1700 and len(extra)==1798,'complement')
    input_pen = quant(D.field(D.pen(xy[extra]),'full'))
    left = readout(input_pen,full['pen'],ids['pen'],rows['pen'])
    remainder = sensor_flows(left,gold[extra])
    base = int(np.sum(left[0]==gold[extra]))
    check(base==1267,'remainder anchor')
    panels = []
    offset = 0
    for _,meta in groups:
        panels.append(panel([u[:,offset:offset+len(meta)] for u in votes],meta))
        offset += len(meta)
    check(offset==1700,'coverage')
    old = json.loads((HERE.parent/'rehearsal/PATH.json').read_bytes())
    parent = [[int(a[0,0]),h[0,0].tolist(),s[0,0].tolist()] for a,h,s,*_ in panels]
    check(parent==old['parent'],'parent')
    # A row contains grouped changes only. No participant features or identifiers.
    score = {}
    for p in range(19):
        for o in range(12):
            mask = [p,o,0]
            readings = []
            gross = np.zeros((4,2),dtype=np.int64)
            passes = []
            for a,h,s,ok,af,ff,one in panels:
                readings.append([int(a[p,o]-a[0,0]),(h[p,o]-h[0,0]).tolist(),
                                 (s[p,o]-s[0,0]).tolist()])
                gross += np.array([af[p,o],ff[p,o],one[0][p],one[1][o]])
                passes.append(bool(ok[p,o]))
            probe = sum(int(probe_loss[m][j]) for j,m in zip(mask,MODES,strict=True))
            path = all(selected['profiles'][m][j]['valid'] for j,m in zip(mask,MODES,strict=True))
            score[key([p,o])] = [readings,gross.tolist(),remainder[p].tolist(),probe,path]
            check(all(passes)==all(da>0 and max(dh)<=0 and min(ds)>=0
                                    for da,dh,ds in readings),'joint rule')
    for name in ('path','path_optical','panel','panel_optical','probe','remainder'):
        _,pm,om = old['selections'][name]
        check(pm.bit_count()<=1 and om.bit_count()<=1,'existing single(s)')
        p,o = pm.bit_length(),om.bit_length()
        d = old['detail'][name]
        check(d['panels']==[[int(a[p,o]),h[p,o].tolist(),s[p,o].tolist()] for a,h,s,*_ in panels],
              'old comparison '+name)
        check(d['remainder']==base+int(remainder[p,0]-remainder[p,1]),'extra')
    return dict(schema='hepta.rehearsal-null.counts.v1',selection=SELECTION,
        pins=PINS,parent=parent,controls=list(S.CONTROLS),baseline_remainder=base,
        cases=score,real_data_previously_seen=True,authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    sys.stdout.buffer.write(pack(run(Path(sys.argv[1]),Path(sys.argv[2]))))
