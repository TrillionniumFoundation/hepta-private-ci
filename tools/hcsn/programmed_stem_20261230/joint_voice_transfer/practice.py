from pathlib import Path
import sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from scope import DEV,Full,Weakened,metrics
from synth import load_page
from flow import model


def examine(path,variants):
    h=load_page(path)
    d=Full()
    out={}
    for key in variants:
        engine=model(h,key)
        text=[d.decode(engine.render(line)) for line in DEV]
        out[key]=dict(text=text,metrics=metrics(DEV,text))
        print(json.dumps({key:out[key]},sort_keys=True),flush=True)
    return out


if __name__=='__main__':
    examine(Path(sys.argv[1]),sys.argv[2:])
