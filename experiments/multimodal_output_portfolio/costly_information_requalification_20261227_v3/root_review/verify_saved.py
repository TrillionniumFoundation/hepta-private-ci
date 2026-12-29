"""Independent original-byte and exact-rational review, with no DP replay."""
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent/'ndu_costly_information_requalification_v3'
P = F(1,2000)
E = F(1297036692682703,288230376151711744)
R = F(1297036692682703,144115188075855872)
RHO, KAPPA, A = F(3,32), F(1,32), F(3,16)
LOSS = {0:(F(1),F(1)),1:(F(1,4),F(1)),8:(F(1),F(1,4)),9:(F(3,8),F(3,8))}


def pin(raw):
    return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}


def decode(value):
    if type(value) is list:
        return [decode(x) for x in value]
    if type(value) is dict:
        if set(value)=={'numerator','denominator'}:
            return F(int(value['numerator']),int(value['denominator']))
        if set(value)=={'tuple'}:
            return tuple(decode(x) for x in value['tuple'])
        return {k:decode(v) for k,v in value.items()}
    return value


def load(path):
    return decode(json.loads(path.read_text()))


def f(y):
    return (1+RHO)*y+KAPPA*y**3


def main():
    began=time.monotonic();index=load(ROOT/'COMPLETE_ORIGINAL_INDEX.json')
    for row in index['members']:
        p=ROOT/row['name']
        if p.is_symlink() or pin(p.read_bytes())!={k:row[k] for k in ('bytes','sha256')}:
            raise ValueError('Complete original index: '+row['name'])
    handoff=load(ROOT/'HANDOFF.json');archive=ROOT/'ACTUAL_V3.original.zip'
    if pin(archive.read_bytes())!={k:handoff['archive'][k] for k in ('bytes','sha256')}:
        raise ValueError('Whole original V3 archive')
    members={}
    with zipfile.ZipFile(archive) as z:
        infos=z.infolist()
        if len(infos)!=49 or len({i.filename for i in infos})!=49:
            raise ValueError('Exactly49 distinct archive members')
        for i in infos:
            if i.is_dir() or i.filename.startswith('/') or '..' in Path(i.filename).parts:
                raise ValueError('Regular relative original members')
            raw=z.read(i);members[i.filename]=pin(raw)
            if len(raw)!=i.file_size or raw!=(ROOT/'actual_v1'/i.filename).read_bytes():
                raise ValueError('Whole archive member/CRC/EOF and local original equality')
    actual=ROOT/'actual_v1';science=actual/'science'
    for stem in ('SOURCE','INPUT'):
        if (actual/(stem+'_BEFORE.json')).read_bytes()!=(actual/(stem+'_AFTER.json')).read_bytes():
            raise ValueError('Unchanged frozen '+stem)
    terminal=load(actual/'STATUS.original.json');result=load(science/'RESULT.json')
    if terminal['status']!='SUCCEEDED' or terminal['exit_code']!=0 or result['passed'] is not True:
        raise ValueError('Actual complete success')
    if result['attempted_cases']!=10 or result['historical_total_after_this_run']!=21:
        raise ValueError('All new and old actual attempts retained')
    for row in result['completed_cases']:
        if pin((science/row['return']['name']).read_bytes())!={k:row['return'][k] for k in ('bytes','sha256')}:
            raise ValueError('Every complete top-level return')
    tree_rows=0;path_rows=0;enumerations=[]
    for name,count,accuracy,depth,budget in (('E01',20,F(4,5),1,42),('E02',404,F(4,5),2,42),
                                           ('E03',404,F(4,5),2,41),('E04',404,F(1,2),2,42)):
        saved=load(science/(name+'.RETURN.json'))
        reference=[decode(json.loads(line)) for line in (science/(name+'.REFERENCE_RETURNS.jsonl')).read_text().splitlines()]
        if len(reference)!=count or [x['index'] for x in reference]!=list(range(count)):
            raise ValueError('Every fixed reference tree, in order')
        feasible=0;winner_found=False
        for item in reference:
            row=item['return'];poly={};maximum=0
            if sum(v['joint_probability'] for v in row['paths'])!=1:
                raise ValueError('Normalized complete physical law')
            for v in row['paths']:
                history=v['history'];n=len(history);bits=v['mask'].bit_count();theta=v['theta']
                probability=F(1,2)
                for signal in history:
                    probability*=accuracy if signal==theta else 1-accuracy
                cash=E+n*R+(n+2+bits)*P
                work=2+19*n+bits
                if (n>depth or v['joint_probability']!=probability or v['cash']!=cash
                        or v['resource']!=work or v['terminal_exponential_loss']!=LOSS[v['mask']][theta]):
                    raise ValueError('Every exact path probability, cost, work and terminal payoff')
                poly[cash]=poly.get(cash,F())+probability*LOSS[v['mask']][theta]
                maximum=max(maximum,work);path_rows+=1
            if tuple(sorted(poly.items()))!=row['moment_polynomial'] or maximum!=row['max_path_resource']:
                raise ValueError('Every exact reference exponential polynomial and path budget')
            if row['admissible']!=(maximum<=budget):
                raise ValueError('No expected-budget substitution')
            feasible+=row['admissible']
            winner_found|=row==saved['independent_best']
        if not winner_found or feasible!=saved['feasible'] or saved['bellman']['moment']!=saved['independent_best']['moment_polynomial']:
            raise ValueError('Saved Bellman optimum joins a complete independent original return')
        expected=((E+2*R+5*P,F(1,5)),(E+2*R+6*P,F(3,25))) if name=='E02' else ((E+4*P,F(3,8)),)
        if saved['bellman']['moment']!=expected:
            raise ValueError('Analytically derived optimum exponential polynomial')
        tree_rows+=count;enumerations.append({'case':name,'trees':count,'feasible':feasible})
    roots=load(science/'COMPLETE_C0_CERTIFICATES.json')
    if len(roots)!=5:
        raise ValueError('All five actual successful nonlinear roots')
    for c in roots:
        weights=c['weights'];normalized=tuple(w/sum(weights) for w in weights)
        margin=min(normalized)*4-2*A*F(27,20)
        if (margin!=c['whole_box']['strict_margin'] or margin<=0
                or c['width']!=c['result'][1]-c['result'][0] or not 0<=c['width']<=F(1,1<<160)):
            raise ValueError('Actual whole-box margin and full root width')
        for corner in c['corners']:
            low,high=corner['root_interval'];left,right=corner['rhs_interval']
            if f(low)-left!=corner['left_residual'] or f(high)-right!=corner['right_residual']:
                raise ValueError('Literal exact polynomial endpoint residuals')
            if f(low)>left or f(high)<right:
                raise ValueError('Exact root bracketing')
        if c['result']!=(c['corners'][0]['root_interval'][0],c['corners'][1]['root_interval'][1]):
            raise ValueError('Monotone corner outer interval')
    for name in ('C01','C02'):
        c=load(science/(name+'.RETURN.json'));domain=c['all_policy_domain']
        if c['result']['policy']!=('emit',9) or domain['terminal_exp_partial_sum']!=F(67,16):
            raise ValueError('Fixed recursive utility and terminal bound')
        for row in domain['induction']:
            lo,hi=row['children'];newlo,newhi=row['node']
            rhs=lo-A*((hi-lo)/2)**2;witness=newlo+R+P
            if rhs!=row['RHS_lower'] or f(witness)-rhs!=row['exact_lower_residual'] or f(witness)>rhs:
                raise ValueError('All-policy, not selected-policy, domain induction')
    for name in ('R01','R02','R03'):
        row=load(science/(name+'.RETURN.json'))
        if row['actual_type']!='ValueError' or row['rejected'] is not True:
            raise ValueError('Actual expected rejection')
    addendum=load(ROOT/'COMPARISON_SCOPE_ADDENDUM.json')
    for row in addendum['rows']:
        old=tuple(F(x) for x in row['controlled_immediate_stop_gain'])
        free=tuple(F(x) for x in row['free_static_gain'])
        if free!=tuple(v-2*P for v in old):
            raise ValueError('Correct free-static comparator, without entry and critic charges')
    report={'schema':'ndu.costly-information.root-original-review.v3','passed':True,
        'indexed_originals':len(index['members']),'archive_members':members,
        'complete_reference_trees':tree_rows,'complete_physical_paths':path_rows,'enumerations':enumerations,
        'exact_C0_root_endpoint_pairs':2*len(roots),'all_policy_domain_induction':True,
        'three_actual_rejections':True,'free_static_comparator_separately_verified':True,
        'elapsed_seconds':time.monotonic()-began,'new_DP_model_target_native_or_qualification_runs':0,
        'scope':'Read all original bytes and independently recompute saved rational path/endpoint identities; transcendental enclosure uses the reviewed inherited vendor, not a second independent transcendental implementation.',
        'historical_attempts':21,'old_lost_payload_not_restored':True}
    p=HERE/'ROOT_REVIEW.json'
    with p.open('x') as stream:
        json.dump(report,stream,sort_keys=True,indent=2);stream.write('\n')
    print(json.dumps({'passed':True,'review':{'path':str(p),**pin(p.read_bytes())},
                      'trees':tree_rows,'paths':path_rows,'new_qualifications':0},sort_keys=True))


if __name__=='__main__':
    main()
