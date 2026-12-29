"""Independent integer optimum, physical flow and method comparison. Python standard library."""
import ast
import base64
import hashlib
import io
import itertools
import json
import lzma
import math
from pathlib import Path
import struct
import sys
import zipfile

HERE = Path(__file__).resolve().parent
HELPER = HERE.parent/'cell_review_independent_20261229'
PLAN = HERE.parents[2]/'research/hcsn_cell_balanced_integer_20261229'
if hashlib.sha256((HELPER/'check.py').read_bytes()).hexdigest()!='d5271e3071bb76c12a6aa3f8a9a5e12877f279a9071ec9c4e281fc7a88d5bc43':
    raise ValueError('independent verifier')
sys.path.insert(0,str(HELPER))
import check as ck

require = ck.require
sha = ck.digest
cert = ck.certify
J = range(4)
NAMES = ('cold','warm','slsqp','late_only','raw','refined')
SLOTS = dict(same_total=[1],cold=[2],warm=range(3,7),slsqp=range(7,11),
             late_only=range(11,15),raw=range(15,19),refined=range(19,23))
FREEZE = 'bffe1e3588ab2ee7e5ea8942bcc30332cbbc6ba5d1ab28a3cd5ac2dfdfaafa42'


def integer_array(b,dtype):
    require(b.startswith(b'\x93NUMPY\x01\x00'),'npy')
    start = 10+int.from_bytes(b[8:10],'little')
    header = ast.literal_eval(b[10:start].decode('ascii'))
    shape = header['shape']
    require(header['descr']==dtype and header['fortran_order'] is False and
            all(type(k)==int and k>0 for k in shape),'integer data')
    data = b[start:]
    a = struct.unpack('<%d%s'%(math.prod(shape),{'|u1':'B','<i4':'i'}[dtype]),data)
    for k in reversed(shape[1:]):
        a = tuple(a[j:j+k] for j in range(0,len(a),k))
    return a,sha(data)


def unpack(obj):
    r = obj['report']
    require(obj['run']['exit_code']==0 and r['ok'] and not r['gates'] and not r['total_failed'] and
            r['input_freeze']==FREEZE and r['training_steps']==r['updates']==0,'execution')
    lock = ck.doc(PLAN/'FREEZE.json',FREEZE)
    plan = ck.doc(PLAN/'PRE_RUN.json',lock['files']['PRE_RUN.json']['sha256'])
    require(obj['run']['pack_sha256']==ck.doc(PLAN/'TRANSPORT.json')['zip_sha256'],'transport')
    require(r['physical_rows']==10534 and r['rows']==458 and r['balanced_totals']==6638,'counts')
    for k,num in r['metrics'].items():
        limit = {'flow':'flow','early':'output','final':'output','projection':'z',
                 'positive_second_difference':'curvature'}.get(k,'utility')
        require(0<=num<=plan['thresholds'][limit],k)
    data = base64.b85decode(obj['arrays_b85'])
    require(len(data)==r['xz_bytes'] and sha(data)==r['xz_sha256'],'LZMA')
    dec = lzma.LZMADecompressor(memlimit=2**27)
    b = dec.decompress(data,max_length=2**24)
    require(dec.eof and not dec.unused_data and len(b)==r['bytes'] and sha(b)==r['sha256'],'arrays')
    arrays = {}
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        require(len(z.namelist())==10 and len(set(z.namelist()))==10,'ten arrays')
        for key,dtype,h in [('counts','|u1','counts_sha256'),('axis','<i4','table_sha256')]:
            arrays[key],actual = integer_array(z.read(key+'.npy'),dtype)
            require(actual==r['seal'][h],key)
        for k in ('contexts','early','final','value','z','continuous','candidate_totals','reference_totals'):
            raw = z.read(k+'.npy')
            arrays[k] = ck.npy(raw)
            if k=='continuous':
                require(sha(raw[10+int.from_bytes(raw[8:10],'little'):])==r['seal']['continuous_sha256'],'controls')
    require(len(r['statuses'])==48 and [v['context'] for v in r['statuses']]==list(range(37,85)),'status coverage')
    expected = ['balanced','same_total','cold']+[m+'_'+str(s) for m in NAMES[1:] for s in ck.SEEDS]
    require(r['seal']['slots']==expected,'slot order')
    return r,arrays,plan


def references(d,z):
    for i in range(37):
        arms = [d['q']['conditional_q'][24+i]]
        arms.extend(d['q']['warm_q'][s][i] for s in J)
        arms.extend(d['q']['slsqp_q'][s][i] for s in J)
        arms.extend(d['q']['late_only_q'][s][24+i] for s in J)
        arms.extend(d['scores']['raw_q'][s][i] for s in J)
        arms.extend(d['scores']['refined_q'][s][i] for s in J)
        require(tuple(arms)==z['continuous'][i],'old continuous')


def check_new(d,r,z,errors):
    failures = [0]*4
    coldwarm = 0
    slsqp = 0
    for i,c in enumerate(z['contexts'][37:],37):
        a = z['continuous'][i]
        st = r['statuses'][i-37]
        for q in a[:5]:
            calc = ck.evaluate(c,q)
            coldwarm += int(calc['gap']>1e-8)
        for s in J:
            raw = a[13+s]
            cert(errors,'new_actor',ck.actor(d['weights'][s],c),raw,5e-13)
            cert(errors,'new_late',ck.conditional(raw[0][0],ck.late_target(c)),a[9+s])
            gap = ck.evaluate(c,raw)['gap']
            cert(errors,'new_raw_gap',gap,st['raw_gap'][s])
            triggered = gap>.005
            failures[s] += int(triggered)
            require(st['gated'][s]['triggered']==triggered,'original trigger')
            require(a[17+s]==(a[5+s] if triggered else raw),'gated action')
            status = st['forced'][s]
            forced = ck.evaluate(c,a[5+s])
            cert(errors,'new_forced_gap',forced['gap'],status['observed_gap'])
            slsqp += int(not status['optimizer_success'] or not status['target_passed'] or forced['gap']>1e-5)
    return dict(raw_failure_counts=failures,conditional_above_target=coldwarm,forced_failure_count=slsqp)


def aggregate(rows):
    out = dict(unique_cases=len(rows),balanced_mean=math.fsum(a[0] for a in rows)/len(rows))
    for method,slots in SLOTS.items():
        gain = [a[0]-a[j] for a in rows for j in slots]
        out[method] = dict(pairs=len(gain),wins=sum(x>3e-11 for x in gain),ties=sum(abs(x)<=3e-11 for x in gain),
                           losses=sum(x< -3e-11 for x in gain),mean_gain=math.fsum(gain)/len(gain),
                           worst_gain=min(gain),best_gain=max(gain))
    return out


def best_tie(c,k,q):
    b,d,cost = c
    a = 51*b/160
    def late_pay(x,h):
        y = math.expm1(-a*((x+h)/k))/math.expm1(-a)
        return -(1-y)**2-cost*b*h/k
    x = q[0]
    remain = k-sum(x)
    require(max(x)-min(x)<=1 and x==tuple(sorted(x,reverse=True)) and remain>=0,'balanced')
    for j,row in enumerate(q[1:]):
        require(sum(row)==row[j] and 0<=row[j]<=remain,'target only')
        require(max(late_pay(x[j],h) for h in range(remain+1))-late_pay(x[j],row[j])<2e-12,'late optimum')


def candidate_totals(c,k):
    # Recompute every constrained late count directly. No target peak rule.
    b,d,price = c
    a = b*51/160
    g = [-math.expm1(-a*i/k)/-math.expm1(-a) for i in range(k+1)]
    def gain(t,h):
        return -(1-g[t+h])**2-b*price*h/k
    result = []
    for m in range(k+1):
        x = tuple((m+3-i)//4 for i in J)
        y = [max(range(k-m+1),key=lambda h:gain(t,h)) for t in x]
        q = (tuple(t/k for t in x),)+tuple(tuple(n/k if i==j else 0. for i in J) for j,n in enumerate(y))
        result.append(ck.evaluate(c,q)['value'])
    return result


def run(receipt,new,old,physical):
    raw = receipt.read_bytes()
    r,z,plan = unpack(json.loads(raw))
    d = ck.inputs(new,old,physical)
    contexts = d['scores']['contexts']+tuple(itertools.product(plan['budget'],plan['deadline'],plan['cost']))
    require(z['contexts']==contexts and len(contexts)==len(set(contexts))==85 and
            not set(contexts[37:]).intersection(d['q']['contexts']),'cohorts')
    table = tuple((i,k) for i in range(85) for k in plan['old_k' if i<37 else 'new_k'])
    require(z['axis']==table and len(table)==458,'table')
    references(d,z)
    errors = {}
    status = check_new(d,r,z,errors)
    reference_states = 0
    orbit_count = 0
    groups = {'development':[],'known':[],'new':[]}
    by_k = {str(k):[] for k in plan['new_k']}
    for n,(i,k) in enumerate(table):
        context = contexts[i]
        reference_states += math.comb(k+4,4)
        optimum,orbits = ck.discrete(context,k)
        orbit_count += orbits
        totals = candidate_totals(context,k)
        cert(errors,'per_total',totals,z['candidate_totals'][n][:k+1],5e-11)
        cert(errors,'per_total_dp',totals,z['reference_totals'][n][:k+1],5e-11)
        cert(errors,'global',optimum,max(totals),5e-11)
        choices = z['counts'][n]
        require(len(choices)==len(z['value'][n])==23 and sum(choices[1][0])==sum(choices[2][0]),'ablation')
        for j,row in enumerate(choices):
            policy = tuple(tuple(v/k for v in part) for part in row)
            if j<2:
                best_tie(context,k,row)
            else:
                require(policy==ck.quantize(z['continuous'][i][j-2],k),'rounding')
            obs = (z['early'][n][j],z['final'][n][j])
            analytic = ck.evaluate(context,policy)
            actual = ck.evaluate(context,policy,observed=obs)
            cert(errors,'closed_output',obs,(analytic['y0'],analytic['y1']),2e-12)
            cert(errors,'physical_value',actual['value'],z['value'][n][j],5e-11)
            cert(errors,'physical_z',actual['z'],z['z'][n][j],5e-11)
            if j==0:
                cert(errors,'physical_optimum',actual['value'],optimum,5e-11)
            require(actual['value']-optimum<=5e-11,'upper bound')
        key = 'development' if i<36 else 'known' if i==36 else 'new'
        groups[key].append(z['value'][n])
        if key=='new':
            by_k[str(k)].append(z['value'][n])
    require(reference_states==r['early_states'],'full DP state count')
    checks = r['challenges']
    require(checks['guard_rejected']==checks['guard_cases']==8 and checks['skew_gain']>1e-4 and
            checks['off_target_second_difference']>1e-7,'outside-domain evidence')
    return dict(receipt_sha256=sha(raw),frozen_sha256=FREEZE, independent_orbits=orbit_count,
                unpruned_reference_states=reference_states,balanced_totals=6638,early_optima=458,
                physical_policies=10534,new_contexts=48,new_context_budget_pairs=384,errors=errors,
                new_continuous_controls=status,negative_controls=checks,
                paired_by_group={k:aggregate(v) for k,v in groups.items()},
                new_by_k={k:aggregate(v) for k,v in by_k.items()},
                development_by_k={str(k):aggregate(groups['development'][j::2]) for j,k in enumerate((12,24))},
                torch_in_review=False,training_steps=0)


if __name__=='__main__':
    require(len(sys.argv)==5,'review.py RECEIPT COMPARISON_ROOT ORIGINAL_ROOT PHYSICAL_ROOT')
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
