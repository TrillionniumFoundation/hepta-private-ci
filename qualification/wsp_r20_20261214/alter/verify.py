"""No-archive public checks. With R14, regenerate every released output."""
from pathlib import Path
import json, sys
import numpy as np
ROOT=Path(__file__).resolve().parent

def validate():
    load=lambda k:json.loads((ROOT/(k+'.json')).read_text())
    main,c,d,ref=[load(k) for k in ('results','constrained','masks','exact')]
    writes=0
    for key,model in main.items():
        rows=model['rows']
        assert len(rows)==45 and model['restored']==91
        writes+=model['restored']
        for kind,choice in model['selection'].items():
            terms={k:v for k,v in rows.items() if k.startswith(kind+'_')}
            assert len(terms)==9 and choice==min(terms,key=lambda k:(terms[k]['dev'][2],terms[k]['s']))
            assert model['selected'][kind]==terms[choice]['test']
        assert sum(v['image']['budget'] for v in rows.values())==(33 if key=='readout' else 0)
        for row in rows.values():
            assert row['changes_vs_latest']==row['action_changes']==0
            assert row['passes']==[0,0] and row['both']['hits']==9
            assert abs(row['test'][2]-.5*sum(row['test'][:2]))<1e-14
        assert d[key]['observed'][:3]==rows['alter_1.0']['test']
        assert d[key]['inverses']==d[key]['draws']+1==128
        writes+=d[key]['inverses']
    for name in ('published_moments','centered','balanced'):
        rows=c[name]['arm']
        assert len(rows)==9
        assert c[name]['choice']==min(rows,key=lambda k:(rows[k]['dev'][-1],float(k)))
        for row in rows.values():
            assert row['words']==768 and row['raw']<=1
            assert row['action_changes']==0 and row['passes']==[0,0]
    assert c['restored']==55 and ref['inverses']==1
    assert ref['hash']==c['oracle']['hash']
    assert ref['lower_floor']/ref['denominator']<=c['oracle']['lower']<=c['oracle']['readback']['test'][2]<=ref['upper_ceil']/ref['denominator']
    assert writes+c['restored']+ref['inverses']==494

def synthetic():
    # Direct least squares on vectorized rows, independent of the projected formula.
    rng=np.random.default_rng(481)
    for i in range(64):
        X=rng.normal(size=(17,6))
        Y=rng.normal(size=(13,6))
        B=rng.normal(size=(4,2))
        P=rng.normal(size=(4,6))
        A=rng.normal(size=(2,6))
        s=10**rng.uniform(-3,3)
        mu=10**rng.uniform(-5,1)
        N=X.T@X/len(X)
        G=Y.T@Y/len(Y)
        M=N+s*G+mu*np.eye(6)
        A0=np.linalg.pinv(B)@P
        estimate=A0+np.linalg.solve(M,((A-A0)@N).T).T
        def features(Z):
            return np.kron(Z,B)
        def labels(Z,C):return (Z@C.T).ravel()
        x=X/np.sqrt(len(X))
        y=Y*np.sqrt(s/len(Y))
        z=np.eye(6)*np.sqrt(mu)
        dense=np.vstack([features(t) for t in (x,y,z)])
        target=np.r_[labels(x,B@A),labels(y,P),labels(z,P)]
        solution=np.linalg.lstsq(dense,target,rcond=None)[0].reshape(6,2).T
        np.testing.assert_allclose(solution,estimate,rtol=1e-10,atol=1e-10)

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    synthetic()
    validate()
    print('PASS 64 independent projection checks, nominations, rollback counts, and oracle bounds')
    if len(sys.argv)>1:
        import subprocess
        for script,name in [('alter','results'),('constrained','constrained'),('exact','exact'),('masks','masks')]:
            output=subprocess.check_output([sys.executable,'-B',str(ROOT/(script+'.py')),sys.argv[1]])
            assert output==(ROOT/(name+'.json')).read_bytes(),script
            print('PASS',script,flush=True)
