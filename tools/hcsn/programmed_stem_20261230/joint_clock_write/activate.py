"""Consumer of disk-derived payloads, with immutable editions and a separate live cursor."""
from pathlib import Path
from dataclasses import dataclass,replace
from fractions import Fraction
from itertools import product
import json
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parent))
from anchors import E, START, END, PROGRAM, POLICY, roster, check, setup, digest, reject
W,OUT = setup()
EDITIONS = roster()['editions']
sys.path.insert(0,str(E/'joint_clock_bridge'))
import numpy as np
from bridge import Kernel, Engine, Page, STATE, validate_state
from evaluate import durations
from controls import horizon, local, decode, prefer


@dataclass(frozen=True)
class Data:
    tag: str
    image: str
    bits: bytes

    def load(self,kernel):
        check(self.image==EDITIONS[self.tag]['image'],'edition binding')
        return Engine(kernel.events,np.frombuffer(self.bits,'u1'),expected=PROGRAM[self.tag])


def load(name,mode):
    lock = EDITIONS[mode]
    # Open only the named, frozen disk outputs of the projection reader.
    matrix = OUT/(name+'34.f32')
    check(matrix.stat().st_size==26214400 and digest(matrix.read_bytes())==lock['matrix'],'F32')
    page = (OUT/(name+'34.u8')).read_bytes()
    check(digest(page)==lock['page'],'page')
    payload = (OUT/(name+'.u8')).read_bytes()
    check(payload==page[START:END] and digest(payload)==lock['payload']==PROGRAM[mode],'payload')
    return Data(mode,lock['image'],payload)


@dataclass(frozen=True,eq=False)
class Cursor:
    generation: int
    edition: str
    state: bytes


class Run:
    """One serialized, one-edit episode. A stale cursor does not regain authority after undo."""
    def __init__(self,kernel,parent,child,restored,policy):
        mode = child.tag
        check(mode in POLICY and parent==restored and parent.tag=='parent','branch')
        check(policy.epoch==13 and policy.digest==POLICY[mode],'wrong policy source')
        self.kernel,self.policy = kernel,policy
        self.models = [x.load(kernel) for x in (parent,child,restored)]
        self.data = (parent,child,restored)
        self.active = Cursor(0,parent.image,self.models[0].state)
        self.draft = None

    def run(self,handle,events):
        check(handle is self.active,'stale cursor')
        engine = self.models[handle.generation]
        check(handle.state==engine.state,'stale state')
        rows = engine.run(events)
        self.active = Cursor(handle.generation,handle.edition,engine.state)
        self.draft = None
        return rows

    def prepare(self,handle):
        check(handle is self.active and handle.generation<2,'wrong generation')
        self.draft = None
        new = handle.generation+1
        forward,body = self.kernel.bridge(self.policy,self.models[new-1],Fraction(1))
        check(forward==self.data[1].bits,'disk weight mismatch')
        target = self.models[new]
        target.state = target.cold[:40]+body
        validate_state(target)
        self.draft = Cursor(new,self.data[new].image,target.state)
        return self.draft

    def commit(self,draft):
        check(type(draft) is Cursor and draft is self.draft,'no current draft')
        check(draft.generation==self.active.generation+1,'generation')
        check(draft.state[40:]==self.active.state[40:] and
              draft.state==self.models[draft.generation].state,'state retention')
        self.active,self.draft = draft,None
        return draft


def oracle(stream,limits):
    states = [0]*64
    result = []
    for c,g,r,dt in stream:
        for i,s in enumerate(states):
            states[i] = local(limits[i//2],s,0,dt)
        i = 2*c+g
        states[i] = local(limits[c],states[i],r,0)
        result.append(prefer(*(decode(limits[c],states[j]) for j in (2*c,2*c+1))))
    return result


def controls(bundle):
    kernel,parent,child,restored,page = bundle
    app = Run(*bundle)
    app.run(app.active,[(0,0,2,0),(0,0,3,0)])
    saved = app.active
    before = app.prepare(saved)
    app.run(saved,[(0,0,0,0)])
    reject(app.commit,before)
    proposed = app.prepare(app.active)
    reject(app.commit,replace(proposed))
    app.commit(proposed)
    reject(app.commit,proposed)
    invalid = child.load(kernel)
    invalid.state = saved.state
    reject(invalid.run,[(0,0,0,0)])
    app.run(app.active,[(0,0,4,0)])
    app.commit(app.prepare(app.active))
    reject(app.run,saved,[(0,0,0,0)])
    reject(app.prepare,app.active)
    actual = int(app.run(app.active,[(0,0,0,0)])[0,0])
    # Raw HIA only validates the parent model and sequence. These are again legal after undo.
    stale = restored.load(kernel)
    stale.state = saved.state
    wrong = int(stale.run([(0,0,0,0)])[0,0])
    check(saved.edition==app.active.edition and saved.generation!=app.active.generation,'ABA')
    check((wrong,actual)==(1,2),'stale action should be visible')
    return dict(old_model_again=True,old_cursor_refused=True,stale_raw=wrong,correct_after_cancel=actual,
                stale_plan_rejected=True,clone_rejected=True,cross_model_rejected=True)


def limits_from(page,child):
    limits = [page.state(c)[1]%16 for c in range(32)]
    check(all(page.ask(c) is None for c in range(32)),'not terminal')
    check(limits==durations(child.bits),'source meaning')
    if child.tag=='learned':
        truth = np.random.default_rng(103183).permutation(np.tile(np.arange(16),2)).tolist()
        check(truth==limits,'independent station')
    return limits


def sweep(bundle):
    kernel,parent,child,restored,page = bundle
    before,fresh,back = (x.load(kernel) for x in (parent,child,restored))
    ref = child.load(kernel)
    old_limits = [horizon(c) for c in range(32)]
    limits = limits_from(page,child)
    check(old_limits==durations(parent.bits),'parent semantics')
    errors = skipped = cases = stale_back = increases = 0
    for c,g,r,t,early in product(range(32),(0,1),(1,2),range(17),(False,True)):
        prefix = [(c,g,r,0)]+([(c,g,3,0)] if early else [])+[(c,g,0,t)]
        suffix = [(c,g,0 if early else 3,0)]
        before.reset()
        before.run(prefix)
        bits,body = kernel.bridge(page,before,Fraction(1))
        check(bits==child.bits and body==before.state[40:],'migration')
        fresh.state = fresh.cold[:40]+body
        value = fresh.run(suffix)
        ref.reset()
        all_events = prefix+suffix
        cold = ref.run(all_events)
        check(np.array_equal(value[0],cold[-1]) and fresh.state==ref.state,'counterfactual')
        actual = int(value[0,0])
        prior = int(before.run(suffix)[0,0])
        expected = r-1 if t<=limits[c] else 2
        old = r-1 if t<=old_limits[c] else 2
        check(oracle(all_events,limits)[-1]==expected,'direct check')
        check(prior==old,'old classifier')
        skipped += int(prior!=expected)
        increases += int(prior==2 and expected!=2)
        errors += int(actual!=expected)
        # Restore only the disk-reverted program, carrying over the most recent state.
        back.state = back.cold[:40]+fresh.state[40:]
        y = back.run([(c,g,0,0)])
        stale_back += int(y[0,0]!=old)
        cases += 1
    check(cases==4352 and errors==stale_back==0,'exhaustive transition')
    return dict(prefixes=cases,omitted_edit_errors=skipped,unexpired_by_new_model=increases,
                wrong_updated=errors,wrong_undo=stale_back,wrong_cold=0,wrong_direct=0)


def mixed(bundle):
    kernel,parent,child,restored,page = bundle
    rng = np.random.default_rng(910077)
    reference = child.load(kernel)
    original = restored.load(kernel)
    frozen = parent.load(kernel)
    old_limits = [horizon(c) for c in range(32)]
    limits = limits_from(page,child)
    stale_errors = n = updates = 0
    for _ in range(32):
        start = rng.integers(0,[32,2,5,2],(12,4)).tolist()
        rest = rng.integers(0,[32,2,5,2],(20,4)).tolist()
        queries = [(c,0,0,0) for c in range(32)]
        app = Run(*bundle)
        app.run(app.active,start)
        frozen.state = app.active.state
        app.commit(app.prepare(app.active))
        actual = app.run(app.active,rest)
        reference.reset()
        reference.run(start)
        check(np.array_equal(actual,reference.run(rest)),'reference transition')
        check(actual[:,0].tolist()==oracle(start+rest,limits)[-len(rest):],'direct transition')
        app.commit(app.prepare(app.active))
        original.reset()
        original.run(start+rest)
        check(app.active.state==original.state,'model-only rollback')
        y = app.run(app.active,queries)
        check(np.array_equal(y,original.run(queries)),'reference rollback')
        check(y[:,0].tolist()==oracle(start+rest+queries,old_limits)[-len(queries):],'direct rollback')
        stale_errors += int((frozen.run(queries)[:,0]!=y[:,0]).sum())
        updates += len(rest)
        n += len(queries)
    return dict(episodes=32,after_edit=updates,after_undo=n,wrong_update=0,wrong_undo=0,
                wrong_direct=0,wrong_if_snapshot_restored=stale_errors)


def run():
    result = {}
    with tempfile.TemporaryDirectory(dir=OUT) as td:
        kernel = Kernel(W/'deps',Path(td))
        parent = load('parent','parent')
        policies = {k:Page(kernel.policy,(OUT/(k+'.policy')).read_bytes(),13,v) for k,v in POLICY.items()}
        for mode,other in (('learned','resident'),('resident','learned')):
            child = load(mode,mode)
            restored = load(mode+'_undo','parent')
            reject(load,mode,other)
            reject(Run,kernel,parent,child,restored,policies[other])
            bundle = kernel,parent,child,restored,policies[mode]
            result[mode] = dict(controls=controls(bundle),sweep=sweep(bundle),mixed=mixed(bundle),
                                crossed_policy_rejected=True,crossed_edition_rejected=True)
    return result


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
