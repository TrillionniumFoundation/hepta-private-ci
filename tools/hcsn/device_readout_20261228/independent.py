"""CPU-only independent verifier. Never imports or executes the submitted device job."""
import argparse
import ast
import base64
from collections import Counter,defaultdict
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import re
import zlib

import numpy as np

SIZES = {
    '0.1B':(1024,24,100824092,
            'bb307e26b71aea479d9a191ad026d41e551d2d4a878eb94d1ebcfff2562636ae',
            'e61422e3eba29f1780dbddf0890522f90811d876a803ded4efe75cf68edf7861'),
    '0.5B':(2048,30,503687196,
            'd28185f4e1324b7e029e47f9ee3a74fb46e6d79cef5dcabaf76d126deca7d527',
            'cb2c515250ed8705c5532109b994f1767005dc151f170ad4e851f66fe9aff8c8'),
    '1B':(2560,38,996692508,
          'e80302402571870144f07a384b2a02f950200b323f6460ea71a036df788505f9',
          'ce041e3aad76c89d3f147b5d6e5a8eb6516ce66b4389fea042097f1cd610de0e')}
FROZEN = 'd211952f8e68b2fb744a0fd5c3026d2499e647bfc9ea3ce582102a81bd413771'
LEXICON = 'cf632776bbc860cd47a7c5a59ca8b56a170b1fb38891e2d4ac262cfb8c37d91d'
HEADS = ('PERC','MEM','PRED','CTRL','VERIFY','ACT','LEARN')


def require(condition,msg):
    if not condition:
        raise ValueError(msg)


def digest(a):
    return sha256(a if isinstance(a,bytes) else a.tobytes(order='C')).hexdigest()


def aggregated(d):
    h = sha256()
    for name in sorted(d):
        h.update(f'{name}={d[name]}\n'.encode('ascii'))
    return h.hexdigest()


def checked(path,expected):
    data = path.read_bytes()
    require(digest(data)==expected,'source mismatch '+str(path.name))
    return data


def literals(raw,items):
    result = {}
    for node in ast.parse(raw).body:
        if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
            k = node.targets[0].id
            if k in items:
                require(k not in result,'duplicate literal')
                result[k] = ast.literal_eval(node.value)
    require(result.keys()==set(items),'missing constants')
    return result


def vocabulary(blob):
    groups = ('BANK','FOOD','AUTO','TRAVEL')
    source = literals(blob,['SEED',*groups])
    # Integer half steps avoid staging the production event tensor.
    coeff = defaultdict(lambda:[0,0,0,0])
    for i,label in enumerate(groups):
        rows = source[label]
        require(len(rows)==15,'domain')
        for parts in [(source['SEED'][i],'','')]+[row[1:] for row in rows]:
            seen = set()
            for raw,delta in zip(parts,(2,1,-6),strict=True):
                for word in raw.split('|'):
                    if word:
                        k = ' '.join(re.findall('[a-z0-9]+',word.lower()))
                        require(bool(k) and k not in seen,'ambiguous word')
                        seen.add(k)
                        coeff[k][i] += delta
    names = sorted(coeff)
    require(len(names)==733,'address count')
    v = np.asarray([coeff[k] for k in names],dtype='<f4')*.5
    alphabet = [-6.,-3.,0.,.5,1.,1.5,2.]
    labels = np.array([[alphabet.index(s) for s in row] for row in v],dtype='u1')
    return names,v,labels


def inputs(panel):
    require(len(panel)>=8,'short panel')
    x = np.empty((8,16,32),dtype='<f4')
    y = []
    runs = set()
    for i,s in enumerate(panel[:8]):
        require(len(s['y'])>=16 and len(s['t'])==len(s['run_ids'])==len(s['y']),'workflow length')
        require(all(a<b for a,b in zip(s['t'][:15],s['t'][1:16])),'time order')
        y.append(s['y'][:16])
        for t,v in enumerate(y[-1]):
            require(type(v) is int and v in (0,1),'non-binary outcome')
            rid = s['run_ids'][t]
            require(rid not in runs,'repeated run')
            runs.add(rid)
            obs = [1 if v else -1,(-1,0,1)[(i+t)%3],(-1,1)[t%2],int(t%5==0)]
            costs = [(i+3*t+k*7)%17/16 for k in range(4)]
            legal = [int(t%7!=0 and (i+k+t)%3!=0) for k in range(4)]
            signal = obs+list(map(abs,obs))+costs+legal
            x[i,t] = signal+[math.sqrt(1-z*z) for z in signal]
    require(np.array_equal(abs(x[:,:,:4]),x[:,:,4:8]),'observation bits')
    norm = np.max(np.abs((x.astype(float)**2).sum(axis=2)-16.))
    require(norm<1.e-6,'non-unit paired feature')
    info = dict(repositories=len({s['repo'] for s in panel[:8]}),streams=8,
                unique_runs=len(runs),binary_ones=sum(sum(a) for a in y),
                constant_prefixes=sum(len(set(a))==1 for a in y),
                legal_count=np.bincount(x[:,:,12:16].sum(axis=-1).astype(int).ravel(),minlength=5).tolist(),
                cost_levels=len(np.unique(x[:,:,8:12])),norm_error=float(norm),input_sha256=digest(x))
    return x,y,info


def verify_job(path,code,kit):
    raw = path.read_bytes()
    info = literals(raw,['pins','cu'])
    require(info['cu'].encode()==(code/'forward.cu').read_bytes(),'CUDA mismatch')
    # Reproduce the packaging order directly from disk. No eval/import of the submitted text.
    offline = (kit/'hcsn.py').read_text()
    nodes = {n.name:n for n in ast.parse(offline).body if isinstance(n,ast.FunctionDef)}
    lines = offline.splitlines(keepends=True)
    pieces = [(code/'emit.py').read_text()]
    for k in ('encode','normalize','proposals','renewal','levels'):
        node = nodes[k]
        pieces.append(''.join(lines[node.lineno-1:node.end_lineno]))
    pieces.extend([(code/'device.py').read_text(),'pins = '+repr(info['pins']),
                  'cu = '+repr(info['cu']),'print(json.dumps(run(pins,cu),allow_nan=False),flush=True)'])
    require(('\n'.join(pieces)+'\n').encode()==raw,'job mismatch')
    return info['pins'],digest(raw)


class Reader:
    def __init__(self,models,edits,size,names,coeff):
        self.root,self.edits = models/size,edits/size
        self.d,self.depth,self.count,m,b = SIZES[size]
        manifest = json.loads(checked(self.root/'manifest.json',m))
        body = json.loads(checked(self.edits/'body.json',b))
        require((body['preset'],body['parent'],body['width'],body['layers'])==(size,m,self.d,self.depth),
                'model lineage')
        require(body['vocabulary']==names and body['lexicon_sha256']==digest(coeff),'semantic target')
        self.tensors = {row['name']:row for row in manifest['tensors']}
        require(len(self.tensors)==len(manifest['tensors'])==8*self.depth+16,'tensor count')
        self.layers = {r['block']:r for r in body['edited']}
        require(len(self.layers)==len(body['edited'])==self.depth,'all layer count')
        self.factor = np.load(self.edits/'factors.npy',allow_pickle=False)
        require(self.factor.shape==(4,self.d) and self.factor.dtype=='<f4' and
                digest(self.factor)==body['factors_sha256'],'factor')
        self.parent,self.alt,self.active = {},{},{}
        self.files = set()
        self.scalars = 0
        self.changed = 0
        self.chunk_count = manifest['counts']['chunks']

    def read(self,name):
        spec = self.tensors[name]
        require(name not in self.active,'duplicate read')
        values = np.empty(spec['numel'],dtype='<f4')
        i = 0
        for chunk in spec['chunks']:
            file = chunk['file']
            require(re.fullmatch(r'chunk_[0-9]{8}\.npy',file) and file not in self.files,'chunk path')
            self.files.add(file)
            raw = checked(self.root/file,chunk['sha256'])
            block = np.load(BytesIO(raw),allow_pickle=False)
            require(block.dtype=='<f4' and block.shape==(chunk['count'],) and
                    i==chunk['offset'] and np.isfinite(block).all(),'chunk format')
            values[i:i+len(block)] = block
            i += len(block)
        require(i==len(values),'short tensor')
        self.scalars += i
        values.shape = spec['shape']
        self.parent[name] = digest(values)
        require(self.parent[name]==spec['payload_sha256'],'physical parent')
        if name in self.layers:
            entry = self.layers[name]
            j = int(name.split('.')[1])
            require(entry['name']==f'drive_{j:02d}.npy' and entry['pre']==self.parent[name],'parent drive')
            actual = np.load(self.edits/entry['name'],allow_pickle=False)
            require(actual.shape==values.shape==(self.d,self.d) and actual.dtype=='<f4','drive shape')
            for row in range(8):
                delta = self.factor[row//2] if row%2==0 else -self.factor[row//2]
                require(np.array_equal((values[row::8]+delta).view('<u4'),actual[row::8].view('<u4')),
                        'factor and physical image')
            self.alt[name] = digest(actual)
            require(self.alt[name]==entry['post'],'drive identity')
            changed = int(np.count_nonzero(actual!=values))
            require(changed==entry['changed'],'coordinate count')
            self.changed += changed
            if j==0:
                values = actual
        self.active[name] = digest(values)
        return values

    def affine(self,x,name):
        w = self.read(name+'.weight')
        b = self.read(name+'.bias')
        return (x.reshape(-1,x.shape[-1])@w.T+b).reshape(*x.shape[:-1],len(w))

    def facts(self):
        first = 'blocks.0.drive.weight'
        require(self.scalars==self.count and len(self.files)==self.chunk_count and
                self.active.keys()==self.tensors.keys() and self.alt.keys()==self.layers.keys(),'coverage')
        require([k for k in self.active if self.parent[k]!=self.active[k]]==[first],'active set')
        return dict(parameters=self.scalars,layers=self.depth,tensors=len(self.active),base=aggregated(self.parent),
                    drives=aggregated(self.alt),first=self.active[first])


def evolve(drive,clock):
    # Center the states on their instantaneous equilibria before applying the triangular flow.
    depth = np.maximum(0.,.825-drive)
    z = np.exp(-depth)
    gap = -np.expm1(-depth)
    ca = gap**2*((469./2474.)*(2.+z)+(2944./11133.)*(3.+z*(2.+z)))
    ca = np.clip(ca-(640./3711.)*(gap-depth*(z*z)**2),0.,1.)
    put = np.clip(np.exp(-3.*depth)*(1.+3.*depth),0.,1.)
    hit = np.where(drive>.825,1.-.375*np.exp(2.*np.minimum(.825-drive,0.)),(.625+.5*depth)*(z*z))
    tau = .05+.95/(1.+np.exp(-clock))
    rate = .5+hit
    u_star = .5/rate
    b_star = (3.*ca+9.*put+4.*u_star*hit)/16.
    v = (rate-.75)*tau
    ratio = np.ones_like(v)
    np.divide(-np.expm1(-v),v,out=ratio,where=v!=0.)
    rb,ru = np.exp(-.75*tau),np.exp(-rate*tau)
    mix = .1875*hit*tau*rb*ratio
    b = u = np.full_like(drive[:,0],.5)
    values = np.empty_like(drive)
    for j in range(drive.shape[1]):
        residual = u-u_star[:,j]
        b = b_star[:,j]+(b-b_star[:,j])*rb[:,j]+mix[:,j]*residual
        u = u_star[:,j]+residual*ru[:,j]
        values[:,j] = b
        require(((b>=0)&(b<=1)&(u>=0)&(u<=1)).all(),'state range')
    require(values.dtype==np.float32,'F32 evaluation')
    return (values-.375)*6,np.stack((b,u))


def reference_levels():
    # Ideal first-pulse response at each of the seven settings, evaluated in F64.
    x = np.asarray([-.4,-.2,0.,.1,.2,.3,.4]).reshape(7,1,1)
    def diff(time):
        def first(v):
            s = .825-v
            z = np.exp(-s)
            c = (1-z)**2*((469/2474)*(2+z)+(2944/11133)*(3+2*z+z*z))+(640/3711)*(s*z**4-1+z)
            p = (1+3*s)*np.exp(-3*s)
            h = (.625+.5*s)*np.exp(-2*s)
            a = .5+h
            b0 = (3*np.clip(c,0.,1.)+9*p+2*h/a)/16
            eb,ea = math.exp(-.75*time),np.exp(-a*time)
            integral = (eb-ea)/(a-.75)
            return b0+(.5-b0)*eb+.1875*h*(.5-.5/a)*integral
        return (first(x)-first(-x)).ravel()*3/.7285917876150405
    return .9*diff(.91)+.1*diff(.135)


def normalize(h):
    return h/np.sqrt(np.sum(h*h,axis=-1,keepdims=True)/h.shape[-1]+1.e-6)


def evaluate(reader,x):
    d = reader.d
    a = np.zeros((733,32),'<f4')
    a[:,4:8] = 1
    flat = reader.affine(np.concatenate([x.reshape(128,32),a]),'input_projection')
    h = flat[:128].reshape(8,16,d)
    # Cosine lookup via modular argument reduction, with exactly known odd half-turns.
    angle = ((2*np.arange(d)+1)[None,:]*np.arange(40,773)[:,None])%(4*d)
    addr = (math.sqrt(24)/8*np.cos(angle*(math.pi/(2*d)))).astype('<f4')
    addr[(angle==d)|(angle==3*d)] = 0.
    query = normalize(flat[128:]+addr)
    states = []
    for i in range(reader.depth):
        tag = f'blocks.{i}.'
        v = normalize(h)
        if i==0:
            joined = np.concatenate([v.reshape(-1,d),query])
            drive = reader.affine(joined,tag+'drive')
            clock = reader.affine(joined,tag+'time')
            codes = np.empty((733,4),'<f4')
            for j in range(0,733,64):
                r = slice(128+j,128+min(j+64,733))
                signal,_ = evolve(drive[r,None],clock[r,None])
                pairs = signal.reshape(len(signal),d//16,2,4,2)
                mean = (pairs[...,0]-pairs[...,1]).mean(axis=1)
                codes[j:j+len(signal)] = (.9*mean[:,0]+.1*mean[:,1])/(2*.7285917876150405)
            trace,state = evolve(drive[:128].reshape(8,16,d),clock[:128].reshape(8,16,d))
            del joined,drive,clock
        else:
            trace,state = evolve(reader.affine(v,tag+'drive'),reader.affine(v,tag+'time'))
        states.append(state)
        gate = reader.affine(v,tag+'gate')
        h = h+reader.affine(trace/(1.+np.exp(-gate)),tag+'out')*np.float32(reader.depth**-.5)
    outputs = {k:reader.affine(h,'heads.'+k) for k in HEADS}
    outputs.update(h=h,state=np.stack(states),codes=codes)
    require(all(v.dtype==np.float32 and np.isfinite(v).all() for v in outputs.values()),'output F32')
    return outputs


def decisions(result,x):
    # Return all finite best-vs-runner-up gaps, with explicit no-contest count.
    mask = x[:,:,12:16].astype(bool)
    require(np.array_equal(mask,result['VERIFY']>0),'verification sign')
    actions = np.zeros(mask.shape[:2],dtype='u1')
    margins = []
    for i,t in np.ndindex(actions.shape):
        choices = [(0.,0)]
        for j in range(4):
            if mask[i,t,j]:
                choices.append((float(result['ACT'][i,t,j]),j+1))
        choices.sort(key=lambda item:-item[0])
        actions[i,t] = choices[0][1]
        margins.append(choices[0][0]-choices[1][0] if len(choices)>1 else None)
    return actions,margins


def check_report(report,size,facts,x,outputs,actions,labels):
    require(report['size']==size and report['facts']==facts and report['inputs']==digest(x),'report binding')
    require(report['decisions']==actions.size and not report['changes'] and
            report['cpu_actions']==report['gpu_actions']==digest(actions),'actions')
    require(report['lexical_mismatches']==0 and
            report['cpu_lexical']==report['gpu_lexical']==digest(labels),'semantic codes')
    require(report['passed'] is True and set(report['errors'])==set(outputs),'verdict')
    for name,out in outputs.items():
        data = report['errors'][name]
        require(data['n']==out.size and 0<=data['mean']<=data['peak']<=1.e-4,'score geometry')
    return sum(v['n'] for v in report['errors'].values())


def run_one(repo,models,edits,jobs,size):
    programs = repo/'tools'/'hcsn'
    results = repo/'research'/'hcsn_device_readout_20261228'
    panel = repo/'research'/'hcsn_brier_guard_20261228'/'reserve'/'panel.json'
    x,y,coverage = inputs(json.loads(checked(panel,FROZEN)))
    names,coeff,target = vocabulary(checked(programs/'semantic_stem_20261228'/'lexicon.py',LEXICON))
    job,job_sha = verify_job(jobs/(size+'.py'),programs/'device_readout_20261228',programs/'standalone_20261228')
    require(job['size']==size and job['inputs']==digest(x) and job['outcomes']==y,'job inputs')
    reader = Reader(models,edits,size,names,coeff)
    factor = zlib.decompress(base64.b64decode(job['factor'],validate=True))
    require(reader.factor.tobytes()==factor and job['factor_digest']==digest(factor),'job field')
    outputs = evaluate(reader,x)
    facts = reader.facts()
    require(job['facts']==facts,'job weights')
    actions,gaps = decisions(outputs,x)
    distance = abs(outputs['codes'][...,None]-reference_levels())
    coded = np.argmin(distance,axis=2).astype('u1')
    require(np.array_equal(coded,target),'decoded target')
    sorted_distance = np.sort(distance,axis=2)
    files = [size+'.json']+(['repeat_0.1B.json'] if size=='0.1B' else [])
    lengths = {}
    for name in files:
        r = json.loads((results/name).read_bytes())
        lengths[name] = check_report(r,size,facts,x,outputs,actions,target)
    ref = [json.loads(line) for line in (results/'cpu.jsonl').read_text().splitlines()]
    ref, = [row for row in ref if row['size']==size]
    require(ref['facts']==facts and ref['count']==reader.count and ref['panel']==FROZEN and
            ref['input_digest']==digest(x) and ref['actions']==digest(actions) and
            ref['labels']==digest(target) and ref['heads']==list(HEADS),'saved CPU report')
    check_report(dict(ref['reference'],size=size,facts=facts,inputs=digest(x)),
                 size,facts,x,outputs,actions,target)
    finite = [g for g in gaps if g is not None]
    return dict(size=size,coverage=coverage,local_job_sha256=job_sha,report_sizes=lengths,
                parent_and_edits=facts,active_aggregate=aggregated(reader.active),
                chunks=len(reader.files),matrix_entries_changed=reader.changed,
                levels=reference_levels().tolist(),target_sha256=digest(target),semantic_checks=target.size,
                symbol_histogram=np.bincount(target.ravel(),minlength=7).tolist(),
                worst_level_error=float(sorted_distance[:,:,0].max()),
                smallest_boundary_distance=float((sorted_distance[:,:,1]-sorted_distance[:,:,0]).min()/2.),
                action_sha256=digest(actions),frequencies=np.bincount(actions.ravel(),minlength=5).tolist(),
                holds_with_alternatives=int((actions==0).sum()-gaps.count(None)),
                finite_action_gap_min=min(finite),gap_le_0_0002=int(sum(g<=2.e-4 for g in finite)),
                action_gaps_row_major=gaps)


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ('repo','models','edits','jobs'):
        parser.add_argument(field,type=Path)
    parser.add_argument('sizes',nargs='+',choices=SIZES)
    args = parser.parse_args()
    for size in args.sizes:
        print(json.dumps(run_one(args.repo,args.models,args.edits,args.jobs,size),
                         sort_keys=True,allow_nan=False),flush=True)
