"""Replay each four-event prefix from the real first-drive weights using CPU HIA."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import resource
import tempfile
from time import perf_counter_ns

import numpy as np

from tools.hcsn.internal_edit_20261228.local import Local
from tools.hcsn.device_readout_20261228.device import panel_input
from tools.hcsn.renewal_evidence_20261228.native_dense import NativeAffine
from tools.hcsn.renewal_evidence_20261228.native_fields import Fields
from tools.hcsn.clock_20261228.bridge import Clock

Q = 1<<24
F = 1<<29
B,D,L = 11,1024,24
PARENT = 'd3968a3fe59cae347683c3e441c0467b9b0d0de8e66408de8850ff232b1c2a66'
PROTOCOL = {
    'FREEZE.md':'4280d3229db633befe6426a69d6c77327c7c4b74ef07abdf290010c7655f0c9a',
    'panel.json':'949923c50c96d23fbca57347405a540e350f7c66589a70d3e0b6508e3604e67b',
    'native.json':'8ac8cccb7a887bba321080165fdfd02577a3146add1bca9b994ebbe5849d367b',
}
ORIGINALS = {
    'owner_tick_20261228/successor.py':'1eb34286ff6af5e873831e03141dc1f8928244fb5247ce4c78a1c2fd4fba98d3',
    'owner_tick_20261228/control.rs':'aba406052f14fd932641386dcbc6aa2df51360d3448416a073f1f83e0bb21809',
    'owner_tick_20261228/edit.hepta':'2516803bca81ee3c27740418f7f560679cdd2c6a844c45f69c43fdf6229a5d49',
    'device_readout_20261228/device.py':'938ecc51a606fe135747295d00eb47f898f33f9e1107bd7595740111d6729a81',
    'rust_consume_20261228/model.rs':'ddd9516fab87176e6e6d0999279870043476b8f11fcb2ddc51dd32f84e4b3178',
    'renewal_evidence_20261228/q24_gemv.hepta':'8ba9af8001591d6a7bde9411e2f6b07f49ebfe9144e086c1bf9edd1faf036f69',
    'renewal_evidence_20261228/q27_layers.hepta':'1eac11a39a849c491d94520b3ab616dc22fe227d10d6d8de1fac56d8715be023',
    'clock_20261228/q29_stream.hepta':'e6de36e6317f668e8da7323ec493d32a40d965ded8dfc696e508ac8c08f28435',
}
HEADS = ['PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN']


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(a):
    return sha256(a.read_bytes() if isinstance(a,Path) else a.tobytes()).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def inputs(repo):
    base = repo/'research/hcsn_owner_tick_20261228'
    source = repo/'tools/hcsn'
    for directory,record in [(base,PROTOCOL),(source,ORIGINALS)]:
        for name,h in record.items():
            require(digest(directory/name)==h,name)
    panel = [r for r in read(base/'panel.json') if not r.get('missing')]
    require(len(panel)==B and len({t['repo'] for t in panel})==B and
            all(len(t['y'])==16 and set(t['y'])<={0,1} for t in panel), 'tasks')
    m = next(r for r in read(base/'native.json')['results'] if r['size']=='0.1B')
    require(m['base']==PARENT and len(m['rows'])==5,'parent or patches')
    return panel,m


def quant(x):
    require(np.isfinite(x).all() and np.abs(x).max()<=8,'quantizer')
    return np.rint(x.astype(np.float64)*Q).astype('<i8')


def lane0(task, end):
    # Zero the unrevealed suffix before invoking the upstream vector API.
    data = task['y'][:end]+[0]*(16-end)
    raw = panel_input([data]*8)[0][0,end-4:end]
    idx = np.arange(end-4,end)
    obs = np.column_stack([2*np.array(data[end-4:end])-1,idx%3-1,2*(idx%2)-1,(idx%5==0)])
    fees = (3*idx[:,None]+7*np.arange(4))%17/16.
    legal = ((idx[:,None]+np.arange(4))%3!=0) & (idx[:,None]%7!=0)
    u = np.column_stack([obs,abs(obs),fees,legal]).astype('<f4')
    independent = np.column_stack([u,np.sqrt(1-u*u)])
    require(np.array_equal(raw,independent),'lane zero')
    return quant(raw)


def verify_model(model, target, patches):
    head = {}
    prefix = sha256()
    for name in model.tensors:
        value = model.weight(name)
        if name.startswith('heads.'):
            head[name]=value
        else:
            prefix.update(value.data)
    require(len(model.used)==208 and model.modified=={'blocks.0.drive.weight'},'source coverage')
    require(list(head)==['heads.'+name+'.'+key for name in HEADS for key in ('weight','bias')],'order')
    def full(patch=None):
        acc=prefix.copy()
        for name,t in head.items():
            if patch is not None and name.startswith('heads.PRED.'):
                t=t.copy()
                t[0]=patch[-1] if name.endswith('bias') else patch[:-1]
            acc.update(t.data)
        return acc.hexdigest()
    require(full()==PARENT,'real first layer or serialization order')
    for s,row in enumerate(target['rows']):
        p=patches/f'0.1B.s{s}.f32'
        require(row['successes']==s and digest(p)==row['patch'] and p.stat().st_size==4100,'patch')
        require(full(np.fromfile(p,dtype='<f4'))==row['weight_sha256'],'candidate identity')
    model.used.clear()
    model.modified.clear()
    return prefix.hexdigest(),head


def execute(args):
    end = args.end
    panel,target = inputs(args.repo)
    q = np.array([lane0(t,end) for t in panel])
    prior = None
    if end==4:
        carry = np.full((B,L,D,2),F//2,dtype='<i8')
    else:
        prior = read(args.work/f'commit{end-4}.json')
        p=args.work/f'state{end-4}.npy'
        require(prior['end']==end-4 and prior['state_file']==digest(p),'state pin')
        carry = np.load(p,allow_pickle=False)
    require(carry.shape==(B,L,D,2) and carry.dtype=='<i8' and 0<=carry.min()<=carry.max()<=F,'state')
    previous=[digest(x) for x in carry]
    if prior:
        require(previous==prior['state_sha256'],'reopen')
    times=perf_counter_ns()
    keys = args.repo/'research/hcsn_internal_edit_20261228/build.jsonl'
    pin=next(r for r in map(json.loads,keys.read_text().splitlines()) if r['size']=='0.1B')
    with tempfile.TemporaryDirectory(dir=args.work) as tmp:
        native = NativeAffine(tmp)
        fields = Fields(tmp)
        stream = Clock(tmp,args.runtime,False)
        with Local(args.models/'0.1B',args.installed/'0.1B',pin['manifest']) as model:
            require(model.identity==pin['parent'] and model.cfg.width==D and model.cfg.layers==L,'base')
            prefix, heads = verify_model(model,target,args.patches)
            if end==4:
                np.savez(args.work/'heads.npz',**heads)
            else:
                require(prior['heads']==digest(args.work/'heads.npz'),'head archive')
            def linear(data,name):
                return native.linear(data,*model.pair(name))
            h=linear((q/Q).astype('<f4'),'input_projection')
            extrema=np.zeros(3)
            history=[[sha256() for _ in range(4)] for _ in panel]
            for j in range(L):
                root='blocks.'+str(j)+'.'
                z=np.array([[fields.rms(x) for x in row] for row in h])
                features=np.stack([linear(z,root+k) for k in ('drive','time','gate')],axis=-1)
                extrema=np.maximum(extrema,np.max(abs(features),axis=(0,1,2)))
                mixed=[]
                for r in range(B):
                    states=stream.window(features[r],carry[r,j]/F)
                    carry[r,j]=states[-1,:,:2]
                    for t in range(4):
                        history[r][t].update(states[t,:,:2].tobytes())
                    mixed.append(states[:,:,2]/F)
                out=linear(np.asarray(mixed),root+'out')
                h=np.array([[fields.residual(a,b,model.cfg.effective_residual_scale) for a,b in zip(u,v)]
                            for u,v in zip(h,out)])
            require(model.used==set(model.tensors)-set(heads) and model.modified=={'blocks.0.drive.weight'},
                    'incomplete body')
    hq=quant(h)
    trace=[[h.hexdigest() for h in row] for row in history]
    require([row[-1] for row in trace]==[digest(s) for s in carry],'state order')
    require(native.macs+native.rows==B*4*native.once and native.rows==B*4*(4*L+1)*D
            and stream.calls==B*L,'counts')
    statefile=args.work/f'state{end}.npy'
    np.save(statefile,carry,allow_pickle=False)
    np.savez(args.work/f'body{end}.npz',q=q,h=hq)
    result=dict(end=end,positions=[end-3,end],repo_order=[r['repo'] for r in panel],
                generation=1 if end<=8 else 2, parent=PARENT,body_sha256=prefix,
                script=digest(Path(__file__)),parent_manifest=pin['parent'],drive_install=pin['manifest'],
                heads=digest(args.work/'heads.npz'),previous_state_sha256=previous,frame_hashes=trace,
                state_sha256=[digest(s) for s in carry],state_file=digest(statefile),
                q24_macs=native.macs,q24_rows=native.rows,stream_calls=stream.calls,
                state_pairs=B*4*L*D, extrema=extrema.tolist(),inputs=digest(q),hidden=digest(hq),
                builds=dict(stream=stream.build,affine=native.report,layers=fields.reports['q27_layers']),
                initial_commit=None if not prior else digest(args.work/f'commit{end-4}.json'),
                max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                elapsed_ns=perf_counter_ns()-times)
    with (args.work/f'meta{end}.json').open('x') as fp:
        json.dump(result,fp,sort_keys=True)
    print(json.dumps(dict(end=end,body=prefix,elapsed_ns=result['elapsed_ns'])))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in ('repo','runtime','models','installed','patches','work'):
        parser.add_argument(key,type=Path)
    parser.add_argument('end',type=int,choices=(4,8,12,16))
    execute(parser.parse_args())
