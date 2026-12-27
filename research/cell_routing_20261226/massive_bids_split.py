"""Local public calibration inputs. No test requests are used in bid formation."""
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
import sys
import zlib
import numpy as np

from massive_data import FRONT,N,ROOT
from massive_growth import problem
from massive_panel import body,require


def calibration():
    task,_,_,_,tests,_ = problem()
    x = tests["v"].x[N:FRONT]
    label = task.action[N:FRONT]
    cells = task.peer[N:FRONT]
    code = np.rint(x*31).astype("i1")
    require(np.array_equal(x,code.astype(float)/31) and np.all(code[:,63]==31),"encode")
    output = []
    for rank in range(4):
        yes = cells==rank
        require(yes.sum()==118,"dev")
        data = np.column_stack([code[yes,:63],label[yes]]).astype("i1").tobytes()
        output.append(dict(peer=rank,raw=sha256(data).hexdigest(),
                           packed=b64encode(zlib.compress(data,9)).decode()))
    return output


if __name__=="__main__":
    for i,part in enumerate(calibration()):
        name = "bids_dev"+str(i)+".json"
        packet = body(part)+b"\n"
        with (Path(sys.argv[1])/name).open("xb") as f:
            f.write(packet)
        print(name,len(packet),sha256(packet).hexdigest())
