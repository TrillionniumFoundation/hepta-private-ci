"""Generate one uniform cubic Hermite table for the original repriced oscillator."""
import sys
import numpy as np
from moving.response import Cell
from moving.relay import Relay


def fixture(path):
    model=Cell(.001,True)
    relay=Relay()
    grid=np.linspace(-.5,.5,8193)
    h=grid[1]-grid[0]
    k,r,dk,dr=model.terms(grid)
    def coeff(z,dz):
        diff=np.diff(z)
        return np.stack((z[:-1],h*dz[:-1],3*diff-h*(2*dz[:-1]+dz[1:]),
                         -2*diff+h*(dz[:-1]+dz[1:])),axis=1)
    table=np.hstack((coeff(k,dk),coeff(r,dr)))
    with open(path,'w') as f:
        print(model.equilibrium()[0][1],relay.rest,relay.unit,file=f)
        np.savetxt(f,table,fmt='%.17g')


if __name__=='__main__':
    fixture(sys.argv[1])
