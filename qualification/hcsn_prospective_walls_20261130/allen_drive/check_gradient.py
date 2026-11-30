"""Check the full discrete adjoint and all three supervised voltage/count/time terms on a development prefix."""
import json
import numpy as np
from fit import ARMS,Dataset,Kernel,ROOT,STARTS,Weights,read_data


def main():
    kernel=Kernel();data=read_data('dev');n=1600;sl=slice(150,150+n)
    subset=Dataset(np.array([0,n],np.int32),data.current[sl].copy(),data.response[sl].copy(),data.spikes[sl].copy(),data.mask[sl].copy(),np.full(n,1/n),[-67.],[data.sweeps[0]])
    panel=Weights(subset);p=np.array(STARTS[1]);results={}
    for arm in ARMS:
        value,g,_,_,parts=kernel.apply(panel,arm,p,reverse=True);rows=[]
        for step in (3e-5,3e-6,3e-7,3e-8,3e-9):
            fd=[]
            for i in range(len(p)):
                plus=p.copy();minus=p.copy();plus[i]+=step;minus[i]-=step
                fd.append((kernel.apply(panel,arm,plus)[0]-kernel.apply(panel,arm,minus)[0])/(2*step))
            e=abs(g-np.array(fd));rows.append(dict(step=step,difference_max=float(e.max()),scaled_max=float(max(e/(1+abs(g)))),difference=e.tolist()))
        results[arm]=dict(value=value,components=parts.tolist(),gradient=g.tolist(),finite_differences=rows)
        print(arm,[(r['step'],round(r['scaled_max'],9)) for r in rows],flush=True)
        assert min(r['scaled_max'] for r in rows)<5e-6
    (ROOT/'gradient.json').write_text(json.dumps(results,indent=2)+'\n')


if __name__=='__main__':main()
