"""Pack public PenDigits and a public He–Xiong table for the offline provider."""
import base64
import io
import sys
import zlib
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"direct_bias"))
from study import source
sys.path.pop(0)
from finite_link import price,RANGE

def build(archive,dest):
    x,y,xt,yt=source(archive)
    t=np.linspace(0,RANGE,1025)
    eq=np.array([price("equity",a) for a in t])
    l=np.array([price("credit",a) for a in t])
    n=np.column_stack([(eq-eq[0])/(eq[-1]-eq[0]),(l-l[-1])/(l[0]-l[-1])])
    generic=np.column_stack([(t/RANGE)**2,(1-t/RANGE)**2])
    out=io.BytesIO()
    np.savez(out,x=x.astype("uint8"),y=y.astype("uint8"),xt=xt.astype("uint8"),yt=yt.astype("uint8"),
             native=n.astype("float32"),generic=generic.astype("float32"))
    data=base64.b64encode(zlib.compress(out.getvalue(),9)).decode()
    path=Path(__file__).with_name("experiment.py")
    dest.write_text(path.read_text()+"\nPAYLOAD="+repr(data)+"\nif __name__=='__main__':\n    main(PAYLOAD)\n")
if __name__=="__main__":
    build(Path(sys.argv[1]),Path(sys.argv[2]))
