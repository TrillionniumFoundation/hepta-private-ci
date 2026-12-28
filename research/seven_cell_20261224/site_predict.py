"""New process per read of the saved selection. No outcome or training directory."""
from pathlib import Path
import sys
import time

from room_data import check, digest, encode
from site_data import HERE, read
from site_native import Native, bound, keep


def predict(exe,abi,source,selected,root):
    start = time.monotonic_ns()
    pin = read(HERE/"site_pin.json")
    for k,h in pin["files"].items():
        check(digest((HERE/k).read_bytes())==h,"pinned source")
    model = read(selected)
    original = read(HERE/"site_training.json")
    check(digest(selected.read_bytes())==original["selection"] and model==original["selected"],
          "saved selection")
    view = bound(source,"c.json")
    check(len(view)==211 and view[0]["row"]==6529,"chronology")
    rt = Native(root,exe,abi,pin["exe"])
    raw = rt.heads("c",view,model["models"])
    check(raw["heads"][:2]==model["heads"],"actual selected head use")
    output = [[r["row"],*r["scores"],model["frequency_q24"]] for r in raw["records"]]
    keep(root/"predictions.json",encode(output))
    return dict(selected=original["selection"],n=len(view),elapsed_ns=time.monotonic_ns()-start,
                forecasts=digest(encode(output)),native=rt.finish(),
                pin=digest((HERE/"site_pin.json").read_bytes()),
                training=digest((HERE/"site_training.json").read_bytes()))


if __name__=="__main__":
    result = predict(*(Path(arg) for arg in sys.argv[1:]))
    sys.stdout.buffer.write(encode(result))
