"""Independent saved-artifact audit and original-LP column identity; no new DP."""
from collections import defaultdict
from fractions import Fraction as F
from math import gcd
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import struct
import sys
import time

BASE=Path('/home/qian-qi/wsp-active-support-7b12-v1-recovery')
WORK=BASE/'run_rog_v1'/'work'
SOURCE=BASE/'source'
AUDIT=BASE/'saved_audit_v1'
RESULT_SHA='b04c2b1618132f77acf7adbfb49e4db990f4215c6212bdf3335d8cff957f159f'
FREEZE_SHA='f750382884872b80bea78183010b29fc46d833b6e4b1dabbb9c396ce1e564c4b'
COST=F(1,100)

def require(c,m):
    if not c:raise ValueError(m)

def digest(b):
    return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}

def write(name,obj):
    p=AUDIT/name
    b=(json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
    require(len(b)<1024**2,'AUDIT_SIZE')
    with p.open('xb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    fd=os.open(AUDIT,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def take_f(raw,pos):
    require(pos+9<=len(raw),'F_HEADER')
    sign,n,d=struct.unpack_from('>BII',raw,pos);pos+=9
    require(sign in (0,1) and 1<=n<=8192 and 1<=d<=8192 and pos+n+d<=len(raw),'F_LENGTH')
    aa,bb=raw[pos:pos+n],raw[pos+n:pos+n+d]
    require((n==1 or aa[0]!=0) and bb[0]!=0,'F_MINIMAL')
    a,b=int.from_bytes(aa,'big'),int.from_bytes(bb,'big')
    require(gcd(a,b)==1 and not(a==0 and sign),'F_CANONICAL')
    return F(-a if sign else a,b),pos+n+d

def enc_f(x):
    a=abs(x.numerator).to_bytes(max(1,(abs(x.numerator).bit_length()+7)//8),'big')
    b=x.denominator.to_bytes((x.denominator.bit_length()+7)//8,'big')
    return struct.pack('>BII',int(x<0),len(a),len(b))+a+b

def rec(x):
    a=x*(1<<32);lo=a.numerator//a.denominator;hi=-((-a.numerator)//a.denominator)
    return {'fraction_sha256':hashlib.sha256(enc_f(x)).hexdigest(),
            'numerator_bits':abs(x.numerator).bit_length(),'denominator_bits':x.denominator.bit_length(),
            'Q32_interval':[lo,hi],'display_not_used_for_decisions':float(x)}

def atoms(raw,pos,n,den):
    out={};previous=None
    for _ in range(n):
        reward,pos=take_f(raw,pos)
        require(pos+5<=len(raw),'ATOM_HEADER')
        calls,size=struct.unpack_from('<BI',raw,pos);pos+=5
        require(1<=calls<=7 and 1<=size<=8192 and pos+size<=len(raw),'ATOM_SIZE')
        bb=raw[pos:pos+size];pos+=size
        require(bb[0]!=0,'ATOM_MINIMAL')
        num=int.from_bytes(bb,'big');key=(reward,calls)
        require(0<num<=den and (previous is None or previous<key),'ATOM_ORDER')
        out[key]=F(num,den);previous=key
    require(pos==len(raw),'ATOM_TRAILING')
    return out

def old_pmf(raw):
    magic,n,ds=struct.unpack_from('<8sII',raw)
    require(magic in (b'HPTSPM1\0',b'HPTGPM1\0') and 1<=n<=1932 and 1<=ds<=8192,'OLD_PMF')
    den=int.from_bytes(raw[16:16+ds],'big');require(den>0,'DEN')
    out=atoms(raw,16+ds,n,den);require(sum(out.values(),F())==1,'PMF_MASS')
    return out

def new_pmf(law):
    out={};total=None;common=None
    for part in range(4):
        raw=(WORK/('PMF_L%d_PART%d.private.bin'%(law,part))).read_bytes()
        magic,start,n,total0,ds=struct.unpack_from('<8sIIII',raw)
        require(magic==b'HPTPMF2\0' and start==500*part and 0<=n<=500 and 1<=total0<=1932,'NEW_PMF')
        den=int.from_bytes(raw[24:24+ds],'big');require(1<=ds<=8192 and den>0,'NEW_DEN')
        if total is None:total,common=total0,den
        require(total0==total and den==common and n==min(500,max(0,total-start)),'PART_COVERAGE')
        rows=atoms(raw,24+ds,n,den)
        require(not(set(rows)&set(out)),'DUPLICATE_ATOM');out.update(rows)
    require(len(out)==total and sum(out.values(),F())==1,'COMPLETE_PMF')
    return out

def stats(pmf):
    mean=sum((r*p for (r,n),p in pmf.items()),F())
    calls=sum((n*p for (r,n),p in pmf.items()),F())
    hinge=sum((max(-r-1,F())*p for (r,n),p in pmf.items()),F())
    rem=F(1,20);tail=F()
    for (r,n),p in sorted(pmf.items()):
        x=min(rem,p);tail-=r*x;rem-=x
        if rem==0:break
    require(rem==0,'TAIL')
    risk=20*tail;net=mean-COST*calls
    return dict(mean=mean,calls=calls,hinge=hinge,risk=risk,net=net,J=net-risk/4,F_eta1=net-5*hinge-F(1,4))

def decimals(v):
    if isinstance(v,F):return rec(v)
    if isinstance(v,dict):return {str(k):decimals(x) for k,x in v.items()}
    if isinstance(v,(list,tuple)):return [decimals(x) for x in v]
    return v

def interrupt(sig,frame):
    raise TimeoutError('AUDIT_BUDGET')

def run():
    require(sys.flags.optimize==0,'NO_OPTIMIZE')
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_CPU,(10,12))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    signal.signal(signal.SIGXCPU,interrupt);signal.signal(signal.SIGALRM,interrupt);signal.alarm(15)
    startc,startw=time.process_time(),time.monotonic()
    answer={'schema':'hepta-active-support-saved-audit-v1','completed':False,
            'new_DP':0,'new_PMF_propagations':0,'new_LP':0,'new_Actor':0,
            'new_policy_candidates':0,'new_worlds':0,'new_gradients':0,
            'scope':'Saved result arithmetic, original column identity, support reachability only; no occupancy/probability propagation.'}
    write('RUN_INTENT.json',dict(answer,source=digest(Path(__file__).read_bytes()),
                                inputs_result_sha256=RESULT_SHA,automatic_retry=False))
    try:
        fr=(SOURCE/'SOURCE_FREEZE.json').read_bytes();require(hashlib.sha256(fr).hexdigest()==FREEZE_SHA,'SOURCE_FREEZE')
        for row in json.loads(fr)['files']:
            require(digest((SOURCE/row['file']).read_bytes())=={k:row[k] for k in ('bytes','sha256')},'SOURCE_PIN')
        rb=(WORK/'RESULT.json').read_bytes();require(hashlib.sha256(rb).hexdigest()==RESULT_SHA,'RESULT_PIN')
        require(rb==(WORK/'SUMMARY.json').read_bytes(),'RESULT_SUMMARY')
        res=json.loads(rb);require(res['completed'] is True,'ORIGINAL_COMPLETE')
        for name,p in res['artifact_manifest'].items():
            raw=(WORK/name).read_bytes();require(digest(raw)=={k:p[k] for k in ('bytes','sha256')},'ARTIFACT_PIN')
            require(p['state'] in ('COMPLETE','NOT_PRODUCED'),'ARTIFACT_STATE')
            if p['state']=='NOT_PRODUCED':require(raw==b'HPTEMPTY','EMPTY_SLOT')
        require(len(res['artifact_manifest'])==23,'INVENTORY')
        private=WORK/'private_source';pins=json.loads((SOURCE/'INPUT_PINS.json').read_bytes())['files']
        raw={}
        for n,p in pins.items():
            raw[n]=(private/'inputs'/n).read_bytes();require(digest(raw[n])==p,'INPUT_PIN')
        proposal=(WORK/'PROPOSAL.policy').read_bytes();require(len(proposal)==396,'POLICY_LENGTH')
        old_policies={label:raw[label+'.policy'] for label in ('safe','global','e6')}
        candidate=[new_pmf(i) for i in range(2)]
        parents=[old_pmf(raw[prefix+'_e6.pmf.bin']) for prefix in ('learned_exact','archived_independent')]
        safe=[old_pmf(raw[prefix+'_safe.pmf.bin']) for prefix in ('learned_exact','archived_independent')]
        cs,ps,ss=map(lambda xs:[stats(x) for x in xs],(candidate,parents,safe))
        for tag,values in [('candidate_endpoint_metrics',cs),('parent_endpoint_metrics',ps),('safe_endpoint_metrics',ss)]:
            for law in range(2):
                for name,value in values[law].items():require(rec(value)==res[tag][law][name],'METRIC_VALUE')
        b=(WORK/'DECISIONS.private.bin').read_bytes()
        magic,n=struct.unpack_from('<8sI',b);require(magic==b'HPTDEC1\0' and n==9,'DECISIONS_HEADER')
        decisions={};pos=12
        for _ in range(n):
            length=b[pos];pos+=1;name=b[pos:pos+length].decode('ascii');pos+=length
            require(name not in decisions,'DECISION_DUPLICATE');decisions[name],pos=take_f(b,pos)
        require(pos==len(b),'DECISION_TRAILING')
        require(decisions['support_price']==(cs[0]['net']-ss[0]['net'])/cs[0]['hinge'],'PRICE_IDENTITY')
        require(decisions['q_continuous']==(ps[0]['risk']-1)/(20*cs[0]['hinge']),'RATIO_IDENTITY')
        require(decisions['support_price']<5 and res['method_status']=='UNIQUE_RATIO_OR_PRICE_OUTSIDE_PREDECLARED_DOMAIN','DOMAIN_REJECTION')
        require(res['pricing_DP_call_interval']==[0,0] and res['policy_PMF_call_interval']==[2,2],'ORIGINAL_COUNTS')
        sys.path.insert(0,str(AUDIT));sys.path.insert(0,str(private));sys.path.insert(0,str(private/'reused'))
        import old_lp_core
        import input_contract
        import graph_core
        counts=defaultdict(int)
        bindings={key:pins[name] for key,name in (
            ('closure_layout','CLOSURE_LAYOUT.private.json'),('key_list','AUGMENTED_KEYS.private.json'),
            ('original_program','PROGRAM.private.json'),('world','world.json.gz'))}
        nodes=input_contract.primary(private/'inputs',bindings,counts)
        graph=old_lp_core.construct(nodes);problem=old_lp_core.at_eta(graph,F(1),ps[0])
        dual=raw['LP_DUALS.private.bin'];ordinal,count,*words=struct.unpack_from('<II399d',dual,8)
        require((ordinal,count)==(184,399),'SAVED_DUAL_RECORD')
        y=tuple(-F(x) for x in words[:396]);u=tuple(max(-F(x),F()) for x in words[396:])
        require(u[:2]==(F(),F()) and decisions['proposal_price']==5+u[2],'SAVED_PRICE')
        rows=[];numeric=defaultdict(int)
        for node in nodes:rows.append(graph_core.scores(node,y,5+u[2],numeric,'saved_score_audit'))
        residuals=[]
        for j,(state,action) in enumerate(graph['variables']):
            dualcol=sum((v*y[i] for i,v in problem['columns'][j]),F())
            dualcol+=sum((row[j]*mult for row,mult in zip(problem['A'],u)),F())
            residual=problem['c'][j]-dualcol
            require(residual==rows[state][action]-y[state],'COLUMN_SCORE_IDENTITY')
            residuals.append(residual)
        cert=old_lp_core.dual_upper_sparse(problem,y,u)
        require(cert['upper']==decisions['old_upper'],'OLD_UPPER_RECONSTRUCTION')
        require(len(residuals)==1453 and max([F()]+residuals)==cert['max_positive_residual'],'ALL_RESIDUALS')
        reach={0};todo=[0]
        while todo:
            s=todo.pop();action=proposal[s]
            require(action in nodes[s]['legal'],'LEGAL_SAVED_POLICY')
            for p,ch in nodes[s]['edges'].get(action,()):
                if p and ch not in reach:reach.add(ch);todo.append(ch)
        node_defects=[y[i]-max(rows[i].values()) for i in range(396)]
        rowdef={i:y[i]-rows[i][proposal[i]] for i in sorted(reach)}
        true=cs[0]['net']-(5+u[2])*cs[0]['hinge']
        answer.update(completed=True,original_result=digest(rb),source_freeze_sha256=FREEZE_SHA,
            artifact_manifest_entries=23,all_fixed_artifacts_verified=25,input_files_verified=len(pins),
            exact_candidate_equals_E6_joint_PMF=[candidate[i]==parents[i] for i in range(2)],
            proposal_word_differences={k:sum(a!=b for a,b in zip(proposal,p)) for k,p in old_policies.items()},
            proposal_reachable_node_count=len(reach),
            reachable_action_counts={str(a):sum(proposal[i]==a for i in reach) for a in range(6)},
            reachable_E6_action_differences=sum(proposal[i]!=old_policies['e6'][i] for i in reach),
            reconstructed_endpoint_metrics={'candidate':cs,'parent':ps,'safe':ss},
            scalar_support={'q':decisions['q_continuous'],'price':decisions['support_price'],
                            'lambda0':5+u[2],'candidate_true_price_utility':true,'saved_root_potential':y[0],
                            'root_potential_minus_candidate_true_utility':y[0]-true,
                            'root_potential_minus_safe_true_utility':y[0]-ss[0]['net']},
            column_diagnosis={'columns':1453,'node_order_and_input_closure_bound':True,
                'all_column_residuals_equal_score_minus_y':True,'exact_reconstructed_original_upper':cert['upper'],
                'max_positive_residual':cert['max_positive_residual'],
                'minimum_Bellman_defect':min(node_defects),'maximum_Bellman_defect':max(node_defects),
                'positive_Bellman_defect_nodes':sum(x>0 for x in node_defects),
                'selected_reachable_defects':rowdef,'saved_affine_arithmetic_counts':dict(numeric),
                'root_action_scores':rows[0],
                'interpretation':'A certified upper potential need not equal the least Bellman fixed point on off-optimal branches. Greedy extraction is not justified by the residual upper certificate.'},
            raw_probability_closure_decode_counts=dict(counts),
            decoded_joint_PMFs=6,automatic_retry=False)
    except BaseException as e:
        answer['failure']={'type':type(e).__name__,'message':str(e)[:500]}
    finally:
        signal.alarm(0);signal.signal(signal.SIGXCPU,signal.SIG_IGN)
        answer.update(CPU_seconds=time.process_time()-startc,wall_seconds=time.monotonic()-startw)
        write('RESULT.json',decimals(answer))
    print(json.dumps({'completed':answer['completed'],'result':digest((AUDIT/'RESULT.json').read_bytes()),
                      'CPU_seconds':answer['CPU_seconds'],'wall_seconds':answer['wall_seconds'],
                      'failure':answer.get('failure')},sort_keys=True),flush=True)
    return 0 if answer['completed'] else 1

if __name__=='__main__':raise SystemExit(run())
