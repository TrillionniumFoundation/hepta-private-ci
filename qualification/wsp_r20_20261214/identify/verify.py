"""Check released aggregates, exercise exact clipping, optionally test private traces."""
from circuit import Path,np,json,sys,study,law,FACTORS,run,gelu,effective,softmax,TREAT
from piecewise import R,setup,evaluate,direct,vertices
from itertools import product
import reach

HERE=Path(__file__).parent
def read(stem):return json.loads((HERE/(stem+'.json')).read_text())

def public():
    cube=read('circuit')
    box=read('box')
    res=read('effects')
    res['utility']={key:value for file in res['utility'].values() for key,value in read(Path(file).stem).items()}
    assert len(res['utility'])==12
    outer=read('reach')
    ref=read('interval')
    assert box['words']==2313 and box['changed']==2214
    assert len(set(cube['corners']))==16 and len(cube['cases'])==len(box['cases'])==8
    assert min(case.get('refined_seen',case['seen_min']) for case in box['cases'].values())>3.6e-6
    for key in cube['cases']:
        assert cube['cases'][key]['min_reached']>2.65e-5
        assert cube['cases'][key]['undecided']==cube['cases'][key]['changed_unreached']
    for phase in ['C','F','CF']:
        for name,axes in [('scores','SKHR'),('split','SKabcd')]:
            g=res[name][phase]['effects']
            a=np.sum([g['sh_'+x]['known'] for x in axes],axis=0)
            np.testing.assert_allclose(a,g['total']['known'],atol=1e-13,rtol=0)
    c=res['scores']['CF']
    assert c['labels']==226 and c['inputs']==232 and c['joint_assignments']==7**6
    assert all(b<0 for a,b in c['effects']['train_0']['complete'])
    assert all(a<0<b for a,b in c['effects']['train_1']['complete'])
    total=0
    for table in res['utility'].values():
        for mode,record in table.items():
            total+=record['proof']['vertices']
            for key in ['out_Q','sh_Q','mixed_KQ','111']:
                assert record['CF'][key]['bound']['sign']==-1
            for key in ['out_Q','sh_Q','mixed_KQ']:
                assert record['CF'][key]['delete_one']['sign']==-1
            for phase in ['C','F','CF']:
                for key,row in record[phase].items():
                    t,v=row['bound'],row['independent']
                    assert v['lo']-1e-12<=t['lo']<=t['hi']<=v['hi']+1e-12
    assert total==19552
    for n in [64,128,256]:
        g=outer['original_'+str(n)]['outcomes']
        assert g['C']['paths']==8 and g['F']['paths']==1
        assert g['C']['best_case'][0]<-7.24 and g['F']['best_case'][1]<-.55
        assert g['F']['min_gaps']==[2,2,1]
    assert outer['prefix_286']['radius']==.109 and outer['prefix_340']['radius']==.122
    for key,values in [('286',ref['prefix_first_three']),('340',[ref['prefix_later']])]:
        for a,b in zip(outer['prefix_'+key]['lower'],values,strict=True):
            assert b>0 and abs(a-b*1e-11)<3e-11
    return total

def synthetic():
    # Both signs share one unknown. Their utilities cannot simultaneously be +4.
    m=np.zeros((4,2))
    m[0]=np.nan
    p=np.array([[1,0,0,0],[-1,0,0,0]])
    A,C,S,V=setup(p,m,R(1,10))
    scores=[sum(evaluate(S,x)) for x in vertices(A,C,len(V))]
    assert min(scores)==-8 and max(scores)==0
    # Two unknowns per trajectory, with known nonlinear clipping before and after.
    m=np.array([[2.,.25],[np.nan]*2,[np.nan]*2,[6.,.5]])
    p=np.array([[1,-1,0,0],[0,-1,-1,0],[0,0,-1,-1]])
    f=R(1,4)
    A,C,S,V=setup(p,m,f)
    def contrast(x):
        a,b,c=evaluate(S,x)
        assert [a,b,c]==direct(p,m,f,x,V)
        return a-2*b+c
    vals=[contrast(x) for x in vertices(A,C,len(V))]
    for t in product(range(-9,10),repeat=2):assert min(vals)<=contrast(t)<=max(vals)

def private(path):
    ans,a,d,act,_=study(path)
    assert ans['corners']==read('circuit')['corners']
    # Probe independent scalar mixtures and perturb logits at opposite corners.
    rng=np.random.default_rng(120251)
    for i in range(32):
        t={}
        for k in FACTORS:
            mix=rng.integers(2,size=a.cur[k].shape) if i<16 else rng.random(a.cur[k].shape)
            t[k]=(mix*a.cur[k]+(1-mix)*a.par[k]).astype('<f4').astype(float)
        H=a.H.copy()
        H[:,:,:4]=gelu(a.S+a.Z@(effective(t,1)-a.P).T)
        z=H@(a.w+effective(t,3)[0]-a.p)+a.bias
        for j,(s,k,q) in enumerate(TREAT):
            raw=(z if s else np.broadcast_to(z[:79].mean(0),z.shape))
            scores=raw+rng.choice([-1e-6,1e-6],size=raw.shape)
            u=run(d,scores[None],k,q)[3][0]
            assert np.array_equal(u,act[j])
    # Exhaustive tapes in the original relaxed family. Use direct backward recursion.
    tab=reach.possible(a,d,a.r1+1e-6,a.r3+1e-6)[0]
    for name,start in [('C',120),('F',240)]:
        rows=[]
        for t in product(*(reach.local(tab[i:i+4]) for i in range(start,start+120,4))):
            p=np.array(t).ravel()
            vals=[]
            for lag,fee in product(range(3),[0.,.1,.25,.5]):
                cash=d['Y_pay'][start:start+120,lag]
                v=np.where(p,p*cash[:,0]-cash[:,1]-fee,0.)
                def backward(n):
                    x=0
                    for r in v.reshape(-1,n).T[::-1]:x=np.where(np.isnan(r),4,np.clip(r+15*x/16,-4,4))
                    return x.sum()
                vals.append([backward(4),backward(40)])
            rows.append(vals)
        ref=read('reach')['original_128']['outcomes'][name]
        np.testing.assert_allclose(np.max(rows,axis=0)[5],ref['nominal'],atol=1e-12,rtol=0)
        np.testing.assert_allclose(np.max(rows,axis=(0,1)),ref['best_case'],atol=1e-12,rtol=0)

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    print('checked aggregate summaries covering',public(),'vertices')
    synthetic()
    print('exact two-sign and two-coordinate synthetic checks passed')
    if len(sys.argv)>1:
        private(Path(sys.argv[1]))
        print('32 mixed F32 interventions x 8 controls and 9 tapes x 12 stress cells passed')
