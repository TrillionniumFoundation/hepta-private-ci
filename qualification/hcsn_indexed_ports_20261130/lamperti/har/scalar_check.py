"""Independent recursive check against the unsplined full contract and scalar adaptive integration."""
import argparse
import json
from pathlib import Path
import sys
import numpy as np
from scipy.integrate import quad
from scipy.stats import invgauss
from har import PriceTable


def main():
    ap=argparse.ArgumentParser();ap.add_argument('cell_dir',type=Path);ap.add_argument('pricer',type=Path)
    ap.add_argument('table',type=Path);ap.add_argument('out',type=Path);args=ap.parse_args()
    sys.path.insert(0,str(args.cell_dir))
    from rollover_cell import RolloverCell,load_pricer
    cell=RolloverCell(load_pricer(args.pricer))
    tab=PriceTable(args.table.read_bytes())
    def coord(x):
        return quad(lambda u:cell.variance(u)**-.5,0,x,epsabs=3e-12,epsrel=3e-12)[0]
    # scipy receives the inverse-Gaussian mean parameter/shape ratio and the shape as scale.
    def hit(distance,time):
        if distance==0: return 1.
        return invgauss.cdf(time,1/(.25*distance),scale=distance**2)
    reset=coord(.2)
    a=np.array([[.04,.76,.228,.444],[.76,.04,.517,.432],[.552,.165,.047,.496],
                [.19,.19,.19,.19],[.044,.045,.046,.047],[.759,.758,.757,.756]])
    values,_,_=tab.features(a[:,None,:],'financial',np.zeros(2),True)
    rows=[]
    for i,inputs in enumerate(a):
        for j,(n,horizon) in enumerate(zip((1,1,2,3),(.5,1.2,1.5,2.4))):
            p1=hit(coord(inputs[j]),.8)
            x2=float(np.clip((1+inputs[(j+1)%4])/(.65+.7*p1)-1,0,1.8))
            exact=hit(coord(x2)+(n-1)*reset,horizon-(n-1)*.08)
            rows.append({'sample':i,'column':j,'second_margin':x2,'reference':float(exact),
                         'compiled':float(values[i,j]),'error':abs(float(exact-values[i,j]))})
    err=max(q['error'] for q in rows)
    assert err<2e-6
    args.out.write_text(json.dumps({'maximum_two_layer_absolute_error':err,'rows':rows},indent=2)+'\n')


if __name__=='__main__':
    main()
