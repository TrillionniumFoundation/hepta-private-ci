"""Physical six-role replay, row updates and causal full-depth control."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter,perf_counter_ns
import numpy as np
from tools.hcsn.retain_20261228.protocol import operations,Dictionary
from research.hcsn_route_20261228.check import load,itinerary,SIZES
from research.hcsn_route_20261228.hia import Native
from research.hcsn_route_20261228.fusion import snap,memory_reader
if __package__:
    from .joint import Joint,WideOuter,original,require,digest,merge,LIVE,Q24,memory_codes,boundary
    from .control import STEPS,Recorder
else:
    from joint import Joint,WideOuter,original,require,digest,merge,LIVE,Q24,memory_codes,boundary
    from control import STEPS,Recorder

CHECKPOINTS = (0,240,480,720,960,964,966,968)
FULL = (240,966)


def timing(values):
    x = np.asarray(values)*1.e-6
    return dict(n=len(values),mean_ms=float(x.mean()),median_ms=float(np.median(x)),
                p95_ms=float(np.quantile(x,.95,method='higher')),max_ms=float(x.max()))


def challenge(j):
    start = digest(j.w)
    cases = [(3,0,'put',1,0),(0,80,'put',1,0),(0,0,'put',16,0),(0,0,'delete',3,0),
             (0,0,'delete',None,0),(0,0,'undo',None,0),(0,0,'put',1,2)]
    for call in cases:
        try:
            j.write(*call)
        except ValueError:
            continue
        raise AssertionError('invalid input accepted')
    require(j.generation==0 and not j.rows.any() and digest(j.w)==start,'mutation on rejection')
    return len(cases)


class Audit:
    def __init__(self,model,control,native,source):
        self.j = model
        self.ctr = control
        self.native = native
        self.inputs,self.refs,self.scores = source
        self.operations = Dictionary()
        self.measure = dict(mixed=0,score_words=0,address_words=0,updated_reads=0,
                            error_drive=[0.]*3,error_time=[0.]*3,min_old=1.,min_live=1.,
                            old_mapping_errors=0,previous_route_errors=0,
                            wrong_addresses=0,wrong_slots=0,changed_scores=0,control_words=0)
        self.raw_mapping = memory_reader(model.d,False)[0]
        self.plans = [itinerary(k) for k in [0,1]]
        self.trace = sha256()
        self.transitions = sha256()
        self.checks = []
        self.cost = {name:[] for name in ['write','direct_read','joint','checkpoint']}

    def block(self,revision,idx,plan,control_event=False):
        j = self.j
        n = len(idx)
        order = [ids[idx] for ids in self.plans[plan]]
        a,b,c,addr = order
        key = (idx*17+revision)%80
        if n==1:
            key[0] = self.last_key
        if control_event:
            require(n==2,'two streams')
            xq = self.ctr.q[:,STEPS.index(revision)]
        else:
            xq = self.ctr.q[idx%2,(idx+revision)%len(STEPS)]
        packet = j.synthesize(self.inputs[0][a],self.inputs[1][b],self.inputs[2][c],addr,key,xq)
        h,returned = j.decode(packet)
        require(np.array_equal(returned,xq),'joint event recovery')
        s = self.measure
        s['control_words'] += n*32
        pair = j.affine(h)
        if control_event:
            raw = original.normalize((returned.astype('<f4')/np.float32(Q24))@self.ctr.p.T)
            self.ctr.step(j,revision,returned,pair,j.affine(raw))
        views,codes,live,oldgap,newgap = j.unpack(pair)
        s['min_old'] = min(s['min_old'],oldgap)
        s['min_live'] = min(s['min_live'],newgap)
        s['mixed'] += n
        s['address_words'] += n*4
        s['updated_reads'] += n*3
        s['wrong_addresses'] += int((codes!=j.legacy[addr]).sum())
        expected = np.asarray(self.operations.full()).reshape(3,80).T[key]
        s['wrong_slots'] += int((live!=expected).sum())
        if n>2:
            y = boundary(*pair)
            for name,reader in [('old_mapping_errors',self.raw_mapping),('previous_route_errors',j.source.gain)]:
                alternate = memory_codes(y@reader.T)[0]
                s[name] += int(np.sum(np.any(alternate!=j.legacy[addr],axis=1)))
        for k,view in enumerate(views):
            out = snap(view,k)
            for z,name in enumerate(('error_drive','error_time')):
                target = self.refs[k][z][order[k]]
                require(np.array_equal(out[z],target),'packed grid')
                s[name][k] = max(s[name][k],float(np.max(abs(view[z]-target))))
            views[k] = out
        words = self.native.read(views)
        for k,v in enumerate(words):
            s['changed_scores'] += int(np.count_nonzero(v!=self.scores[k][order[k]]))
            s['score_words'] += int(v.size)
            self.trace.update(v.tobytes())
        self.trace.update(codes.tobytes())
        self.trace.update(live.tobytes())
        self.trace.update(returned.tobytes())
        require(not(s['changed_scores'] or s['wrong_slots'] or s['wrong_addresses']),'interference')
        return live

    def checkpoint(self,revision):
        j = self.j
        tic = perf_counter_ns()
        full = revision in FULL
        count = 10299 if full else 733
        plan = int(revision>=720)
        values = []
        for idx in np.array_split(np.arange(count),(count+191)//192):
            values.append(self.block(revision,idx,plan))
        keys = (np.arange(count)*17+revision)%80
        first = np.unique(keys,return_index=True)[1]
        require(len(first)==80,'key coverage')
        query = np.vstack(values)[first]
        for key,row in enumerate(query):
            require(merge(row)==self.operations.lookup(key),'merged state')
        signs = np.asarray(self.operations.full()).reshape(3,80)
        # Exact independent rebuild of the integer outer-product field.
        from tools.hcsn.retain_20261228.field import ENC
        exact = np.stack([ENC[row].T@j.keys40 for row in signs])
        require(np.array_equal(exact,j.rows),'Q40 rebuild')
        self.checks.append(dict(at=revision,mixed=count,drive=digest(j.w),time=digest(j.t),
                             live_rows=digest(j.w[LIVE]),symbols=digest(query),integer=digest(j.rows)))
        self.cost['checkpoint'].append(perf_counter_ns()-tic)

    def run(self):
        j = self.j
        illegal = challenge(j)
        self.checkpoint(0)
        self.block(0,np.array([0,1]),0,True)
        for rev,(tag,owner,k,op,value) in enumerate(operations(),1):
            self.last_key = k
            t0 = perf_counter_ns()
            change = j.write(owner,k,op,value,rev-1)
            self.cost['write'].append(perf_counter_ns()-t0)
            reference = self.operations.put(owner,k,op,value)
            require(change==reference,'operation mismatch')
            t0 = perf_counter_ns()
            observed = j.single_read(k)
            self.cost['direct_read'].append(perf_counter_ns()-t0)
            require(merge(observed)==self.operations.lookup(k) and int(observed[owner])==change[3],'readback')
            self.transitions.update(np.array([rev,owner,k,*change,*observed],dtype='<i8').tobytes())
            t0 = perf_counter_ns()
            live = self.block(rev,np.array([rev]),rev%2)
            self.cost['joint'].append(perf_counter_ns()-t0)
            require(np.array_equal(observed,live[0]),'single/full mismatch')
            if rev in STEPS:
                self.block(rev,np.array([rev,rev+77]),rev%2,True)
            if rev in CHECKPOINTS:
                self.checkpoint(rev)
        lookup = {r['at']:r for r in self.checks}
        for a,b in [(0,720),(240,960),(960,964),(964,966)]:
            require(all(lookup[a][k]==lookup[b][k] for k in ['drive','live_rows','symbols','integer']),
                    'rollback failed')
        require(len({c['time'] for c in self.checks})==1,'time overwritten')
        return dict(measure=self.measure,checks=self.checks,invalid=illegal,operations=j.generation,
                    source_revisions=j.versions,quantization_bound=j.error_bound,max_residual=j.max_error,
                    trace=self.trace.hexdigest(),transitions=self.transitions.hexdigest(),
                    timing={k:timing(v) for k,v in self.cost.items()})


def execute(args):
    source = load(args.bank,args.old,args.new)
    native = Native()
    with TemporaryDirectory(dir=Path.cwd()) as folder:
        outer = WideOuter(folder)
        for size in args.size:
            tic = perf_counter()
            j = Joint(size,args.models,args.drives,args.bank/'patch',outer)
            controls = Recorder(j,args.models,args.drives)
            installed = perf_counter()-tic
            audit = Audit(j,controls,native,source)
            before = outer.calls
            tic = perf_counter()
            data = audit.run()
            latency = perf_counter()-tic
            require(outer.calls-before==968,'native write count')
            c = controls.run()
            result = dict(size=size,build=installed,elapsed=latency,control=c,metadata=j.record,
                          hia_delta=outer.meta,hia_output=native.impl.info['artifact_sha256'],**data)
            print(json.dumps(result,sort_keys=True,allow_nan=False),flush=True)
            del controls,j,audit


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('models','drives','bank','old','new'):
        p.add_argument(name,type=Path)
    p.add_argument('--size',nargs='+',choices=SIZES,default=list(SIZES))
    execute(p.parse_args())
