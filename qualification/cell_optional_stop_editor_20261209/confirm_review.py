"""Read both original packets, independently propagate exact tape mass and costs."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import gzip,hashlib,json,sys
ROOT=Path(__file__).resolve().parent
def load(p):return json.loads(gzip.decompress(p.read_bytes()))
def canonical(v):return json.dumps(v,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()
def edit(editor,x,tape):
    i,j=divmod(editor,5);a=int(tape[0]>2*i);step=1+int(tape[1]>2*j)
    q=list(divmod(x,5));opts=[k for k in range(5) if abs(k-q[a])==step]
    q[a]=max(opts) if tape[2] else min(opts)
    return 5*q[0]+q[1]
def prob(e,x):
    i,j=divmod(e,5);counts=Counter()
    for axis,aw in enumerate((1+2*i,9-2*i)):
        for length,lw in enumerate((1+2*j,9-2*j),1):
            for sign in (0,1):
                pair=list(divmod(x,5));options=[k for k in range(5) if abs(k-pair[axis])==length]
                pair[axis]=(max if sign else min)(options);counts[5*pair[0]+pair[1]]+=aw*lw
    return counts

def forward(tab,e,start,typ,mask,trans):
    # Each tuple is an exact probability mass. Current fit is already paid.
    mass={(start,int(tab[start][4])):F(1)}
    out=[F(0),F(tab[start][0]),F(0),F(0)]
    score=[v[2]+1.e-6*(v[0]+v[1]) for v in tab]
    for depth in range(4):
        nxt=defaultdict(F)
        for (x,bit),weight in mass.items():
            if typ=="dynamic" and depth<3:out[2]+=weight
            go=(depth<mask if typ=="fixed" else ((mask>>(2*depth+bit))&1)) if depth<3 else False
            if not go:
                out[0]+=weight*F.from_float(tab[x][3]);continue
            if depth==0:out[1]+=weight*tab[x][1]
            out[3]+=weight
            for y,n in trans[e][x].items():
                part=weight*n/200;out[1]+=part*(tab[y][0]+tab[y][1])
                choose=score[y]<score[x];nxt[(y if choose else x,int(choose))]+=part
        mass=nxt
    return out

def check(folder):
    dev=load(folder/'stop-development.json.gz');con=load(folder/'stop-confirmation.json.gz')
    assert dev['ok'] and con['ok']
    frozen=dev['frozen_deployment'];assert digest(frozen)==con['deployment_sha']
    plan=json.loads((ROOT/'STOP_PLAN.json').read_bytes())
    roles=plan['deployment_roles']
    new_handoffs=0;accepted_changes=0
    for li,gen,log in dev['generation_log']:
        for name,v in log.items():
            parent=v['parent'];opts=v['options']
            if name!='ordinary':
                assert v['proposer']==(parent if name=='recursive' else 12)
                children=[edit(v['proposer'],parent,t) for t in v['tape']]
                assert opts==(children if gen==0 else [parent,*children])
                new_handoffs+=name=='recursive' and v['proposer']!=12
            else:assert len(set(opts))==len(opts)
            score=[sum(z)/len(z) for z in v['utilities']]
            assert v['selected']==next(i for i,z in enumerate(score) if z<=min(score)+1.e-12)
            assert opts[v['selected']]==v['inherited_editor']==frozen['lineages'][li][gen][name]
            accepted_changes+=name=='recursive' and opts[v['selected']]!=parent
        if gen==0:assert log['recursive']['inherited_editor']==log['ancestry']['inherited_editor']!=12
    assert new_handoffs>=4
    trans=[[prob(e,x) for x in range(25)] for e in range(25)]
    choices=frozen["selection"]
    M=dev["calibration_score_matrix"]
    choose=lambda vals:next(i for i,q in enumerate(vals) if q<=min(vals)+1.e-12)
    assert choose(M[12][4:])==choices["common_gate"] and choose(M[12][:4])==choices["seed_fixed_h"]
    assert list(divmod(choose([v for line in M for v in line[:4]]),4))==choices["best_grid_fixed"]
    assert list(divmod(choose([v for line in M for v in line[4:]]),64))==choices["best_grid_gate"]
    selected={(12,"dynamic",choices["common_gate"]),(12,"fixed",choices["seed_fixed_h"]),
              (choices["best_grid_fixed"][0],"fixed",choices["best_grid_fixed"][1]),
              (choices["best_grid_gate"][0],"dynamic",choices["best_grid_gate"][1])}
    for e,typ,rule in selected:
        nums=[]
        for ident,tab in dev["calibration_tables"]:
            assert ident[0]=="calibration" and ident[1] in plan["calibration_seeds"]
            for start in plan["solver_starts"]:
                v=forward(tab,e,start,typ,rule,trans);nums.append(v[0]+(v[1]+2*v[2]+v[3])/1000000)
        assert abs(float(sum(nums)/len(nums))-M[e][rule+(4 if typ=="dynamic" else 0)])<1.e-12
    tape_by={(ci,li,si):draw for ci,li,si,draw in con["tapes"]}
    assert len(tape_by)==256
    values=defaultdict(list);samples=defaultdict(list);visits=defaultdict(Counter)
    per_line=defaultdict(list);by_fam=defaultdict(list)
    cache={};allkeys=set();stream=hashlib.sha256();maxerr=0
    for block,expected in zip(con['blocks'],con['integrated'],strict=True):
        ci,li,si,ri,e,dy,rule,log=block;ident,tab=con['tables'][ci]
        key=ci,li,si,ri;assert key not in allkeys;allkeys.add(key)
        last=frozen["lineages"][li][-1];co=choices
        bound=[(12,False,0),(12,False,co["seed_fixed_h"]),(12,True,co["common_gate"]),
            (last["recursive"],False,co["seed_fixed_h"]),(last["recursive"],True,co["common_gate"]),
            (last["ancestry"],True,co["common_gate"]),(last["ordinary"],True,co["common_gate"]),
            (co["best_grid_fixed"][0],False,co["best_grid_fixed"][1]),
            (co["best_grid_gate"][0],True,co["best_grid_gate"][1]),(12,True,43)]
        assert (e,dy,rule)==bound[ri] and ident[0]=="confirmation" and ident[1] in plan["confirmation_seeds"]
        start,x,ac,fc,seen,attempts,wins,hist=log
        assert start==plan['solver_starts'][si] and attempts==len(hist) and wins==sum(k[1] for k in hist)
        q=start;ad=tab[q][0];fb=tab[q][1] if attempts else 0;last=tab[q][4];lookup=0
        for depth in range(3):
            if dy:lookup+=1
            active=bool(rule & 1<<(2*depth+last)) if dy else depth<rule
            if not active:break
            target,win=hist[depth];assert target==edit(e,q,tape_by[ci,li,si][depth]);cand=tab[target];old=tab[q];ad+=cand[0];fb+=cand[1]
            assert win==int(cand[2]+1e-6*(cand[0]+cand[1])<old[2]+1e-6*(old[0]+old[1]))
            last=win
            if win:q=target
        assert (q,ad,fb,lookup)==(x,ac,fc,seen)
        assert attempts!=0 or fc==0
        stream.update(canonical([ci,li,si,ri,x,tab[x][3],tab[x][6],log[2:7]])+b"\n")
        spec='dynamic' if dy else 'fixed';ck=ci,e,start,spec,rule
        if ck not in cache:cache[ck]=forward(tab,e,start,spec,rule,trans)
        got=cache[ck]
        err=max(abs(float(n)-v) for n,v in zip(got,expected))
        maxerr=max(maxerr,err);assert all(abs(float(n)-v)<=1.e-9+1.e-12*abs(float(n)) for n,v in zip(got,expected))
        name=roles[ri];values[name].append(got);samples[name].append([tab[x][3],ac+fc,seen,attempts])
        visits[name][str(attempts)]+=1
        v=got[0]+(got[1]+2*got[2]+got[3])/1000000
        per_line[li,name].append(float(v));by_fam[ident[2],name].append(float(v))
    assert stream.hexdigest()==con['live_score_stream_sha256'] and len(allkeys)==2560
    def summary(seq):
        z=[float(sum(row[i] for row in seq)/len(seq)) for i in range(4)]
        return dict(mse=z[0],dense_mac=z[1],state_reads=z[2],proposals=z[3],J=z[0]+1e-6*(z[1]+2*z[2]+z[3]))
    means={k:summary(rows) for k,rows in values.items()}
    score=lambda k:means[k]['J']
    pairs=[('seed_gate','seed_fixed'),('rec_gate','seed_gate'),('rec_fixed','seed_fixed'),
           ('rec_gate','ancestry_gate'),('rec_gate','ordinary_gate'),('rec_gate','best_grid_fixed'),
           ('rec_gate','best_grid_gate'),('rec_gate','no_edit'),('seed_gate','no_edit')]
    avg=lambda x:sum(x)/len(x)
    return dict(ok=True,actual_masks=frozen['selection'],four_lineages=frozen['lineages'],
                real_changed_proposer_generation_events=new_handoffs,recursive_state_changes=accepted_changes,
                raw_live_records=len(allkeys),independent_exact_expectations=len(cache),max_abs_in_native_components=maxerr,
                new_confirmation_law_seeds=8,new_families=2,study_counters={k:dev[k] for k in ('calibration_counters','generation_counters')}|{'confirm':con['confirm_counters'],'confirm_table':con['confirm_table_counters']},
                expected=means,actual_sampled={k:summary(v) for k,v in samples.items()},stop_histograms=visits,
                differences={a+' minus '+b:score(a)-score(b) for a,b in pairs},
                per_lineage={str(l):{a+' minus '+b:avg(per_line[l,a])-avg(per_line[l,b]) for a,b in pairs} for l in range(4)},
                per_family={f:{a+' minus '+b:avg(by_fam[f,a])-avg(by_fam[f,b]) for a,b in pairs} for f in plan['confirmation_families']},
                difference_in_differences=(score('rec_gate')-score('seed_gate'))-(score('rec_fixed')-score('seed_fixed')),
                science_reexecutions=0)
if __name__=="__main__":print(json.dumps(check(Path(sys.argv[1])),indent=2,sort_keys=True))
