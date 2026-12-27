"""Repeat the box checks without C++ tanh. Integer enclosures at 1/1024 anchors."""
from certify_lower import HERE,verify_states,get,execute,tempfile,digest,json,subprocess,Path,sys
from fractions import Fraction

B=1<<110


def bracket(k):
    """Bound tanh(k/1024) with integer endpoints in units of 1/B."""
    assert 0<=k<=16*1024
    g=k*(B>>42)
    lo=g-(g**3+3*B*B-1)//(3*B*B)
    hi=g
    for _ in range(32):
        lo=(2*lo*B*B)//(B*B+lo*lo)
        hi=-((-2*hi*B*B)//(B*B+hi*hi))
    assert 0<=lo<=hi<=B and (hi-lo)*(1<<53)<B
    return lo,hi


def build(folder):
    p=Path(folder)
    anchors=[]
    for k in range(16*1024+1):
        lo,hi=bracket(k)
        x=float(Fraction(lo+hi,2*B))
        assert max(abs(Fraction(x)-Fraction(v,B)) for v in (lo,hi))<Fraction(1,2**51)
        anchors.append(x.hex())
    header='#include <cmath>\n#include <cstdlib>\nstatic const double TAB[]={'+','.join(anchors)+'};\n'
    alt=r'''
double grid_tanh(double z){
    const double a=std::abs(z);
    if(!(a<=16))std::abort();
    const int i=int(a*1024+.5);
    const double t=TAB[i],d=a-double(i)/1024;
    const double val=t+(1-t*t)*d*(1+d*(-t+d*(t*t-1./3.)));
    return z<0 ? -val : val;
}
'''
    raw=(HERE/'bound.cpp').read_text()
    assert raw.count('tanh(')==2
    (p/'independent.cpp').write_text(header+alt+raw.replace('tanh(','grid_tanh('))
    target=p/'outer'
    subprocess.run(['g++','-std=c++17','-O3','-fno-fast-math','-ffp-contract=off',
                    str(p/'independent.cpp'),'-o',str(target)],check=True)
    return target


def run():
    previous=json.loads((HERE/'lower.json').read_bytes())
    assert all(digest(HERE/k)==h for k,h in previous['source'].items())
    p,t,c=get()
    verify_states(p,t,c)
    report={}
    with tempfile.TemporaryDirectory(dir=HERE) as mount:
        exe=build(mount)
        for label,far in [('large',True),('small',False)]:
            row=execute(c,far,exe)
            old=previous['branches'][label]
            assert row['inputs']==old['inputs']
            report[label]=dict(same_counts=old['counts']==row['counts'],
                               supports=sum(x['supports'] for x in row['cost'].values()),
                               boxes=sum(x['boxes'] for x in row['cost'].values()))
            print(label,report[label],file=sys.stderr,flush=True)
    return dict(results=report,grid=16385,source={f:digest(HERE/f) for f in ('lower.json','replay.py')})


if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
