"""Independent projection check in two newly generated Calc pages. No bookings."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,sys
from collections import Counter
from hashlib import sha256
import fitz
import numpy as np
import visible_calc as calc
import booking_desk_office as office
import receipt_view as view
import receipt_trial as trial
import receipt_hia as glyph
import pilot_receipt_hia as sound
import joint_select as joint
from tools.hcsn.grounded_stem_20261230 import hia_child as h

def test(weights,field,records):
    bank,_,original=joint.assemble(weights,field)
    got,err,_=h.read(bank)
    h.need(np.array_equal(got,original),'joint readback')
    frozen=h.frozen('joint_physical.json')
    h.need(bank.digest()==frozen['full'] and bank.actions()==frozen['act'],'mother')
    physical=got[144:160,44:55].T
    h.need(sha256(physical.astype('<i8').tobytes()).hexdigest()==frozen['optic_hash'],'optics')
    table=tuple(tuple(t) for t in physical.tolist())
    glyph.valid(table)
    h.need(len(records)==23,'cohort')
    heard={}
    for r in records:
        d=r['draft']
        v=sound.confirm(d,r['word'])
        h.need(v is not None and d['tx'] not in heard,'audio')
        heard[d['tx']]=v
    blanks=tuple((0,)*16 for i in range(11))
    programs={'field':table,'blank':blanks}
    cache={}
    tally=Counter()
    def infer(x,name):
        if type(x)==str:
            return x
        if (x,name) not in cache:
            decision,cost=glyph.run(x,programs[name])
            cache[x,name]=glyph.TOKENS[decision[0]]
            tally[name]+=cost
        return cache[x,name]
    summary={}
    files=0
    for start in (0,12):
        chunk=records[start:start+12]
        selected={int(r['draft']['tx'][1:]):r['draft'] for r in chunk}
        rows=office.matrix(selected)
        expected=trial.encode([trial.group(row) for row in rows[1:]])
        h.need([''.join(z) for z in expected]==[heard[r[0]] for r in rows[1:]],'projection')
        with TemporaryDirectory(prefix='visible-calc-') as tmp:
            root=Path(tmp)
            src,ods,pdf=[root/k for k in ('new.fods','drafts.ods','drafts.pdf')]
            src.write_bytes(calc.design(rows))
            calc.convert(root,src,ods)
            h.need(office.read_ods(ods)==rows,'cells')
            calc.convert(root,ods,pdf)
            with fitz.open(pdf) as doc:
                h.need(len(doc)==1,'layout')
                for zoom in (4,2,6):
                    batch=view.observations(doc[0],calc.layout_for(len(rows))['cells'],zoom)
                    for name in programs:
                        key=name+str(zoom)
                        stat=summary.setdefault(key,dict(rows=0,match=0,explicit_reject=0,wrong=0,malformed=0))
                        for obs,want in zip(batch,expected,strict=True):
                            words=[''.join(infer(v,name) for v in cell) for cell in obs]
                            stat['rows']+=1
                            if '?' in ''.join(words):
                                stat['explicit_reject']+=1
                                continue
                            try:
                                digits=trial.encode([words])[0]
                            except ValueError:
                                stat['malformed']+=1
                                continue
                            stat['match' if digits==want else 'wrong']+=1
            files+=1
        h.need(not root.exists(),'cleanup')
    x=summary['field4']
    return dict(full=frozen['full'],numpy=np.__version__,fitz=fitz.VersionBind,pages=files,batches=summary,
        numeric=len(heard),optical_unique=len(cache)//2,hiasteps=dict(tally),samples=sum(r['samples'] for r in records),
        error=err,passed=x['match']==23 and not summary['blank4']['match'],bookings=0)

if __name__=='__main__':
    print(json.dumps(test(Path(sys.argv[1]),Path(sys.argv[2]),json.load(sys.stdin)),sort_keys=True))
