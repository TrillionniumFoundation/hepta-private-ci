"""P354. Descriptive matched ablation on existing public DSADS receipts only."""
import base64
from fractions import Fraction as F
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import re
import sys
import zlib

ROOT = Path(__file__).resolve().parent.parent
DESKTOP = 'ed46a799289c51858f50b1ab04a7962b7e05b55413be553fd40fac9177e0340f'
CLOUD = '6c5a1d662759801e9a62a5fb526884afea7c7263eb0edacfdfcd061ce3edc636'
ORIGIN = 'f42ad7744ecf14151c9fa3a86dfb5b24de9d7cb7ffe956ef5de242983459c77e'
B = (1 << 60)-1
HEADS = 'FRAM'
EDGES = ('F_A','A_M','F_M')
NCLASS = 19

def check(condition,why):
    if not condition:
        raise ValueError(why)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(v):
    return isinstance(v,str) and re.fullmatch('[a-f0-9]{64}',v) is not None

def canonical(x):
    return json.dumps(x,sort_keys=True,allow_nan=False,separators=(',',':')).encode()

def decode_masks(arm):
    check(digest(arm['pred']) and math.isfinite(arm['margin']) and arm['margin']>0,'predictions')
    check(len(arm['correct'])==2,'holdout count')
    people=[]
    for encoded in arm['correct']:
        raw=base64.b64decode(encoded,validate=True)
        check(len(raw)==152,'mask bytes')
        row=[int.from_bytes(raw[j:j+8],'little') for j in range(0,152,8)]
        check(all(0<=mask<=B for mask in row),'padding')
        people.append(row)
    check(type(arm['hits']) is int and arm['hits']==sum(x.bit_count()for row in people for x in row),'hits')
    return people

def load(path,expected,arms):
    raw=Path(path).read_bytes()
    check(0<len(raw)<=65536 and (expected is None or sha(raw)==expected),'reference identity or size')
    d=json.loads(zlib.decompress(base64.b64decode(raw,validate=True)))
    if d.get('stage')!='complete':
        return None,dict(sha256=sha(raw),stage=d.get('stage'),error=d.get('error'),line=d.get('line'))
    check(d['protocol']==('P354-v1' if arms=='FRA' else 'P350-v1') and d['arms']==list(arms),'protocol')
    check(d['origin']==ORIGIN and len(d['projection'])==4 and all(map(digest,d['projection'])),'public input')
    check(len(d['locked'])==len(d['outer'])==4 and d['commit']==sha(canonical(d['locked'])),'freeze')
    check(d['settings'][0]==math.sqrt(.001),'matched regularization')
    for j,(train,test) in enumerate(zip(d['locked'],d['outer'])):
        roster=[i for i in range(1,9)if (i-1)//2 in ((j+2)%4,(j+3)%4)]
        check(train['ids']==roster and test['ids']==[2*j+1,2*j+2],'roster')
        check(train['model_bytes']==[11164]*3 and train['exchange']==428064,'format')
        check(len(train['models'])==len(test['arms'])==3 and all(map(digest,train['models'])),'arms')
        check(len(train['signals'])==len(train['packets'])==4 and
              all(map(digest,train['signals']+train['packets']+[train['header']])),'summaries')
        for arm in test['arms']:decode_masks(arm)
    return d,dict(sha256=sha(raw),stage='complete',commit=d['commit'],numpy=d['numpy'],source=d['source'])

def align(a,b,k):
    check(a['projection']==b['projection'] and a['settings']==b['settings'],'projection and solver settings')
    for m,n,t,u in zip(a['locked'],b['locked'],a['outer'],b['outer']):
        for key in ('signals','header','packets','ids','model_bytes','exchange'):
            check(m[key]==n[key],'training '+key)
        check(m['models'][:k]==n['models'][:k],'head identities')
        if k==2:check(m['M_shadow']==n['models'][2],'M shadow head')
        for j in range(k):
            for tag in ('pred','hits','correct'):
                check(t['arms'][j][tag]==u['arms'][j][tag],'control '+tag)

def scores(table):
    people=[sum(x.bit_count()for x in row)for row in table]
    labels=[sum(x.bit_count()for x in col)for col in zip(*table,strict=True)]
    check(len(people)==8 and len(labels)==19 and sum(people)==sum(labels),'panel shape')
    return dict(total=sum(people),person=people,classes=labels)

def subtract(u,v):
    return [a-b for a,b in zip(u,v,strict=True)]

def pair(source,target,table,counts):
    s,t=counts[source],counts[target]
    p=subtract(t['person'],s['person'])
    c=subtract(t['classes'],s['classes'])
    cells=[[b.bit_count()-a.bit_count() for a,b in zip(row,col)]for row,col in zip(table[source],table[target])]
    check([sum(row) for row in cells]==p and [sum(col) for col in zip(*cells)]==c,'paired deltas')
    plus=scores([[b&~a for a,b in zip(row,col)]for row,col in zip(table[source],table[target])])
    minus=scores([[a&~b for a,b in zip(row,col)]for row,col in zip(table[source],table[target])])
    gain=t['total']-s['total']
    check(gain==sum(c)==sum(p)==plus['total']-minus['total'],'net gain')
    worst_person=min(t['person'])-min(s['person'])
    worst_class=min(t['classes'])-min(s['classes'])
    deletion=gain-max(p)
    gates=dict(total=gain>0,weakest_person=worst_person>=0,weakest_class=worst_class>=0,
               person_floor=min(p)>=-57,class_floor=min(c)>=-24,delete_any_person=deletion>0)
    return dict(gain=gain,person=p,classes=c,recovered=plus,lost=minus,
                weakest_person_delta=worst_person,weakest_class_delta=worst_class,
                delete_one_min=deletion,class_below_floor=[i for i,x in enumerate(c)if x< -24],
                observed_directions=gates,all_six_observed=all(gates.values()),cells=cells)

def fam(tables):
    groups={}
    for code in range(8):
        label=f'{code:03b}'
        rows=[]
        for p in range(8):
            row=[]
            for c in range(19):
                cell=B
                for name,bit in zip('FAM',label):
                    v=tables[name][p][c]
                    cell &= v if bit=='1' else B^v
                row.append(cell)
            rows.append(row)
        groups[label]=scores(rows)
    check(sum(g['total']for g in groups.values())==9120,'FAM total')
    for key,m,n in [('person',8,1140),('classes',19,480)]:
        check(all(sum(g[key][i]for g in groups.values())==n for i in range(m)),'FAM group total')
    return groups

def label_counts(measured,expected_m,patterns,predictions):
    check(measured['M_pred']==expected_m,'M decisions')
    changes={}
    both_wrong_options=[]
    for key in EDGES:
        a,b=key.split('_')
        i,j='FAM'.index(a),'FAM'.index(b)
        wins=sum(n for code,n in patterns.items()if code[i]=='0' and code[j]=='1')
        losses=sum(n for code,n in patterns.items()if code[i]=='1' and code[j]=='0')
        neither=sum(n for code,n in patterns.items()if code[i]==code[j]=='0')
        low=wins+losses
        high=low+neither
        d=measured[key]
        check(type(d)is int and low<=d<=high,'label Hamming bounds')
        check((d==0)==(predictions[a]==predictions[b]),'label hash comparison')
        extra=d-low
        both_wrong_options.append((max(0,extra-neither+patterns['000']),min(extra,patterns['000'])))
        changes[key]=dict(changed=d,unchanged=2280-d,lower=low,upper=high,
                          recovered=wins,lost=losses,wrong_to_other_wrong=extra)
    ds=[d['changed']for d in changes.values()]
    check(2*max(ds)<=sum(ds),'label triangle')
    for k,(lo,hi) in enumerate(both_wrong_options):
        check(lo<=hi and lo<=sum(t[1]for j,t in enumerate(both_wrong_options)if j!=k),'000 feasibility')
    return changes

def line_segment(scores_by_arm,x,y):
    # Mix predictions with a common external probability, never interpolation of parameters.
    lo,hi=F(0),F(1)
    bound_lo=[];bound_hi=[];impossible=[];inequalities=[]
    for c,(u,v,f,r) in enumerate(zip(scores_by_arm[x],scores_by_arm[y],scores_by_arm['F'],scores_by_arm['R'],strict=True)):
        intercept=u-max(f,r)+24
        slope=v-u
        inequalities.append([intercept,slope])
        if slope==0:
            if intercept<0:impossible.append(c)
        else:
            t=F(-intercept,slope)
            if slope>0 and t>=lo:
                bound_lo=bound_lo+[c] if t==lo else [c];lo=t
            if slope<0 and t<=hi:
                bound_hi=bound_hi+[c] if t==hi else [c];hi=t
    return dict(constant_and_slope=inequalities,lower=str(lo),lower_classes=bound_lo,
                upper=str(hi),upper_classes=bound_hi,impossible_flat=impossible,
                feasible=not impossible and lo<=hi)

def det(mat):
    if not mat:return 1
    if len(mat)==1:return mat[0][0]
    return sum(((-1)**j)*n*det([r[:j]+r[j+1:]for r in mat[1:]])for j,n in enumerate(mat[0]))

def balancing(rows):
    # Find nonnegative integer weights equalizing columns of a square payoff submatrix.
    constraints=[[row[c]-row[0]for row in rows]for c in range(1,len(rows))]
    w=[(-1)**j*det([r[:j]+r[j+1:]for r in constraints])for j in range(len(rows))]
    if sum(w)<0:w=[-n for n in w]
    return w if sum(w)>0 and min(w)>=0 else None

def simplex(data):
    # Exact primal and dual witnesses for max_w min_c sum_i w_i D_ic.
    n=len(data['F'])
    payoff=[[h-max(f,r)+24 for h,f,r in zip(data[a],data['F'],data['R'],strict=True)]for a in HEADS]
    for k in range(1,min(4,n)+1):
        for hs in combinations(range(4),k):
            for cs in combinations(range(n),k):
                active=[[payoff[i][c]for c in cs]for i in hs]
                w=balancing(active)
                if w is None:continue
                slack=[sum(t*payoff[i][c]for i,t in zip(hs,w))for c in range(n)]
                opt=slack[cs[0]]
                if min(slack)!=opt:continue
                v=balancing([list(z)for z in zip(*active)])
                if v is None:continue
                upper=[sum(t*row[c]for c,t in zip(cs,v))for row in payoff]
                if max(upper)*sum(w)!=opt*sum(v):continue
                return dict(best_worst_class_slack=str(F(opt,sum(w))),class_only_feasible=opt>=0,
                    static_arm_weights={HEADS[i]:str(F(t,sum(w))) for i,t in zip(hs,w)if t},
                    dual_classes={str(c):str(F(t,sum(v)))for c,t in zip(cs,v)if t},
                    all_class_slacks=[str(F(t,sum(w)))for t in slack],
                    upper_by_arm={a:str(F(t,sum(v)))for a,t in zip(HEADS,upper)})
    raise ArithmeticError('no matching lower and upper witness')

def subgroups(tables):
    # Balanced classes. Distinguish low-support prediction disagreements from actual prevalence.
    result={}
    for f,r in ('00','01','10','11'):
        hits={a:0 for a in HEADS};n=0
        for p in range(8):
            for j in range(19):
                m=(tables['F'][p][j]^(B if f=='0' else 0)) & (tables['R'][p][j]^(B if r=='0' else 0))
                n+=m.bit_count()
                for a in HEADS:hits[a]+=(m&tables[a][p][j]).bit_count()
        result[f+r]=dict(n=n,hits=hits,F_A=hits['A']-hits['F'],A_M=hits['M']-hits['A'])
    check(sum(g['n']for g in result.values())==9120,'strata')
    return result

def weakest(cnt):
    answer={}
    for key,n,offset,size in [('person',2,1,1140),('classes',4,0,480)]:
        order=sorted(range(len(cnt['F'][key])),key=lambda j:(cnt['F'][key][j],j))
        group=order[:n]
        hits={k:sum(cnt[k][key][j]for j in group)for k in HEADS}
        answer[key]=dict(indices=[j+offset for j in group],windows=n*size,hits=hits,
            delta={k:hits[k[2]]-hits[k[0]]for k in EDGES})
    return answer

def compare(path,desktop,cloud=None):
    a,meta=load(path,None,'FRA')
    if a is None:return dict(ablation=meta,comparison='incomplete')
    m,base=load(desktop,DESKTOP,'FRM')
    check(m is not None,'desktop')
    align(a,m,2)
    refs=dict(A=meta,M_desktop=base)
    if cloud:
        c,mirror=load(cloud,CLOUD,'FRM')
        check(c is not None,'cloud')
        align(c,m,3)
        align(a,c,2)
        check(c['commit']==m['commit'],'replicated M freeze')
        refs['M_cloud']=mirror
    tables={arm:[]for arm in HEADS}
    for ab,rob in zip(a['outer'],m['outer'],strict=True):
        for j,k in enumerate('FRA'):tables[k].extend(decode_masks(ab['arms'][j]))
        tables['M'].extend(decode_masks(rob['arms'][2]))
    cnt={k:scores(t)for k,t in tables.items()}
    pairs={x+'_'+y:pair(x,y,tables,cnt)for x,y in [('F','A'),('R','A'),('M','A'),('A','M'),('F','M'),('R','M')]}
    check(pairs['F_A']['gain']+pairs['A_M']['gain']==pairs['F_M']['gain'],'telescoping')
    for key in ('person','classes'):
        check(subtract(pairs['F_M'][key],pairs['A_M'][key])==pairs['F_A'][key],'group telescoping')
    states=fam(tables)
    labels=[]
    for j,(ab,rob) in enumerate(zip(a['outer'],m['outer'],strict=True)):
        d={key:sum(group['person'][2*j:2*j+2])for key,group in states.items()}
        pred={k:t['pred']for k,t in zip('FRA',ab['arms'],strict=True)}
        pred['M']=rob['arms'][2]['pred']
        labels.append(label_counts(ab['disagreements'],pred['M'],d,pred))
    summed={k:{tag:sum(t[k][tag]for t in labels)for tag in labels[0][k]}for k in EDGES}
    for k,v in summed.items():
        for tag in ('recovered','lost'):check(v[tag]==pairs[k][tag]['total'],'label identity')
    by_class={k:v['classes']for k,v in cnt.items()}
    lines={x+'_'+y:line_segment(by_class,x,y)for x,y in combinations(HEADS,2)}
    lower=[max(f,r)-24 for f,r in zip(by_class['F'],by_class['R'])]
    deficit={k:[max(0,a-v)for a,v in zip(lower,u)]for k,u in by_class.items()}
    return dict(stage='complete',scope='matched public development diagnostic only',receipts=refs,
        denominator=dict(total=9120,people=8,per_person=1140,classes=19,per_class=480,cell=60,new_blind=0),
        scores=cnt,paired=pairs,FAM=states,FR_correctness_groups=subgroups(tables),
        F_low_groups=weakest(cnt),identity=dict(aligned_training_packets=16,matched_M_heads=4,matched_M_decisions=4,
            matched_F_R_decisions=8,identical_P350_mirror=bool(cloud),A_model_sha256=[f['models'][2]for f in a['locked']]),
        label_change=dict(overall=summed,folds=labels),class_floor=lower,
        deficits=deficit,min_net_repairs={k:sum(v)for k,v in deficit.items()},
        static_prediction_mixture=dict(edges=lines,all=simplex(by_class)))

if __name__=='__main__':
    args=sys.argv[1:]
    check(len(args)<=3,'compare.py [ablation [desktop [cloud]]]')
    default=ROOT/'recap350/select350.b64'
    ablation=args[0] if args else ROOT/'recap354/select354.b64'
    desktop=args[1] if len(args)>1 else ROOT/'recap353/desktop.b64'
    cloud=args[2] if len(args)>2 else (default if default.exists() else None)
    print(json.dumps(compare(ablation,desktop,cloud),indent=2,sort_keys=True,allow_nan=False))
