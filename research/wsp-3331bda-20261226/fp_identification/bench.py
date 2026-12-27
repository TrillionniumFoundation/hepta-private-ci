"""The evaluation harness holds the original. The solver in inverse.py does not."""
from inverse import (np, quotient, lift, scale_interval, response, renewal, Profile, Roots,
                     ANCHOR,CUTS,GRID,U,REFERENCE_TIME,RECOVERY_TIME,TOL,gradient,guarded)
import sys
sys.dont_write_bytecode=True
if not __debug__:
    raise SystemExit('Enable assertions')
import json
import gzip
from hashlib import sha256
from pathlib import Path
from copy import deepcopy
import scipy
from scipy.linalg import qr
from itertools import product
from collections import Counter

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
def digest(path):
    return sha256(path.read_bytes()).hexdigest()

PINS={'operator_e6/flux.py':'81e5865e311b143cf4a91ba53c87a744ccb5a4f2be887f98c26c598a800a6513',
      'neuron_evidence/guard.py':'f35f47bdecad65bb6a4527669503d0fa047e2c342858d63200cc0e8fe3ad9ec2',
      'neuron_evidence/experiment.py':'2c115f0bf53766671f0e6ca73ebddd11bdf59778dcc6f5c63ce79a208289e19c'}
for k,v in PINS.items():
    assert digest(ROOT/k)==v
assert digest(HERE/'PROTOCOL.md')=='ffb129b7128bd6751434489345b9c048fb9dbef3d4e936944e0569c98e5373ca'
sys.path.insert(0,str(ROOT/'neuron_evidence'))
sys.path.insert(0,str(ROOT))
import guard as g
from operator_e6 import flux
BASE=g.MODEL
assert BASE['family']=='renewal' and np.array_equal(BASE['coordinates'],U)
SYNTHETIC_SEED=58713044
WORLD_SEED=4811592731
FIXED=(0,13)


def meta(*extra):
    return dict(source={name:digest(HERE/name) for name in ('inverse.py','bench.py','PROTOCOL.md',*extra)},
                pinned=PINS,e6=sha256(g.E6).hexdigest(),
                versions=[sys.version.split()[0],np.__version__,scipy.__version__])


def peak(a):
    return float(np.max(np.abs(a)))


def tables(model):
    return np.array([row['matrix'] for row in model['core']['tables']])


def generators(model):
    return np.array([model['core']['generators'][str(d)] for d in (-1,0,1)])


def rebuild(model,theta,boundary=None):
    changed=deepcopy(model)
    c=changed['core']
    c['raw']=lift(theta,boundary).tolist()
    law=g.context.load_independent(c['raw'],31)
    c['physical']={k:float(v) for k,v in law.physical.items()}
    c['generators']={str(d):law.generator(d).tolist() for d in (-1,0,1)}
    c['tables']=[dict(dt=t,drive=d,matrix=law.transition(t,d).tolist())
                 for t in (.25,.5,.75,1.5) for d in (-1,0,1)]
    return changed


def table_error(theta,target):
    # All 12 original dt/drive pairs, evaluated by the pinned implementation.
    law=g.context.load_independent(lift(theta),31)
    return max(peak(law.transition(row['dt'],row['drive'])-row['matrix'])
               for row in target['core']['tables'])


def reference_six(model):
    # Author generator -> direction-specific absorbing Poisson mixture, independent of solver expm.
    gen=generators(model)
    readings=[]
    for d in (0,1):
        killed=gen[d+1].copy()
        killed[31:]=0
        _,counts,_,_=flux.poisson(killed,REFERENCE_TIME)
        readings.extend(counts[15,:2] if d==0 else counts[15,1:2])
    readings.append(np.exp(gen[1,31,31]*RECOVERY_TIME))
    readings.extend(landing(model,c) for c in enumerate(ANCHOR))
    return np.array(readings)


def landing(model,cut):
    side,j=cut
    row=np.array(model['core']['generators']['0'][31+side])
    return float(row[:j+1].sum()/(-row[31+side]))


def prompts():
    cases=g.worlds.sample(9354821,12,'root-geometry')
    for i,p in enumerate(cases):
        p['prior_distance']=(.125,.375,.75)[i%3]
        p['drive']=([0]*6,[1]*6,[-1]*6,[-1,1,0,1,-1,0])[i//3]
        p['duration']=[1.5,.75,.5,.25,.75,1.5]
        g.CTX.validate_public(p)
    return cases


def roots(cases,network):
    W=np.array(network['w1'])
    b=np.array(network['b1'])
    x,z,d=[],[],[]
    for p in cases:
        prior=g.CTX.deploy['prior_mass'](31,p['prior_distance'])
        pub=g.CTX.public_features(p,g.CTX.initial(p))
        x.append(prior)
        z.append(W[:,:76]@np.r_[pub,prior]+b)
        d.append(tuple(zip(p['duration'],p['drive'],strict=True)))
    return Roots(np.array(x),tuple(d),np.array(z),W[:,76:].copy())


def activation(actor,p,s):
    mass,bank,pub=actor.represent(p,s)
    w=actor.network
    return np.tanh(w['w1']@np.r_[pub,mass,bank]+w['b1'])


def hidden(model,cases,pair):
    i,j=pair
    a=g.CTX.deploy['NumpyPolicy'](model)
    return float(activation(a,cases[i],g.CTX.initial(cases[i]))[j])


def synthetic():
    rng=np.random.default_rng(SYNTHETIC_SEED)
    for _ in range(48):
        b,sd,gain,drift,l,h,r,w=rng.uniform([.94,.45,-.42,-.1,-.2,-.2,.5,.075],
                                            [1.06,.7,.42,.1,.2,.2,1.75,.115])
        k=256*(sd/b)**2
        yield rebuild(BASE,[k,.5+8*drift/(b*k),.5+8*(gain+drift)/(b*k),r,l,h,w],b)


# Fixed mixed fault used for warm start. Independent of target.
DRAFT=np.array([110.,.495,.473,1.58,.115,-.145,.081])


def probe(target,cases,design):
    six=reference_six(target)
    path=Profile(six)
    cut,separation=path.select()
    pair,hseparation=design.select(path)
    y=landing(target,cut)
    z=hidden(target,cases,pair)
    tf=path.landing(cut,y)
    th=path.solve(lambda t:design.predict(t)[pair],z)
    grad,info=gradient(np.r_[six,y],cut,DRAFT)
    fixed=path.landing(FIXED,landing(target,FIXED))
    ref=quotient(target['core']['raw'])
    physical=target['core']['physical']['boundary']
    worst_hidden=peak(design.predict(ref)-np.array([
        activation(g.CTX.deploy['NumpyPolicy'](target),p,g.CTX.initial(p)) for p in cases]))
    row=dict(cut=cut,hidden=pair,cut_min_slope=separation,hidden_min_slope=hseparation,
             reference_hidden_error=worst_hidden,
             admissible_units=scale_interval(tf),gradient=info,
             scale_anchored_raw_error=peak(lift(tf,physical)-target['core']['raw']),
             canonical_raw_gap=peak(lift(tf)-target['core']['raw']))
    for name,t in [('adaptive',tf),('hidden_only_7th',th),('fixed',fixed),('gradient4',grad)]:
        row[name]=dict(max_table=table_error(t,target),max_physical_reading=peak(
            response(t,cut)-np.r_[six,y]),max_hidden=peak(design.predict(t)-design.predict(ref)),
            max_quotient=peak(t-ref))
    return row


def stats(values):
    x=np.array(values,dtype=float)
    return dict(min=float(x.min()),median=float(np.median(x)),max=float(x.max()))


def summary(rows):
    out=dict(n=len(rows),adaptive_chosen=dict(Counter(str(r['cut']) for r in rows)),
             hidden_chosen=dict(Counter(str(r['hidden']) for r in rows)))
    for name in ('adaptive','hidden_only_7th','fixed','gradient4'):
        out[name]=dict(success=sum(r[name]['max_table']<TOL for r in rows),
                      **{k:stats([r[name][k] for r in rows]) for k in rows[0][name]})
    for k in ('cut_min_slope','hidden_min_slope','reference_hidden_error',
              'scale_anchored_raw_error','canonical_raw_gap'):
        out[k]=stats([r[k] for r in rows])
    out['gradient_evaluations']=stats([r['gradient']['nfev'] for r in rows])
    out['gradient_unresolved_starts']=sum(v>TOL**2 for r in rows for v in r['gradient']['residuals'])
    return out


def geometry(target,design):
    six=reference_six(target)
    path=Profile(six)
    theta=quotient(target['core']['raw'])
    cut,_=path.select()
    pair,_=design.select(path)
    y,j=response(theta,cut,True)
    assert peak(y[:6]-six)<1e-11
    h,b,dh,db=design.predict(theta,True)
    W=np.array(target['network']['w1'])
    def describe(matrix):
        scales=np.array([128.,.05,.10,1,.25,.25,.03])
        s=np.linalg.svd(matrix*scales,compute_uv=False)
        return dict(rank_at_1e_10=int((s>1e-10).sum()),singular=s.tolist())
    info={'first_three':describe(j[:3]),'six':describe(j[:6]),'seven':describe(j),
          'six_plus_hidden':describe(np.vstack([j[:6],dh[pair]]))}
    for idx in (2,5,8,11):
        info['root_'+str(idx)]={'bank':describe(db[idx]),'hidden':describe(dh[idx])}
    cols=qr(design.projection.T,pivoting=True,mode='economic')[2][:9]
    restored=np.linalg.solve(design.projection[cols],(np.arctanh(h[:,cols])-design.base[:,cols]).T).T
    out=dict(jacobians=info,pivot_rows=cols.tolist(),max_bank_recovery_error=peak(restored-b),
             pivot_condition=float(np.linalg.cond(design.projection[cols])),
             mass_and_bank_smin=float(np.linalg.svd(W[:,43:],compute_uv=False)[-1]))
    # Equal six references but changed seventh and changed observables.
    alternative=path.at(.068)
    alt=rebuild(target,alternative)
    out.update(six_alias_max=peak(six-reference_six(alt)),alias_table_max=peak(tables(alt)-tables(target)),
               alias_seventh_gap=abs(landing(alt,cut)-landing(target,cut)),
               alias_hidden_gap=abs(design.predict(alt_theta:=quotient(alt['core']['raw']))[pair]-h[pair]),
               alias_generators=peak(generators(alt)-generators(target)))
    assert peak(alternative-alt_theta)<1e-11
    return out


def errors(target,design,cases):
    six=reference_six(target)
    ref=Profile(six)
    chosen,_=ref.select()
    pair,_=design.select(ref)
    z=hidden(target,cases,pair)
    def trial(cut,mode,noise):
        y=np.r_[six,z if mode=='h' else landing(target,cut)]
        try:
            q=noise(y)
            p=Profile(q[:6])
            if mode=='h':
                theta=p.solve(lambda t:design.predict(t)[pair],q[6])
            else:
                theta=p.landing(cut,q[6])
            return table_error(theta,target)
        except (ValueError,RuntimeError,ArithmeticError):
            return None
    results={}
    for name,where,mode in [('adaptive',chosen,'cdf'),('fixed',FIXED,'cdf'),('hidden',None,'h')]:
        trials=[trial(where,mode,lambda y:y+1e-6*np.array(sign)) for sign in product((-1,1),repeat=7)]
        results[name]=dict(bounded_signs=stats([e for e in trials if e is not None]),
                           failures=trials.count(None),
                           rounded={str(bits):trial(where,mode,lambda y:np.rint(y*2**bits)/2**bits)
                                   for bits in (12,16,24,32,40)})
    return results


def run():
    cases=prompts()
    design=roots(cases,BASE['network'])
    primary=probe(BASE,cases,design)
    geometry_report=geometry(BASE,design)
    stress=errors(BASE,design,cases)
    rows=[probe(m,cases,design) for m in synthetic()]
    return dict(**meta(),real=primary,synthetic_seed=SYNTHETIC_SEED,synthetic=summary(rows),
                rows_digest=sha256(g.codec.canonical(rows)).hexdigest(),geometry=geometry_report,
                noise=stress)


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
