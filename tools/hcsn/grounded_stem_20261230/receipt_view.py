"""Read live rendered fields with HIA V9 bound to an audited 0.1B readback."""
from pathlib import Path
from collections import Counter
from hashlib import sha256
import sys,json
import numpy as np
import fitz
from hepta.hia_program_runtime import HIAProgramTrap
import receipt_hia as h
import receipt_pixel as optic
from receipt_trial import summary
from visible_calc import export_case

HERE=Path(__file__).resolve().parent
PIN='e613fa45bb2b43320c386b11aa405968a489d5aadf24b72623cc3a3cd2482383'

def feature(g):
    n,w=g.shape
    if n<8 or w<5 or not 0.35<=w/n<=1.03:
        label=optic.glyph(g)
        h.ensure(label in ':-?','non-HIA decision')
        return label
    return tuple([int(round(10*h.Q*t.mean())) for s in np.array_split(g,5)
                 for t in np.array_split(s,3,axis=1)]+[int(round(10*h.Q*w/n))])

def observations(page,cells,zoom):
    def cell(box):
        x,y,r,t=box
        pix=page.get_pixmap(matrix=fitz.Matrix(zoom,zoom),clip=fitz.Rect(x+2,y+2,r-2,t-2),
                            colorspace=fitz.csGRAY,alpha=False)
        ink=np.frombuffer(pix.samples,dtype=np.uint8).reshape(pix.height,pix.width)<128
        cols=np.where(ink.any(axis=0))[0]
        if not len(cols):
            return ['?']
        out=[]
        for part in np.split(cols,np.where(np.diff(cols)>1)[0]+1):
            rows=np.where(ink[:,part].any(axis=1))[0]
            out.append(feature(ink[rows[0]:rows[-1]+1,part[0]:part[-1]+1]))
        return out
    return [[cell(row[c]) for c in optic.COLS] for row in cells[1:]]

def table(blob,arm):
    return tuple(tuple(v) for v in blob[arm]['read'])

def evaluate(path):
    raw=path.read_bytes()
    h.ensure(sha256(raw).hexdigest()==PIN,'physical table')
    model=json.loads(raw)
    programs={key:table(model,key) for key in ('blank','edited','flipped')}
    for src in programs.values():
        h.valid(src)
    bad=0
    for j in range(h.N):
        for a in (-1,11*h.Q+1):
            x=[0]*h.N
            x[j]=a
            try:
                h.vm.execute_program(h.compile_glyph(programs['edited']),'glyph',x)
            except HIAProgramTrap as exc:
                h.ensure('E_HIA_TRAP_BOUNDS' in str(exc),'wrong trap')
                bad+=1
            else:
                raise ValueError('bad range accepted')
    first=json.loads((HERE/'receipt_first.json').read_bytes())
    rows={}
    for case in ('synthetic','next'):
        with export_case(case,HERE) as (pdf,layout),fitz.open(pdf) as doc:
            for z in (4,2,6):
                rows[case,z]=observations(doc[0],layout['cells'],z)
    inputs=Counter(v for batch in rows.values() for row in batch for cell in row for v in cell
                   if type(v)==tuple)
    log={}
    for arm,p in programs.items():
        decoded={}
        ticks=0
        radii=Counter()
        for x,count in inputs.items():
            (i,_,_),cost=h.run(x,p)
            ticks+=cost
            decoded[x]=h.TOKENS[i]
            radii[h.radius(x,p,i)]+=count
        result={}
        for (case,z),batch in rows.items():
            pred=[[''.join(decoded[v] if type(v)==tuple else v for v in cell)
                   for cell in row] for row in batch]
            target=first[case]['expected']
            result[case+str(z)]=summary(target,pred)
            result[case+str(z)]['different_from_float']=sum(a!=b for u,v in
              zip(first[case]['records']['ink'+str(z)],pred,strict=True) for a,b in zip(u,v,strict=True))
        log[arm]=dict(scores=result,ticks=ticks,integer_radii=sorted(radii.items()))
    return dict(physical=sha256(raw).hexdigest(),distinct_vectors=len(inputs),glyphs=inputs.total(),
                arm=log,traps=bad,q=h.Q,device_actions=0)

if __name__=='__main__':
    print(json.dumps(evaluate(HERE/'receipt_physical.json'),sort_keys=True,separators=(',',':')))
