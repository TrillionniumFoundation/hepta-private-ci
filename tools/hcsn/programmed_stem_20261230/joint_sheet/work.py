"""Use the current disposable graphical session. No call accepts a remote target."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import numpy as np
from desk import HERE,private,demand
from engine_read import Reader,Invalid
from cards import LOTS,png
from ods import create
from review import grid,expected,read_pixels,verify,identity,rolled
import zipfile

STOCK=(81,1000)
NAMES=('indigo','fern')


def sha(raw):
    return sha256(raw).hexdigest()


def capture(w):
    w.goto('A4')
    time.sleep(.18)
    a=w.see('calc')
    demand(a.shape==(900,1280),'screen')
    return sha(a[256:284,865:1020].tobytes())


def save(w,book):
    old=sha(book.read_bytes())
    w.guard('calc')
    w.ui.key('ctrl+s')
    for _ in range(100):
        time.sleep(.15)
        if book.exists() and zipfile.is_zipfile(book):
            raw=book.read_bytes()
            if sha(raw)!=old:
                time.sleep(.2)
                if book.read_bytes()==raw:
                    return raw
    raise RuntimeError('not saved')


def rejected(fn,*args):
    try:
        fn(*args)
    except (Invalid,ValueError):
        return 1
    return 0


def check_samples(w,truth):
    fields=('A5','J5','K5','L5','L11')
    values={k:w.read(k) for k in fields}
    demand(all(truth[k]==v for k,v in values.items()),'display mismatch')
    return values


def files(room,reader):
    items=[]
    for i,lot in enumerate(LOTS):
        card=room/(NAMES[i]+'.png')
        card.write_bytes(png(lot,i))
        raw=card.read_bytes()
        result=reader.infer(raw,i+1)
        p=room/(NAMES[i]+'.ods')
        create(p,result,i+1)
        items.append((raw,p,result))
    return items


def run(page,show=False):
    reader=Reader(page)
    scratch=HERE/'.scratch'
    scratch.mkdir(mode=0o700,exist_ok=True)
    with TemporaryDirectory(dir=scratch) as temp:
        room=Path(temp)
        data=files(room,reader)
        books=[p for _,p,_ in data]
        reports=[]
        keep=[]
        with private(room,books) as windows:
            for j,(w,(raw,p,plans)) in enumerate(zip(windows,data,strict=True)):
                w.focus('calc')
                w.ui.key('Escape','Escape')
                w.refresh()
                rows=read_pixels(raw)
                initial=expected(rows,None)
                revised=expected(rows,STOCK[j])
                template=p.read_bytes()
                _,formulas=grid(template)
                h0=check_samples(w,initial)
                start=capture(w)
                errors=[]
                try:
                    broken=reader.solve(plans[0].row,'sum').total
                except Invalid:
                    broken=0
                for field,value in [('D5',999),('J5',broken)]:
                    w.write(field,value)
                    fail=w.read('L5')
                    failed_screen=capture(w)
                    w.undo()
                    restored=w.read('L5')
                    after=capture(w)
                    if show:print('error',j,field,fail,restored,after==start,failed_screen!=start,flush=True)
                    demand(fail==9999 and restored==h0['L5'] and after==start!=failed_screen,'undo')
                    errors.append([field,value,fail,restored,failed_screen])
                w.write('F5',STOCK[j])
                h1=check_samples(w,revised)
                final=capture(w)
                demand(final!=start,'inactive cells')
                changed=save(w,p)
                vals,exported=grid(changed)
                if show:
                    print('formulas',len(exported),[(k,exported[k][:170]) for k in exported if formulas.get(k)!=exported[k]],flush=True)
                    print('values',[(k,v,vals.get(k)) for k,v in revised.items() if v!=vals.get(k)],flush=True)
                outcome=verify(changed,raw,STOCK[j],formulas)
                checks=dict(card_sha=sha(raw),template_sha=sha(template),before=h0,after=h1,
                    resolved_fields=len(outcome),formula_count=len(formulas),formula_digest=identity(formulas),
                    values_digest=identity(outcome),edits=errors,initial_view=start,changed_view=final,
                    wrong_file=rejected(verify,changed,data[1-j][0],STOCK[j],formulas))
                reports.append(checks)
                keep.append(changed)
                if show:print('saved',j,h0,h1,flush=True)
        delivery=room/'handoff'
        delivery.mkdir(mode=0o700)
        copies=[]
        for p,raw in zip(books,keep,strict=True):
            demand(p.read_bytes()==raw,'changed after exit')
            q=delivery/p.name
            q.write_bytes(raw)
            demand(q.read_bytes()==raw,'handoff')
            copies.append(q)
        with private(delivery,copies) as windows:
            for j in (1,0):
                w=windows[j]
                w.focus('calc')
                w.ui.key('Escape','Escape')
                w.refresh()
                rows=read_pixels(data[j][0])
                seen=check_samples(w,expected(rows,STOCK[j]))
                new=capture(w)
                w.write('F5',rows[0][-1])
                live=w.read('L5')
                w.undo()
                undone=w.read('L5')
                demand(live==reports[j]['before']['L5'] and undone==seen['L5'],'stale formula')
                reports[j].update(reopened=seen,screen_equal=new==reports[j]['changed_view'],
                                  live_formula=live,after_undo=undone)
                if show:print('reopened',j,seen,new==reports[j]['changed_view'],flush=True)
        demand(all(q.read_bytes()==raw for q,raw in zip(copies,keep,strict=True)),'reopen changed files')
    demand(not room.exists(),'cleanup')
    return reports
