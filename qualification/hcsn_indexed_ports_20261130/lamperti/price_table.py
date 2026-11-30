"""Build the price interpolant from the same fixed, full rollover contract as rollover_cell.py."""
import json
from pathlib import Path
import sys
import numpy as np
from rollover_cell import RolloverCell,load_pricer

if __name__=='__main__':
    pricer=load_pricer(Path(sys.argv[1]))
    cell=RolloverCell(pricer)
    x=np.linspace(0.,2.,257)
    step=2.e-5
    e=np.array([cell.price(y)[0] for y in x])
    slopes=np.r_[0.,[(cell.price(y+step)[0]-cell.price(y-step)[0])/(2*step) for y in x[1:]]]
    Path(sys.argv[2]).write_text(json.dumps(dict(knots=x.tolist(),equity=e.tolist(),slope=slopes.tolist(),gamma=pricer.gamma,
        boundary=pricer.boundary,range=[0,2],interpolant='cubic Hermite with finite-difference knot slopes and original wall derivative'),
        separators=(',',':'))+'\n')