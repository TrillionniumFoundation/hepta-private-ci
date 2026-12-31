"""Compare readers using identical re-materialized pixel arrays. No text enters inference."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np
from PIL import __version__ as PIL_VERSION
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from display import LANGS,render,content,stamp,checksum,SEEN,NOVEL
from register import write
from retina import crop,project
from old import Legacy

LAYOUT=('across','below')
ROUTES=('full','raw','legacy','across','digitsOnly','permissive','scramble')
FAULTS=('missing','executed','duplicate','contradiction','clock','near','foreign','gone','letter','cover','changed')


def audit(table):
    err=0
    for j in range(0,len(table.marks),24):
        block=table.marks[j:j+24]
        _,hia,_=project(block,table.width,'hia48')
        err=max(err,int(np.max(abs(hia-table.full[j:j+len(block)]))))
    return dict(rows=len(table.ids),width=table.width,fullBytes=table.full.nbytes,
                directBytes=table.raw.nbytes,shapeBytes=table.ratios.nbytes,
                full=sha256(table.full.tobytes()).hexdigest(),
                raw=sha256(table.raw.tobytes()).hexdigest(),hiaMaxQ24=err)


def letters(head,old):
    result={}
    for name,fonts in [('seen',SEEN),('novel',NOVEL)]:
        targets=[str(i) for f in fonts for z in (13,18,23,28) for i in range(10)]
        shapes=[crop(np.asarray(stamp(str(i),f,z),'f4')/255)
                for f in fonts for z in (13,18,23,28) for i in range(10)]
        full,raw,only,swapped=head.digits.classify(shapes,controls=True)
        result[name]=dict(n=len(targets))
        for k,rows in dict(full=full,raw=raw,digitsOnly=only,swap69=swapped,legacy=old.classify(shapes)).items():
            result[name][k]=dict(top=sum(t.name==d for t,d in zip(rows,targets)),
                                  correct=sum(bool(t.ok(.55,.022) and t.name==d) for t,d in zip(rows,targets)),
                                  wrong=sum(bool(t.ok(.55,.022) and t.name!=d) for t,d in zip(rows,targets)))
    return result


def receive(head,old,pixels):
    try:
        return head.inspect(pixels.copy(),old)[0]
    except ValueError:
        return {name:None for name in ROUTES}


def positives(head,old,rows,variant):
    numbers={k:Counter(correct=0,wrong=0,refused=0) for k in ROUTES}
    bylang={k:Counter(correct=0,wrong=0,refused=0) for k in LANGS}
    errors=Counter(phase=0,place=0,ticket=0,time=0)
    controls=Counter(swapAffected=0,swapDamaged=0,swapUnchanged=0)
    examples=[]
    digest=sha256()
    for i,t in enumerate(rows):
        for j,lang in enumerate(LANGS):
            for m,mode in enumerate(LAYOUT):
                seed=(90100 if variant=='ledger' else 60700)+100*i+10*j+m
                x=render(t,lang,seed,mode,fresh=variant in ('novel','reduced'),reduced=variant=='reduced')
                digest.update(np.array(x.shape,'<u4').tobytes()+x.tobytes())
                outputs=receive(head,old,x)
                for key,v in outputs.items():
                    state='refused' if not v else 'correct' if v==t else 'wrong'
                    numbers[key][state]+=1
                    if key=='full':
                        bylang[lang][state]+=1
                        if state=='wrong':
                            examples.append([lang,mode,t,v])
                            for k,a,b in zip(('phase','place','ticket','time'),v,t):
                                errors[k]+=int(a!=b)
                if outputs['full']==t:
                    affected=any(s in t[2]+t[3] for s in ('6','9'))
                    controls['swapAffected']+=int(affected)
                    controls['swapDamaged']+=int(affected and outputs['scramble']!=t)
                    controls['swapUnchanged']+=int(not affected and outputs['scramble']==t)
                if i<3 or variant=='ledger':
                    r=head.read(x.copy())
                    assert r['authority']=='DENY_ALL' and r['external_actions']==0
                    assert r['completed'] is False and r['execution']=='unobserved'
                    actual=tuple(r[k] for k in ('status','answer','ticket','time'))
                    assert actual==(outputs['full'] or ('unknown',None,None,None))
    return dict(n=len(rows)*6,arms=numbers,language=bylang,wrongFields=errors,swap=controls,
                sampleMistakes=examples[:4],pixels=digest.hexdigest())


def negatives(head,old):
    rows=[('stored','Mira Lake','0831','18:07'),('hypothesis','Amber Crown','36950','21:18'),
          ('hypothesis','Silver Mark','761','04:02')]
    results={}
    for tag in FAULTS:
        arms={name:Counter(seen=0,novel=0) for name in ROUTES}
        wrong_source=0
        substituted_exact=0
        for i,t in enumerate(rows):
            for j,lang in enumerate(LANGS):
                for m,layout in enumerate(LAYOUT):
                    for fresh in (False,True):
                        rgb=render(t,lang,41200+100*i+10*j+m,layout,fresh=fresh,fault=tag)
                        readings=receive(head,old,rgb)
                        for key,res in readings.items():
                            arms[key]['novel' if fresh else 'seen']+=int(bool(res))
                        if tag=='changed':
                            altered=t[2][:-1]+str((int(t[2][-1])+1)%10)
                            wrong_source+=int(bool(readings['full']) and readings['full']!=t)
                            substituted_exact+=int(readings['full']==(*t[:2],altered,t[3]))
        results[tag]=dict(n=36,passes=arms)
        if tag=='changed':
            results[tag].update(disagreesWithOriginal=wrong_source,exactSubstitution=substituted_exact)
    return results


def run(image):
    source=json.loads((HERE/'LEDGER.json').read_bytes())
    old=Legacy(image)
    assert source['image']==old.image and source['completed'] is False
    head=write()
    checks=dict(words=audit(head.words),digits=audit(head.digits),
                optical=old.digest,image=old.image,fonts=checksum(),numpy=np.__version__,pillow=PIL_VERSION)
    head.words.marks=head.digits.marks=()
    rows=list(map(tuple,source['cases']))
    sample=[content(3250+j) for j in range(24)]
    base=positives(head,old,rows,'ledger')
    groups={k:positives(head,old,sample,k) for k in ('seen','novel','reduced')}
    invalid=(None,np.zeros((128,160),'u1'),np.zeros((128,160,3),'f4'),
             np.zeros((128,160,3),'u1'),np.full((240,320,3),255,'u1'))
    assert all(head.read(x)['status']=='unknown' for x in invalid)
    return dict(assets=checks,ledger=base,extension=groups,invalidRejected=len(invalid),
                singleDigits=letters(head,old),tests=negatives(head,old))


if __name__=='__main__':
    print(json.dumps(run(sys.argv[1]),sort_keys=True,indent=1,allow_nan=False))
