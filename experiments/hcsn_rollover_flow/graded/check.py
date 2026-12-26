"""Recompile, run and compare the late-read chains and precision sweeps."""
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from implicit.cell import TABLE

ROOT=Path(__file__).resolve().parent


def run():
    with tempfile.TemporaryDirectory() as tmp:
        exe=str(Path(tmp)/"chain")
        subprocess.run(["g++","-std=c++17","-ffp-contract=off","-O3",str(ROOT/"chain.cpp"),
                        "-o",exe],check=True)
        r=subprocess.run([exe],input=TABLE.tobytes(),capture_output=True,check=True)
    for name,header,buf,n in (
        ("chain","run,gain,gradient,min_suffix,max_suffix,max_offset,finite_difference_error",r.stdout,32),
        ("precision","run,read_error,first_outside,max_offset",r.stderr,96)
    ):
        rows=np.loadtxt(BytesIO(buf),delimiter=',')
        assert len(rows)==n and np.isfinite(rows).all()
        if name=="chain":
            assert (rows[:,5]<4e-7).all() and (rows[:,6]<3e-6).all()
            full=rows[rows[:,1]==1]
            assert len(full)==16 and full[:,3].min()>.9918 and full[:,4].max()<1.0083
            assert rows[rows[:,1]<1,3].min()>.60
        else:
            for e in np.unique(rows[:,1]):
                group=rows[rows[:,1]==e]
                assert len(group)==16
                print(e,"outside band",np.sum(group[:,2]>0),"of",len(group))
        path=ROOT/(name+".csv")
        if "--write" in sys.argv:
            path.write_bytes(header.encode()+b"\n"+buf)
        old=np.loadtxt(path,delimiter=",",skiprows=1)
        if name=="chain":
            np.testing.assert_array_equal(rows[:,:2],old[:,:2])
            np.testing.assert_allclose(rows[:,2:5],old[:,2:5],rtol=1e-5)
            np.testing.assert_allclose(rows[:,5],old[:,5],atol=2e-10)
        else:
            np.testing.assert_array_equal(rows[:,:3],old[:,:3])


if __name__=="__main__":
    assert __debug__
    run()
