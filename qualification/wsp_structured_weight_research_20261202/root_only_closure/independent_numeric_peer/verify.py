"""Independent root-only stored certificate peer; no root producer import/RN/DP."""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import types
import zipfile


def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def need(ok,why):
    if not ok:raise ValueError(why)
def read(s):
    b=Path(s['path']).read_bytes();need(len(b)==s['bytes'] and sha(b)==s['sha256'],'pin: '+s['path']);return b
def pack(x):return {'numerator_hex':format(x.numerator,'x'),'denominator_hex':format(x.denominator,'x')}
def frac(x):return F(int(x['numerator_hex'],16),int(x['denominator_hex'],16))
def exact(x):
    need(type(x) in (int,float) and math.isfinite(x),'finite scalar');return F.from_float(float(x))
def num(w):
    x=struct.unpack('<d',struct.pack('<Q',w))[0];need(math.isfinite(x),'finite word');return x
def save(path,x):
    b=canonical(x)+b'\n'
    with path.open('xb') as f:f.write(b)
    return {'path':str(path),'bytes':len(b),'sha256':sha(b)}


def verify(p,work,guard):
    # Import only this peer's pinned previously executed scalar/type helpers.
    utility=types.ModuleType('independent_peer_scalar_helpers');utility.__file__=p['utility_source']['path']
    sys.modules[utility.__name__]=utility
    exec(compile(read(p['utility_source']),utility.__file__,'exec'),utility.__dict__)
    method=json.loads(read(p['producer_protocol']));validation=json.loads(read(p['validation_protocol']))
    result=json.loads(read(p['result']));proposal=json.loads(read(p['proposal_result']))
    need({k:v for k,v in validation.items() if k!='production_receipt'}==method,'validation differs only by proposal binding')
    need(validation['production_receipt']==p['proposal_result'],'exact producer result bound')
    need(result['protocol_sha256']==p['validation_protocol']['sha256'] and proposal['protocol_sha256']==p['producer_protocol']['sha256'],'actual protocol hashes')
    need(result['source']==proposal['source']==method['source']==p['producer_source'],'complete unchanged producer source')
    read(p['producer_source'])
    need(result['status']=='PASS_ALL16_ROOT_U_EXACT_NO_OFFPATH_SAFETY_CLAIM' and result['work']['candidate_Q_RN']['full_rows_completed']==26064,'complete reused actual RN receipt')
    need(not result['automatic_adoption_authority'] and not result['all_state_safety_required'] and not result['live_adoption'],'no safety adoption claim')
    mh=sha(canonical(method));need(result['method_sha256']==proposal['method_sha256']==mh,'method identity')
    for key,s in method.items():
        if isinstance(s,dict) and {'path','bytes','sha256'}<=s.keys():read(s)
    with zipfile.ZipFile(io.BytesIO(read(method['model_archive']))) as z:anchor_raw=z.read('ORIGINAL_KEEP.MODEL.json')
    need(sha(anchor_raw)==method['model_sha256']=='cce6d9e9a1b9a2f17c2fbe3668fedccdaba6de3499d32bb3bd737c656efd9c1b','original anchor')
    current_raw=read(method['current_model']);need(sha(current_raw)=='0ccddbd2fdd970af92edff537dd2fa638122703f6059f85e6da8f1bab0a05b8e','current reference')
    need(proposal['candidate']==result['candidate'],'same full candidate in both stages')
    models=[json.loads(b) for b in (anchor_raw,current_raw,read(result['candidate']))]
    need(utility.protected(models[0])==utility.protected(models[1])==utility.protected(models[2]),'full protected typed tree')
    heads=[utility.head(m) for m in models]
    need([utility.word(v) for v in heads[0][147:]]==[utility.word(v) for v in heads[1][147:]]==[utility.word(v) for v in heads[2][147:]],'B49 word protection')
    q0=[exact(v) for v in heads[0][:147]];delta=[exact(v)-q for v,q in zip(heads[2][:147],q0)]
    R2=sum((q*q for q in q0),F())/4;D2=sum((d*d for d in delta),F())
    gates=result['stored_gates'];need(0<R2<1 and D2<=R2 and R2==frac(gates['original_radius_squared']) and D2==frac(gates['exact_original_distance_squared']),'exact original sphere')
    need(gates['changed_Q_words_vs_anchor']==sum(utility.word(a)!=utility.word(b) for a,b in zip(heads[2][:147],heads[0][:147])) and gates['changed_Q_words_vs_current']==sum(utility.word(a)!=utility.word(b) for a,b in zip(heads[2][:147],heads[1][:147])),'all editable-word counts')
    con=json.loads(gzip.decompress(read(proposal['constraints'])));ref=json.loads(gzip.decompress(read(proposal['floor_proof'])))
    rows=[(tuple(frac(x) for x in r['a']),frac(r['inner'])) for r in con['rows']]
    need(len(rows)==len(con['memberships'])==190 and all(m['in_mandatory_region'] for m in con['memberships']),'all190 root-only INNER/memberships')
    slack=[sum((a*d for a,d in zip(row,delta) if a and d),F())-rhs for row,rhs in rows]
    need(min(slack)>=0 and min(slack)==frac(gates['minimum_INNER_slack']),'all exact stored INNER')
    work['exact_stored_INNER_rows']=len(rows)
    export=json.loads(read(method['export']));zspec={x['member']:x for x in export['files']}
    oracle=json.loads(read(method['oracle']));old=json.loads(read(method['current_values']))['worlds']
    oldclosure=json.loads(gzip.decompress(read(method['mandatory_closure_receipt'])))
    newrows=[];members=[];dedup={};closures=[];summaries=[];trace=bytearray()
    factor,eta=(1+F(1,2**53))**11,F(1,2**1074)
    for wi,name in enumerate(method['archive_order']):
        guard();zp=zspec['original/'+name]
        raw=read({'path':str(Path(method['original_directory'])/name),'bytes':zp['bytes'],'sha256':zp['sha256']})
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            need(len(z.namelist())==len(set(z.namelist())),'unique zip members');files={n:z.read(n) for n in z.namelist()}
        inventory=json.loads(files['MEMBER_SHA256.json']);need(set(files)==set(inventory)|{'MEMBER_SHA256.json'},'complete original member inventory')
        for n,s in inventory.items():need(s=={'bytes':len(files[n]),'sha256':sha(files[n])},'original member digest')
        g=json.loads(files['GRAPH.json']);world=name[3:-4];n=len(g['states']);root=g['initial']
        v=json.loads(gzip.decompress(read(p['values'][wi])));o=oracle[wi];previous=old[wi];proof=ref['worlds'][wi]
        need(world==o['world']==previous['id']==proof['world'] and sorted(g['order'])==list(range(n)),'full world/state order')
        ranks={s:i for i,s in enumerate(g['order'])}
        edge=[[[(exact(pr),c,exact(fee)) for pr,c,fee in a] for a in er] for er in g['edges']]
        need(all(len(er)==3 for er in edge) and all(pr>=0 and fee>=0 and type(c) is int and 0<=c<n and ranks[c]>ranks[s] for s,er in enumerate(edge) for a in er for pr,c,fee in a),'fixed weighted DAG')
        h=[tuple(exact(x) for x in struct.unpack_from('<49d',files['ORIGINAL_H.f64le'],392*s)) for s in range(n)]
        scores=[list(struct.unpack_from('<6Q',files['ORIGINAL_KEEP_scores.f64le'],48*s)) for s in range(n)]
        need(all(row[-1]==1 and max(map(abs,row))<=1 for row in h),'full H domain')
        u=[F(int(x['numerator']),int(x['denominator'])) for x in o['fixed_B']]
        cv,cg,cf=[[frac(x) for x in previous[k]] for k in ('candidate_values','candidate_gross','candidate_fees')]
        kv,kg,kf=[[frac(x) for x in previous[k]] for k in ('keep_values','keep_gross','keep_fees')]
        nv,ng,nf=[[frac(x) for x in v[k]] for k in ('value','gross','fees')]
        need(all(len(x)==n for x in (u,cv,cg,cf,kv,kg,kf,nv,ng,nf,v['candidate_actions'],v['candidate_q_words'])),'complete vectors')
        covers=[];best=[]
        def av(s,a,vs):
            return exact(g['terminal'][s][a]) if a in (0,4,5) else sum((pr*(vs[c]-fee) for pr,c,fee in edge[s][a-1]),F())
        for s in range(n):
            need(len(g['masks'][s])==6 and all(type(x) is bool for x in g['masks'][s]) and all(g['masks'][s][a] for a in (0,4,5)),'complete Boolean masks and fixed terminals')
            legal=[a for a,x in enumerate(g['masks'][s]) if x]
            fixed=min((0,4,5),key=lambda a:(-num(scores[s][a]),a))
            cover=sorted([fixed]+[a for a in (1,2,3) if a in legal]);covers.append(cover)
            vals={a:av(s,a,u) for a in cover}
            need(u[s]==max(vals.values()),'stored fixed-B oracle Bellman')
            choices=[a for a in cover if vals[a]==u[s]];need(set(choices)==set(o['fixed_B_argmax'][s]),'exact oracle argmax set')
            best.append(choices);work['stored_oracle_equations']+=1
        pending=[root];seen=set();M=set();ties=[]
        while pending:
            s=pending.pop()
            if s in seen:continue
            seen.add(s)
            if len(best[s])!=1:ties.append(s);continue
            M.add(s);a=best[s][0]
            if a in (1,2,3):pending.extend(c for pr,c,fee in edge[s][a-1] if pr>0)
        need(not ties and seen==M and root in M,'unique root positive closure')
        closures.append({'world':world,'forced_states':sorted(M),'tie_boundary':[],'closure_states':sorted(M)})
        need(v['M']==proof['mandatory']==sorted(M),'stored complete M')
        floor=[u[s] if s in M else cv[s] for s in range(n)]
        need(list(map(frac,v['floor']))==list(map(frac,proof['floor']))==floor,'reference floor binding')
        for s in range(n):
            if s%128==0:guard()
            legal=[a for a,x in enumerate(g['masks'][s]) if x]
            safe=[a for a in covers[s] if av(s,a,floor)>=floor[s]]
            witness=best[s][0] if s in M else previous['candidate_actions'][s]
            need(v['safe'][s]==proof['safe'][s]==safe and v['witness'][s]==proof['witness'][s]==witness and witness in safe,'all reference safe/witness values')
            if s in M:
                need(safe==[witness] and av(s,witness,floor)==u[s],'unique oracle action on M')
                def form(a):
                    coef=[F()]*147
                    if a in (1,2,3):
                        off=(a-1)*49;coef[off:off+49]=h[s]
                        mean=sum((x*y for x,y in zip(h[s],q0[off:off+49])),F())
                        error=(factor-1)*sum((abs(x)*(abs(y)+1) for x,y in zip(h[s],q0[off:off+49])),F())+49*eta*factor
                    else:mean,error=exact(num(scores[s][a])),F()
                    return coef,mean,error
                wa,wm,we=form(witness)
                for other in covers[s]:
                    if other==witness:continue
                    ba,bm,be=form(other);co=tuple(a-b for a,b in zip(wa,ba));rhs=bm-wm+we+be+F(1,2**30);key=(co,rhs)
                    if key not in dedup:dedup[key]=len(newrows);newrows.append(key)
                    members.append({'world':world,'state':s,'witness':witness,'unsafe':other,'row':dedup[key],'in_mandatory_region':True})
            oa,ka,na=previous['candidate_actions'][s],previous['keep_actions'][s],v['candidate_actions'][s]
            oldscores=scores[s].copy();oldscores[1:4]=[int(x,16) for x in previous['candidate_q_words'][s]]
            qwords=[int(x,16) for x in v['candidate_q_words'][s]];need(len(qwords)==3,'three RN Q words')
            newscores=scores[s].copy();newscores[1:4]=qwords
            arg=lambda sc:min(legal,key=lambda a:(-num(sc[a]),a))
            need(arg(scores[s])==ka and arg(oldscores)==oa and arg(newscores)==na and na in covers[s],'three bound first-index policies')
            if s in M:need(na==best[s][0] and nv[s]==u[s],'actual M policy/value exact oracle')
            trace.extend(struct.pack('<4Q',*qwords,na))
            for a,values,gross,fees in ((ka,kv,kg,kf),(oa,cv,cg,cf),(na,nv,ng,nf)):
                need(av(s,a,values)==values[s] and values[s]==gross[s]-fees[s],'all stored net Bellman/G-C')
                if a in (0,4,5):need(gross[s]==exact(g['terminal'][s][a]) and fees[s]==0,'terminal components')
                else:
                    need(gross[s]==sum((pr*gross[c] for pr,c,f in edge[s][a-1]),F()),'stored gross recursion')
                    need(fees[s]==sum((pr*(fees[c]+f) for pr,c,f in edge[s][a-1]),F()),'stored fee recursion')
                work['stored_policy_equations']+=1;work['stored_gross_fee_equations']+=2
            need(nv[s]<=u[s],'candidate below fixedB oracle at all states')
        need(nv[root]==u[root],'root exactly optimum')
        cgain=[a-b for a,b in zip(nv,cv)];kgain=[a-b for a,b in zip(nv,kv)]
        negative_c=[s for s,x in enumerate(cgain) if x<0];negative_k=[s for s,x in enumerate(kgain) if x<0]
        expected=result['worlds'][wi]
        need(expected['world']==world and expected['negative_state_ids_vs_current']==negative_c and expected['negative_state_ids_vs_KEEP']==negative_k,'all negative state IDs')
        counts={'negative_states_vs_current':len(negative_c),'positive_states_vs_current':sum(x>0 for x in cgain),'negative_states_vs_KEEP':len(negative_k),'positive_states_vs_KEEP':sum(x>0 for x in kgain),'outside_M_negative_vs_current':sum(s not in M for s in negative_c),'outside_M_negative_vs_KEEP':sum(s not in M for s in negative_k),'action_changes_vs_current':sum(a!=b for a,b in zip(v['candidate_actions'],previous['candidate_actions'])),'action_changes_vs_KEEP':sum(a!=b for a,b in zip(v['candidate_actions'],previous['keep_actions']))}
        need(all(expected[k]==v for k,v in counts.items()),'all reported state counts')
        for key,value in [('root_value',nv[root]),('root_U',u[root]),('root_gain_vs_current',cgain[root]),('root_gain_vs_KEEP',kgain[root]),('root_gross',ng[root]),('root_fees',nf[root]),('minimum_state_gain_vs_current',min(cgain)),('minimum_state_gain_vs_KEEP',min(kgain))]:need(frac(expected[key])==value,'reported scalar: '+key)
        summaries.append({'world':world,'root':root,'root_U':pack(u[root]),'root_gain_vs_current':pack(cgain[root]),'root_gain_vs_KEEP':pack(kgain[root]),'minimum_state_gain_vs_current':pack(min(cgain)),'minimum_state_gain_vs_KEEP':pack(min(kgain)),**counts})
        work['states']+=n
    need(work['states']==8688 and sum(len(x['forced_states']) for x in closures)==134 and closures==oldclosure['forced_state_sets']==ref['closure_sets'],'all exact original root closures')
    need(newrows==rows and members==con['memberships'],'all190 exact positive-error INNER reconstructed')
    need(bytes(trace)==read(p['RN_trace']),'all stored RN trace words match independent values')
    work['stored_RN_rows_matched']=26064
    Araw=b''.join(struct.pack('<147d',*[float(x) for x in a]) for a,b in rows);braw=bytearray()
    for a,b in rows:
        b+=F(1,2**36);v=float(b)
        if exact(v)<b:v=math.nextafter(v,math.inf)
        braw.extend(struct.pack('<d',v))
    need(Araw==read(proposal['A']) and bytes(braw)==read(proposal['b_solver']),'full solver matrix/RHS bytes')
    sol=json.loads(read(proposal['solver_proposal']));lam=list(map(exact,sol['lambda']))
    need(len(lam)==190 and all(x>=0 for x in lam),'complete nonnegative multipliers')
    g=[F()]*147;beta=F()
    for l,(a,b) in zip(lam,rows):
        if not l:continue
        beta+=l*b
        for j,v in enumerate(a):
            if v:g[j]+=l*v
    D=beta-sum((x*x for x in g),F())/2;P=D2/2;dual=result['weak_dual']
    need(P>=D and frac(dual['P'])==P and frac(dual['D'])==D and frac(dual['gap'])==P-D,'exact original-centered weak duality')
    negative_c=sum(w['negative_states_vs_current'] for w in summaries);negative_k=sum(w['negative_states_vs_KEEP'] for w in summaries)
    need(result['all_state_floor_preserved_vs_current']==(negative_c==0) and result['all_state_floor_preserved_vs_KEEP']==(negative_k==0),'reported absence of safety')
    return {'status':'PASS_INDEPENDENT_ROOT_ONLY_STORED_CERTIFICATE','candidate':result['candidate'],'original_sphere_squared_ratio':float(D2/R2),'exact_radius_squared':pack(R2),'exact_original_distance_squared':pack(D2),'P':pack(P),'D':pack(D),'gap':pack(P-D),'gap_f64':float(P-D),'roots_equal_U':16,'negative_states_vs_current':negative_c,'negative_states_vs_KEEP':negative_k,'positive_states_vs_current':sum(w['positive_states_vs_current'] for w in summaries),'positive_states_vs_KEEP':sum(w['positive_states_vs_KEEP'] for w in summaries),'action_changes_vs_current':sum(w['action_changes_vs_current'] for w in summaries),'root_mean':pack(sum((frac(w['root_U']) for w in summaries),F())/16),'worlds':summaries,'work':work,'scope':'Complete input-bound stored equations/constraints. Actual RN computation reused from pinned producer receipt; this peer checks words/action alignment but does not recompute RN. Root-only success explicitly lacks all-state safety or adoption authority.'}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--protocol',required=True);ap.add_argument('--protocol-sha256',required=True);ap.add_argument('--output',required=True);a=ap.parse_args()
    raw=Path(a.protocol).read_bytes();need(sha(raw)==a.protocol_sha256,'peer protocol');p=json.loads(raw);need(read(p['source'])==Path(__file__).read_bytes(),'actual peer source')
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False);start,cpu=time.monotonic(),time.process_time()
    def guard():need(time.process_time()-cpu<15 and time.monotonic()-start<30,'fixed peer budget')
    def timeout(signum,frame):raise TimeoutError('fixed peer cap')
    signal.signal(signal.SIGALRM,timeout);signal.signal(signal.SIGXCPU,timeout);signal.alarm(30);resource.setrlimit(resource.RLIMIT_CPU,(14,15))
    work={'states':0,'stored_oracle_equations':0,'stored_policy_equations':0,'stored_gross_fee_equations':0,'exact_stored_INNER_rows':0,'stored_RN_rows_matched':0,'solver_calls':0,'new_RN':0,'neural_forwards':0,'new_policy_DP':0}
    try:
        result=verify(p,work,guard);guard();result.update(source=p['source'],protocol_sha256=a.protocol_sha256);save(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'candidate_sha256':result['candidate']['sha256'],'root_equal_U':16,'negative_states_vs_current':result['negative_states_vs_current'],'negative_states_vs_KEEP':result['negative_states_vs_KEEP'],'work':work}),flush=True)
    except BaseException as error:save(out/'FAILURE.json',{'error':str(error),'type':type(error).__name__,'work':work});raise
    finally:
        signal.alarm(0);save(out/'COMPLETE_COST.json',{'CPU_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-start,'maxrss_KiB':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})


if __name__=='__main__':main()
