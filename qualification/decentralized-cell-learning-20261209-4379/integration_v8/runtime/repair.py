"""One-pass correction from other groups only. All discrete comparisons use exact integers."""
from pathlib import Path
from itertools import product,permutations
from collections import Counter
from math import lcm
import json,sys
import numpy as np
from blocks import influence,sha

root=Path(__file__).resolve().parent
read=lambda p:json.loads(p.read_bytes())
perms=list(permutations(range(4)))
def best(scores):
    m=max(scores)
    return scores.index(m) if scores.count(m)==1 else -1
def fitted(A,labels):
    return [[sum(r for r,c in zip(row,labels,strict=True) if c==j) for j in range(4)] for row in A]
def totals(mat):
    return [sum(row[k] for row,k in zip(mat,p,strict=True)) for p in perms]
def start(data):
    rows=read(data/'PANEL.json')
    X=(data/'q24.bin').read_bytes()
    raw=read(data/'VERIFIED.json')
    assert raw['q24_sha256']==sha(X) and [r['key'] for r in rows]==raw['keys']
    Q=np.frombuffer(X,dtype='<i4').reshape(len(rows),1024).astype(np.int64)
    assert 1024*int(np.max(abs(Q)))**2 < 2**63
    actions=['sum','count','maximum','minimum']
    tr=sorted([i for i,r in enumerate(rows) if r['split']=='train'],key=lambda i:(rows[i]['group'],rows[i]['key']))
    assert len(tr)==24 and [rows[i]['group'] for i in tr]==np.repeat(np.arange(6),4).tolist()
    te=[i for i,r in enumerate(rows) if r['split']!='train']
    ty=tuple(actions.index(rows[i]['action']) for i in tr)
    assert all(ty[g:g+4] in perms for g in range(0,24,4))
    # Matrix preparation uses features only. A test row never uses any other test row.
    G=Q[tr]@Q[tr].T;L=Q[tr]@Q[te].T
    U,D=influence(G,L,list(range(24)))
    chunks=[list(range(i,i+4)) for i in range(0,24,4)]
    donors=[]
    for idx in chunks:
        cross,d=influence(G,G,idx)
        donors.append((cross,d))
    J=lcm(*(d for m,d in donors))
    # A[g][s] transports the source block s to g. Self transport is not available.
    A=[[None if g==s else [[v*(J//d) for v in M[k]] for k in chunks[g]]
        for s,(M,d) in enumerate(donors)] for g in range(6)]
    return A,J,U,D,ty,te,tr,rows

def certify(A,J,old,restricted):
    report=[]
    for g in range(6):
        true=old[g*4:g*4+4]
        cases=[]
        for other in perms:
            if other==true:continue
            gap=0;loss=[]
            for s in range(6):
                if g==s:continue
                M=A[g][s]
                # table[r][j] is the contribution to the target permutation gap
                # if the donor's r-th training row is labeled j.
                table=[[sum(M[i][r]*(int(true[i]==j)-int(other[i]==j)) for i in range(4)) for j in range(4)] for r in range(4)]
                clean=sum(row[z] for row,z in zip(table,old[4*s:4*s+4],strict=True))
                tiny=min(totals(table)) if restricted else sum(map(min,table))
                assert clean>=tiny
                gap+=clean;loss.append(clean-tiny)
            cases.append([gap-sum(sorted(loss,reverse=True)[:b]) for b in range(6)])
        worst=[min(col) for col in zip(*cases,strict=True)]
        report.append(dict(group=g,budget_0_to_5=[v/J for v in worst],signs=''.join('+' if v>0 else '-' if v<0 else '0' for v in worst)))
    return report

def repair(A,supplied):
    choices={'row':[],'assignment':[],'vote':[]}
    for target in range(6):
        forecasts=[]
        for s,M in enumerate(A[target]):
            if M is None:continue
            forecasts.append(fitted(M,supplied[4*s:4*s+4]))
        assert len(forecasts)==5
        scores=[[sum(m[i][j] for m in forecasts) for j in range(4)] for i in range(4)]
        choices['row'].extend(best(r) for r in scores)
        a=best(totals(scores))
        choices['assignment'].extend(perms[a] if a!=-1 else (-1,)*4)
        votes=Counter(best(totals(m)) for m in forecasts)
        z=[j for j,b in votes.items() if j!=-1 and b>=3]
        choices['vote'].extend(perms[z[0]] if z else (-1,)*4)
    return {k:tuple(l) for k,l in choices.items()}

def main(data):
    A,J,U,D,truth,te,tr,rows=start(data)
    real_y=[['sum','count','maximum','minimum'].index(rows[k]['action']) for k in te]
    cert={k:certify(A,J,truth,k=='permutation') for k in ['free','permutation']}
    result={'source':sha(Path(__file__).read_bytes()),'blocks':sha((root/'blocks.py').read_bytes()),
        'protocol':sha((root/'REPAIR_PROTOCOL.json').read_bytes()),'keys':[rows[i]['key'] for i in tr],
        'q24_sha256':sha((data/'q24.bin').read_bytes()),'test_keys':[rows[i]['key'] for i in te],
        'bounds':cert,'cases':{},'primary':'assignment','test_actions_by_row_only':True}
    out={};label_cache={}
    def grade(labels):
        if labels not in label_cache:
            if -1 in labels:pred=[-1]*len(te)
            else:pred=[best(v) for v in fitted(U,labels)]
            label_cache[labels]=(''.join('+' if a==b else '?' if a==-1 else '-' for a,b in zip(pred,real_y,strict=True)),pred)
        return label_cache[labels]
    for g in range(6):
        for change in product(range(4),repeat=4):
            altered=truth[:4*g]+change+truth[4*g+4:]
            models=repair(A,altered)
            models['uncorrected']=altered
            for name,labels in models.items():
                q,p=grade(labels);hits=q.count('+')
                if name not in out:
                    out[name]=dict(restored=0,changed=0,rejected=0,ops=0,nominal=None,histogram=Counter(),
                        covered=[True]*len(te),can_restore=[True]*6,
                        witness=None,lowest=len(te)+1,unique_errors_restored=0)
                r=out[name]
                r['ops']+=1
                r['restored']+=int(labels==truth);r['changed']+=int(-1 not in labels and labels!=truth)
                r['rejected']+=int(-1 in labels)
                r['unique_errors_restored']+=int(labels==truth and altered!=truth)
                r['histogram'][hits]+=1
                if altered==truth:
                    r['nominal']=dict(correct=hits,unattempted=q.count('?'),labels_recovered=labels==truth)
                if hits<r['lowest']:
                    r['lowest']=hits
                    r['witness']={'group':g,'new_actions':change,'reconstructed':labels,'holds':q}
                r['covered']=[b and c=='+' for b,c in zip(r['covered'],q,strict=True)]
                for k in range(6):
                    r['can_restore'][k]&=truth[k*4:k*4+4]==labels[k*4:k*4+4]
    assert [q['signs'][1]=='+' for q in cert['free']]==out['assignment']['can_restore']
    for name,r in out.items():
        assert r['ops']==1536 and r['restored']+r['changed']+r['rejected']==r['ops']
        r['safe_count']=sum(r['covered'])
        print(name,r['nominal'],r['unique_errors_restored'],r['rejected'],r['safe_count'],r['lowest'],r['can_restore'])
    print('margin',[c['signs'] for c in cert['free']])
    result.update(cases=out,distinct_corruptions=1530,clean_repeated=6,matrix_denominator_bits=D.bit_length())
    with (data/'REPAIR.json').open('x') as f:json.dump(result,f,indent=2)
if __name__=='__main__':main(Path(sys.argv[1]) if len(sys.argv)>1 else root)
