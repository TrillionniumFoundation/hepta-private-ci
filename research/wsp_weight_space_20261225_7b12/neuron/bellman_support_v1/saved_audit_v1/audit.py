"""Independent saved Bellman certificates and PMF arithmetic; no new DP."""
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,os,resource,signal,struct,sys,time
from decoder import require,digest,take_f,rec,old_pmf,atoms,stats,decimals
BASE=Path(__file__).resolve().parent.parent
WORK=BASE/'run_rog_v1'/'work'
HERE=Path(__file__).resolve().parent
COST=F(1,100)
METRICS=('mean','risk','calls','J')
counts=defaultdict(int)

def save(name,obj):
    b=(json.dumps(decimals(obj),sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    require(len(b)<1024**2,'AUDIT_SIZE')
    with (HERE/name).open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    fd=os.open(HERE,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def values(prefix):
    out=[]
    for part in range(2):
        b=(WORK/(prefix+'_PART%d.private.bin'%part)).read_bytes()
        require(struct.unpack_from('<8sIII',b)==(b'HPTGEV1\0',198*part,198,1),'VALUE_HEADER')
        pos=20
        for _ in range(198):
            v,pos=take_f(b,pos);out.append(v)
        require(pos==len(b),'VALUE_TRAILING')
    counts['saved_value_vectors']+=1
    return out

def decisions():
    b=(WORK/'DECISIONS.private.bin').read_bytes();magic,n=struct.unpack_from('<8sI',b);pos=12;out={}
    require(magic==b'HPTDEC1\0' and 1<=n<=64,'DECISIONS_HEADER')
    for _ in range(n):
        size=b[pos];pos+=1;name=b[pos:pos+size].decode('ascii');pos+=size
        require(name not in out,'DECISION_DUPLICATE');out[name],pos=take_f(b,pos)
    require(pos==len(b),'DECISION_TRAILING');counts['saved_decisions']=n
    return out

def pmf(law):
    out={};total=common=None
    for part in range(4):
        b=(WORK/('PMF_L%d_PART%d.private.bin'%(law,part))).read_bytes()
        magic,start,n,total0,ds=struct.unpack_from('<8sIIII',b)
        require(magic==b'HPTPMF2\0' and start==500*part and 1<=total0<=1188 and 1<=ds<=8192,'PMF_HEADER')
        den=int.from_bytes(b[24:24+ds],'big');require(den>0,'PMF_DEN')
        if total is None:total,common=total0,den
        require(total0==total and den==common and n==min(500,max(0,total-start)),'PMF_COVERAGE')
        rows=atoms(b,24+ds,n,den);require(not(set(rows)&set(out)),'PMF_DUPLICATE');out.update(rows)
    require(len(out)==total and sum(out.values(),F())==1,'PMF_MASS')
    counts['saved_candidate_PMF_decodes']+=1
    return out

def score(node,v,lam):
    out={}
    for a in node['legal']:
        if a in node['edges']:
            x=-COST+sum((p*v[j] for p,j in node['edges'][a]),F())
            counts['certificate_probability_products']+=len(node['edges'][a])
        else:
            fee,p=node['fee'],node['positive']
            if a==0:ends=((-fee,F(1)),)
            else:
                require(a in (4,5),'TERMINAL_ACTION')
                w=p if a==5 else 1-p;ends=((1-fee,w),(-1-fee,1-w))
            x=-COST+sum((p*(r-lam*max(-r-1,F())) for r,p in ends),F())
            counts['certificate_probability_products']+=len(ends)
        out[a]=x;counts['certificate_action_checks']+=1
    return out

def argmax(row,allowed=None):
    ids=sorted(row if allowed is None else allowed);require(bool(ids),'ACTION_SET')
    return min(ids,key=lambda a:(-row[a],a))

def certify(nodes,v,policy,lam):
    require(len(nodes)==len(v)==len(policy)==396,'CERTIFICATE_SHAPE');out=[]
    for i,node in enumerate(nodes):
        row=score(node,v,lam)
        require(all(x<=v[i] for x in row.values()),'BELLMAN_UPPER')
        require(policy[i]==argmax(row) and row[policy[i]]==v[i],'BELLMAN_ATTAINMENT_TIE')
        out.append(row)
    counts['complete_saved_Bellman_certificates']+=1
    return out

def mix(a,b,q):
    require(0<=q<=1,'MIX_RANGE')
    out={k:(1-q)*a.get(k,F())+q*b.get(k,F()) for k in set(a)|set(b)}
    return {k:p for k,p in out.items() if p}

def cuts(ends):
    rewards=sorted({r for p in ends for r,n in p});cum=[F(),F()];out=set()
    for r in rewards[:-1]:
        for law in range(2):cum[law]+=sum((p for (rr,n),p in ends[law].items() if rr==r),F())
        a,b=cum
        if a!=b:
            q=(F(1,20)-b)/(a-b)
            if 0<q<1:out.add(q)
    return out

def qi(x):
    q=x*(1<<32)
    return [q.numerator//q.denominator,-((-q.numerator)//q.denominator)]

def gap(c,p):
    return c['mean']-p['mean'],p['risk']-c['risk'],p['calls']-c['calls'],c['J']-p['J']

def threshold(pmf,eta):
    a=sum((p for (r,n),p in pmf.items() if -r>eta),F())
    b=sum((p for (r,n),p in pmf.items() if -r>=eta),F())
    return a<=F(1,20)<=b

def diagnostic(c,p):
    ci={k:qi(c[k]) for k in METRICS};pi={k:qi(p[k]) for k in METRICS}
    dm=ci['mean'][0]-pi['mean'][1];dr=ci['risk'][1]-pi['risk'][0];dn=ci['calls'][1]-pi['calls'][0]
    j=F(dm)-F(dr,4)-F(dn,100);jf=j.numerator//j.denominator
    return dict(delta_mean_lower_words=dm,delta_risk_upper_words=dr,delta_calls_upper_words=dn,
       delta_J_lower_words=jf,passes=dm>=0 and dr<=0 and dn<=0 and jf>0)

def prior(kind,ends,parent,safe,d,saved):
    ts=sorted({F(),F(1)}|cuts(ends)|cuts(parent));require(len(ts)<=552,'CUT_BOUND')
    rows=[]
    for part in range(4):
        b=(WORK/('CDF_%s_PART%d.private.bin'%(kind,part))).read_bytes()
        magic,start,n,nstats=struct.unpack_from('<8sIII',b);pos=20
        require((magic,start,nstats)==(b'HPTCDF1\0',140*part,12),'CDF_HEADER')
        require(n==min(140,max(0,len(ts)-start)),'CDF_COVERAGE')
        for _ in range(n):
            t,pos=take_f(b,pos);w=struct.unpack_from('<24q4B',b,pos);pos+=196;rows.append((t,w))
        require(pos==len(b),'CDF_TRAILING')
    require(len(rows)==len(ts),'CDF_TOTAL')
    minima=None;worst=where=dmin=dmax=None
    for t,(st,words) in zip(ts,rows):
        require(t==st,'PRIOR_EXACT_CUT')
        c,p,s=[stats(mix(x[1],x[0],t)) for x in (ends,parent,safe)];g=gap(c,p);expected=[]
        for metric in (c,p,s):
            for k in METRICS:expected.extend(qi(metric[k]))
        expected.extend(int(x>=0) for x in g[:3]);expected.append(int(g[3]>0))
        require(tuple(expected)==words,'CDF_METRICS')
        minima=list(g) if minima is None else [min(a,b) for a,b in zip(minima,g)]
        if worst is None or c['J']<worst:worst,where=c['J'],t
        diff=c['J']-s['J'];dmin=diff if dmin is None else min(dmin,diff);dmax=diff if dmax is None else max(dmax,diff)
        counts['independent_prior_metric_sets']+=3
    exact={kind+'_slack_'+str(i):v for i,v in enumerate(minima)}
    exact.update({kind+'_worst_J':worst,kind+'_worst_theta':where,kind+'_safe_J_delta_min':dmin,kind+'_safe_J_delta_max':dmax})
    for k,v in exact.items():require(d[k]==v,'PRIOR_DECISION')
    passed=all(x>=0 for x in minima[:3]) and minima[3]>0
    require(saved['cut_count']==len(ts) and saved['all_theta_four_gates']==passed,'PRIOR_GATE')
    require(saved['candidate_common_eta1']==all(threshold(p,F(1)) for p in ends),'CANDIDATE_THRESHOLD')
    eta=stats(parent[0])['risk']
    require(saved['parent_common_endpoint_risk_threshold']==all(threshold(p,eta) for p in parent),'PARENT_THRESHOLD')
    return dict(cut_count=len(ts),minimum_slacks=minima,worst_J=worst,worst_theta=where,
       relative_safe_J_range=[dmin,dmax],all_theta_four_gates=passed)

def interrupt(sig,frame):
    raise TimeoutError('SAVED_AUDIT_LIMIT')

def main():
    require(sys.flags.optimize==0,'NO_OPTIMIZE')
    resource.setrlimit(resource.RLIMIT_CPU,(20,25));resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    signal.signal(signal.SIGXCPU,interrupt);signal.signal(signal.SIGALRM,interrupt);signal.alarm(30)
    tc,tw=time.process_time(),time.monotonic()
    cfg=json.loads((HERE/'AUDIT_INPUTS.json').read_bytes())
    result={'schema':'hepta-bellman-support-saved-audit-v1','completed':False,'counts':counts,
       'new_DP':0,'new_PMF_propagations':0,'new_LP':0,'new_model_calls':0,
       'new_candidate_policies':0,'new_worlds':0,'new_native_calls':0,
       'scope':'Saved one-step Bellman certificates and PMF scalar/CDF arithmetic; no probability recurrence, policy search or optimizer.'}
    save('RUN_INTENT.json',dict(result,source=digest(Path(__file__).read_bytes()),inputs=cfg,automatic_retry=False))
    try:
        fb=(BASE/'SOURCE_FREEZE.json').read_bytes();require(digest(fb)==cfg['science_freeze'],'FREEZE_PIN')
        for row in json.loads(fb)['files']:
            require(digest((BASE/row['file']).read_bytes())=={k:row[k] for k in ('bytes','sha256')},'SOURCE_PIN')
        rb=(WORK/'RESULT.json').read_bytes()
        require(digest(rb)==cfg['science_result'] and rb==(WORK/'SUMMARY.json').read_bytes(),'RESULT_PIN')
        sr=json.loads(rb);require(sr['completed'] is True,'SCIENCE_COMPLETE')
        files=(['PROPOSAL.policy','PRICE.policy','INITIAL.policy','DECISIONS.private.bin']
          +[x+'_PART%d.private.bin'%i for x in ('VALUES','INITIAL_VALUES') for i in range(2)]
          +['PMF_L%d_PART%d.private.bin'%(l,i) for l in range(2) for i in range(4)]
          +['CDF_%s_PART%d.private.bin'%(k,i) for k in ('CONT','Q48') for i in range(4)]
          +['QUALIFICATION.json','INPUT_BINDING.json'])
        require(set(sr['artifact_manifest'])==set(files),'ARTIFACT_SET')
        for name,p in sr['artifact_manifest'].items():
            b=(WORK/name).read_bytes();require(digest(b)=={k:p[k] for k in ('bytes','sha256')},'ARTIFACT_PIN')
            require(p['state']=='COMPLETE','ALL_PHASES_COMPLETED')
        private=WORK/'private_source';pins=json.loads((BASE/'INPUT_PINS.json').read_bytes())['files'];raw={}
        for name,p in pins.items():
            raw[name]=(private/'inputs'/name).read_bytes();require(digest(raw[name])==p,'INPUT_PIN')
        sys.path.insert(0,str(private));sys.path.insert(0,str(private/'reused'))
        import input_contract
        bindings={key:pins[name] for key,name in (
           ('closure_layout','CLOSURE_LAYOUT.private.json'),('key_list','AUGMENTED_KEYS.private.json'),
           ('original_program','PROGRAM.private.json'),('world','world.json.gz'))}
        dc=defaultdict(int);nodes=input_contract.primary(private/'inputs',bindings,dc)
        require(len(nodes)==396,'NODE_COUNT');d=decisions()
        initial=values('INITIAL_VALUES');ip=(WORK/'INITIAL.policy').read_bytes()
        ordinal,n,*w=struct.unpack_from('<II399d',raw['LP_DUALS.private.bin'],8)
        require((ordinal,n)==(184,399),'DUAL_LAYOUT')
        lam0=F(5)+max(-F(w[-1]),F())
        require(lam0==d['initial_price']==d['proposal_price'],'INITIAL_PRICE')
        rows=certify(nodes,initial,ip,lam0)
        prop=(WORK/'PROPOSAL.policy').read_bytes();root=argmax(rows[0],nodes[0]['edges'])
        require(prop==bytes([root])+ip[1:],'ROOT_CONTINUATION_PROPOSAL')
        require(d['initial_Bellman_root']==initial[0],'INITIAL_ROOT')
        candidate=[pmf(l) for l in range(2)]
        parent=[old_pmf(raw[p+'_e6.pmf.bin']) for p in ('learned_exact','archived_independent')]
        safe=[old_pmf(raw[p+'_safe.pmf.bin']) for p in ('learned_exact','archived_independent')]
        cs,ps,ss=([stats(x) for x in xs] for xs in (candidate,parent,safe))
        support={(r,node['tick']+1) for node in nodes for r in (-node['fee'],1-node['fee'],-1-node['fee'])}
        require(all(set(p)<=support for p in candidate),'TERMINAL_SUPPORT')
        for tag,vals in (('candidate_endpoint_metrics',cs),('parent_endpoint_metrics',ps),('safe_endpoint_metrics',ss)):
            for law in range(2):
                for k,v in vals[law].items():require(rec(v)==sr[tag][law][k],'ENDPOINT_METRICS')
        require(cs[0]['net']-lam0*cs[0]['hinge']==rows[0][root],'FIXED_POLICY_PRICED_VALUE')
        def frac(r):return F(int(r['numerator_hex'],16),int(r['denominator_hex'],16))
        menu=[]
        for part in range(16):
            doc=json.loads(raw['LP_ETA_PART%02d.json'%part])
            require(doc['first_ordinal']==len(menu),'ETA_PART_SEQUENCE');menu.extend(doc['rows'])
        require(len(menu)==276 and [r['ordinal'] for r in menu]==list(range(276)),'ETA_COMPLETE')
        losses=sorted({node['fee']+k for node in nodes for k in (-1,0,1)})
        require([frac(r['eta']) for r in menu]==losses,'ETA_SUPPORT')
        for r in menu:
            if r['ordinal']==184:
                require(frac(r['eta'])==1 and frac(r['chosen_valid_upper'])==d['old_upper'],'ETA1_SOURCE')
            elif r['status']=='ETA_ABOVE_RISK_CAP':
                require(frac(r['eta'])>ps[0]['risk'] and r['chosen_valid_upper'] is None,'ETA_EXCLUDED')
            else:
                require(r['status'] in ('PRUNED_BY_FIXED_SAFE_LOWER','CERTIFIED_RESIDUAL_CORRECTED_UPPER')
                        and frac(r['chosen_valid_upper'])<=ss[0]['J'],'OTHER_ETA_UPPER')
        result.update(artifacts_verified=28,original_result=digest(rb),input_files_verified=len(pins),
           root_action=root,initial_unrestricted_action=ip[0],
           primary_candidate_priced_value=cs[0]['net']-lam0*cs[0]['hinge'],root_restricted_value=rows[0][root],
           old_policy_word_differences={label:sum(a!=b for a,b in zip(prop,raw[label+'.policy'])) for label in ('safe','global','e6')},
           same_E6_joint_PMFS=[candidate[l]==parent[l] for l in range(2)],
           endpoint_metrics={'candidate':cs,'parent':ps,'safe':ss},
           closure_decode_counts=dict(dc),old_eta_rows_identity_reused=276)
        h=cs[0]['hinge']-ss[0]['hinge'];require(h>0 and ss[0]['hinge']==0,'HINGE')
        q=(ps[0]['risk']-1)/(20*h);lam=(cs[0]['net']-ss[0]['net'])/h
        require(q==d['q_continuous'] and lam==d['support_price'] and 0<=q<=1 and lam>=5,'SUPPORT_DOMAIN')
        result['support']={'q':q,'lambda':lam,'initial_lambda':lam0}
        for kind,weight in (('CONT',q),('Q48',d['q_Q48'])):
            if kind=='Q48':
                z=q*(1<<48);require(weight==F(z.numerator//z.denominator,1<<48),'Q48_FLOOR')
            ends=[mix(safe[l],candidate[l],weight) for l in range(2)]
            for l in range(2):
                s=stats(ends[l])
                for k,v in s.items():require(rec(v)==sr['mixtures'][kind]['endpoint_metrics'][l][k],'MIXTURE_METRICS')
                dg=diagnostic(s,ps[l]);sg=sr['mixtures'][kind]['endpoint_Q32_interval_diagnostics'][l]
                for k,v in dg.items():require(sg[k]==v,'DIAGNOSTIC_NOT_NATIVE')
            rep=prior(kind,ends,parent,safe,d,sr['mixtures'][kind]['all_prior'])
            result.setdefault('all_theta_saved_certificates',{})[kind]=rep
        v=values('VALUES');policy=(WORK/'PRICE.policy').read_bytes()
        if lam==lam0:require(v==initial and policy==ip,'PRICE_IDENTITY_REUSE')
        else:certify(nodes,v,policy,lam)
        common=ss[0]['net']-lam*ss[0]['hinge']
        require(common==cs[0]['net']-lam*cs[0]['hinge'],'SUPPORT_LINE')
        upper=v[0]+(lam-5)*(ps[0]['risk']-1)/20-F(1,4)
        all_upper=max(ss[0]['J'],min(d['old_upper'],upper))
        actual=stats(mix(safe[0],candidate[0],q))['J']
        worst=result['all_theta_saved_certificates']['CONT']['worst_J']
        for k,val in dict(Bellman_root=v[0],support_common_value=common,eta1_upper=upper,
          all_eta_upper=all_upper,primary_J=actual,primary_gap=all_upper-actual,robust_gap=all_upper-worst).items():
            require(d[k]==val,'BOUND_DECISION')
        cert=sr['pricing_certificate']
        require(cert['primary_exact_optimality_closed']==(all_upper==actual),'PRIMARY_EQUALITY')
        robust=result['all_theta_saved_certificates']['CONT']['all_theta_four_gates'] and all_upper==worst
        require(cert['robust_exact_optimality_closed']==robust,'ROBUST_EQUALITY')
        q48J=stats(mix(safe[0],candidate[0],d['q_Q48']))['J']
        result['global_bounds']={'eta1_upper':upper,'all_eta_upper':all_upper,'primary_J':actual,
           'primary_gap':all_upper-actual,'robust_gap':all_upper-worst,'robust_exact_equality':robust,
           'Q48_primary_gap':all_upper-q48J,
           'scope':'Original finite graph and declared laws. Other 275 eta bounds are source-bound reuse, not newly solved.'}
        require(sr['initial_pricing_DP_completed_exact']==1 and sr['pricing_DP_completed_exact']==2,'ORIGINAL_DP_COUNTS')
        require(sr['policy_PMF_completed_exact']==2 and sr['counts']['proposals_completed']==1,'ORIGINAL_POLICY_COUNTS')
        result.update(completed=True,method_status=sr['method_status'],original_counts=sr['counts'])
    except BaseException as e:
        result['failure']={'type':type(e).__name__,'message':str(e)[:500]}
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        result.update(CPU_seconds=time.process_time()-tc,wall_seconds=time.monotonic()-tw)
        save('RESULT.json',result)
    print(json.dumps({'completed':result['completed'],'result':digest((HERE/'RESULT.json').read_bytes()),
       'CPU_seconds':result['CPU_seconds'],'failure':result.get('failure')}),flush=True)
    return 0 if result['completed'] else 1

if __name__=='__main__':raise SystemExit(main())
