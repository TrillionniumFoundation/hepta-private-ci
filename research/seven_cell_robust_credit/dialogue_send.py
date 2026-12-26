"""Transmit one arm's purchased history only after its order vector exists."""
from pathlib import Path
import json
import sys
from dialogue_native import Native
from dialogue_source import check,digest,dump,read


def send(api,free,history,orders,arm,folder,document):
    book=json.loads(document.read_bytes())
    check(arm in book["orders"] and digest(free/"turns")==book["free"],"arm and inputs")
    vector=orders/(arm+".bin")
    check(digest(vector)==book["orders"][arm],"order commitment")
    count=total=0
    folder.mkdir(mode=0o700)
    with (folder/"packets").open("xb") as out:
        for req,row,(index,context) in zip(vector.read_bytes(),read(free/"turns"),read(history/"turns"),strict=True):
            check(index==row[0] and len(context)==min(3,2*row[3]),"public time")
            payload=dump(context) if req else b""
            sent=api.call("act",req,row[3],len(payload))
            check(sent==len(payload),"exact byte count")
            total+=sent
            count+=req
            if req:
                out.write(payload)
    return dict(arm=arm,orders=count,bytes=total,payload=digest(folder/"packets"),
                history=digest(history/"turns"),ticket=digest(document),calls=dict(api.calls),source=digest(Path(__file__)))


if __name__=="__main__":
    api=Native(Path(sys.argv[1]))
    try:
        f,h,o,a,d,j=sys.argv[2:]
        print(json.dumps(send(api,Path(f),Path(h),Path(o),a,Path(d),Path(j)),sort_keys=True,indent=2))
    finally:
        api.close()
