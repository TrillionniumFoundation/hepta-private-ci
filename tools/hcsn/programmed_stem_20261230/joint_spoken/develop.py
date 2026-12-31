import sys,json
from pathlib import Path
from features import Reference,fields,HERE
from study import metadata,packed,fit,development
from corpus import fetch,labels
from waveform import need


def compute(page,folder):
    ref=Reference(page)
    g,y,_=labels('trial')
    signals=fetch(folder,'trial')
    x=fields(ref,signals)
    check=development(ref,x,y,g)
    check['long_segments']=sum(len(w)>4096 for w in signals)
    w=fit(x,y)
    return check,metadata(ref,w,len(y)),packed(w['joint'])


if __name__=='__main__':
    report,tag,segments=compute(*map(Path,sys.argv[1:3]))
    need(tag==json.loads((HERE/'HEAD.json').read_bytes()))
    need(all((HERE/f'part{i}.base64').read_text()==part for i,part in enumerate(segments)))
    print(json.dumps(report,sort_keys=True,indent=1))
