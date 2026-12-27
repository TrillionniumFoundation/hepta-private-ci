"""Post-confirmation strengthening on near #10 with joint READ/REPAIR bounds."""
import first as study
from first import HERE,STATES,R,np,json,digest,tempfile,subprocess,first,prove,check,CTX
from certify_lower import TARGET,RIVAL,rays
from unittest.mock import patch
from runpy import run_path
from pathlib import Path


def newray(label):
    if label=='large_repair':
        return rays(True)
    large=(label=='large_read')
    assert large or label=='small_both'
    if large:
        m=np.array([1.046649,5.745439,0,.7274,.177815,5.919670,.105626,.385414,.007515,.150833])
        cap=np.tile([.033,.066,.099,.13,.13],(48,1))
    else:
        m=np.array([1.074853,5.657408,.110087,.735291,.023916,5.823163,.119298,.406775,.009129,.027966])
        cap=np.tile([.014,.030,.048,.070,.070],(48,1))
        cap[6]=[.0157,.029,.048,.07,.07]
        cap[14]=[.01542,.0383,.053,.07,.07]
        cap[31]=[.03258,.0478,.064,.08,.08]
    basis=np.array([[0.,0,0,0],[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,-.5],[0,0,0,.5]])
    y=basis[TARGET]-basis[RIVAL]
    assert np.all(m>=0) and y[0,2]==y[4,1]==1 and y[0,3]==-.5 and y[4,3]==.5
    y[0,3]=-.489
    y[4,3]=0. if large else .47
    return m[:,None]*y,m[4]*.282 if large else 0.,cap


def main():
    index,p,t,c=first()
    assert index==10
    old=json.loads((HERE/'first.json').read_bytes())
    assert all(digest(HERE/k)==v for k,v in old['source'].items())
    states=check(p,t)[0]
    for i in set(STATES):
        legal=CTX.legal(p,list(states.values())[i])
        assert legal[4] and legal[5]
    info={}
    with tempfile.TemporaryDirectory(dir=HERE) as folder:
        exe=Path(folder)/'bound'
        subprocess.run(['g++','-std=c++17','-O3','-fno-fast-math','-ffp-contract=off',
                        str(HERE/'bound.cpp'),'-o',str(exe)],check=True)
        alt=run_path(str(HERE/'replay.py'))['build'](folder)
        for label in ['small_both','large_read','large_repair']:
            with patch.object(study,'rays',return_value=newray(label)):
                detail=prove(c,exe,False,4)
                assert detail['excluded']==4,(label,detail)
                detail['bound']=detail['bound'][:5]
                check2=prove(c,alt,False,4)
                check2['bound']=check2['bound'][:5]
                assert check2==detail
            info[label]=detail
    return {'index':index,'branches':info,'alternative_replay':True,
            'source':{f:digest(HERE/f) for f in ('extra.py','first.json','replay.py','certify_lower.py')}}


if __name__=='__main__':
    print(json.dumps(main(),indent=2,sort_keys=True))
