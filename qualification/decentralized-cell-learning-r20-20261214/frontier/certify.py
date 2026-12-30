"""Verify committed words without an optimizer and bound final score rounding at fixed hidden values."""
from replay import *

def witnesses(H,truth,coef,certificate,actual):
    blocked=certificate['edges']
    for w in blocked:
        i,j=w['row'],w['position']
        t,r=w['true'],w['higher']
        assert truth[i,j]==t and r!=t
        q=score(H[i].copy(),coef).astype('f4')[j]
        assert q[t]==w['true_score'] and q[r]==w['higher_score']
        assert q[r]>q[t] or (q[r]==q[t] and r<t)
        assert t in actual or r in actual
    def covers(rows):
        return all(w['true'] in rows or w['higher'] in rows for w in blocked)
    for k in range(certificate['n']):
        assert not any(covers(rows) for rows in combinations(ALL,k))
    assert all(covers(rows) for rows in certificate['masks'])

def certify(a):
    H,d=cached(a.work)
    p,t,*_=inputs(a.archive,a.index)
    proof=json.loads((HERE/'separation.json').read_text())
    models,counts=installed(t,p,proof)
    xmax=1.
    for i in range(0,len(H),256):
        xmax=max(xmax,float(np.max(np.abs(H[i:i+256]))))
    reports={}
    for name,info in proof.items():
        m=models[name]
        y,ids=labels(d,name)
        W=head(m)
        info2,viol,_=quantify(H,ids,y,W,0.)
        assert not viol and info2['bad_slots']==0
        witnesses(H,y,head(t),info['lower'],counts[name]['output_rows'])
        witnesses(H,y,head(p),info['original_output_lower'],counts[name]['all_output_rows'])
        # Both global max activation and weighted sum are rounded upward to integer upper bounds.
        bound=int(np.ceil(xmax)+1)*int(np.ceil(np.abs(W).sum(1).max())+1)
        gamma=300*2.**-53/(1-300*2.**-53)
        # Factor two per coefficient bound permits displayed rounding slack.
        error=2*(gamma*bound+(1+gamma)*bound*2.**-24+2.**-149)
        assert info2['min_margin']>2*error
        reports[name]=dict(min_checked_margin=info2['min_margin'],max_absolute_score_bound=bound,
                           score_error_limit=error,rows=counts[name],positions=48*len(ids),
                           inequalities=48*len(ids)*6)
    return reports

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    a=parser().parse_args()
    out=certify(a)
    if a.verify:
        assert out==json.loads((HERE/'certificate.json').read_text())
        print('verified changed rows and positive rounding margins')
    else:print(json.dumps(out,indent=2,sort_keys=True))
