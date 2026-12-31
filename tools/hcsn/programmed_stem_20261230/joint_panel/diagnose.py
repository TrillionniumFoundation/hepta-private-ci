"""Post-test localization. Intended fields are only compared after inference."""
from collections import Counter
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from register import write
from display import render,content,LANGS


def group(reader,rows,variant):
    out={lang:Counter() for lang in LANGS}
    for i,t in enumerate(rows):
        for j,lang in enumerate(LANGS):
            for m,mode in enumerate(('across','below')):
                x=render(t,lang,(90100 if variant=='ledger' else 60700)+100*i+10*j+m,
                         mode,fresh=variant!='ledger',reduced=variant=='reduced')
                choices,tiles,heads,probes,scores,indices=reader.inspect(x)
                if choices['full']:
                    state='accepted'
                elif (0,mode) not in probes:
                    state='captionOrPair'
                else:
                    pair=probes[0,mode]
                    if any(len(indices[pair[k]])!=len(t[p]) for k,p in (('ticket',2),('time',3))):
                        state='digitCount'
                    elif not all(scores[0][q].name==v and scores[0][q].ok(.55,.022)
                                 for k,p in (('ticket',2),('time',3))
                                 for q,v in zip(indices[pair[k]],t[p])):
                        state='digitClassOrMargin'
                    else:
                        state='wordOrAmbiguity'
                out[lang][state]+=1
    return out


if __name__=='__main__':
    reader=write()
    real=json.loads((HERE/'LEDGER.json').read_bytes())['cases']
    rows=[content(3250+j) for j in range(24)]
    print(json.dumps({k:group(reader,real if k=='ledger' else rows,k)
                      for k in ('ledger','novel','reduced')},sort_keys=True,indent=1))
