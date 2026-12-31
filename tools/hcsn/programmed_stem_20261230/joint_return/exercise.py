"""Synthetic cards -> disposable Xedit/Calc -> typed receipts -> native undo."""
from collections import Counter
from dataclasses import replace
from pathlib import Path
import json
import sys
import numpy as np
from apps import Reject,private,demand,HERE
from pixels import card_font,sheet_font,source_row,stable,digest
from route import open_page,prepare,PERMITS,CARD,event,Program,Page,edit,PIN
from verify import both,Frame,Listener,validate


def attempt(f,*args):
    try:
        f(*args)
    except Reject:
        return 1
    return 0


def corroborate(row,decoder,clipboard):
    digits=decoder.read(row)
    demand(clipboard==digits,'clipboard disagrees')
    return digits


def observe(w,decoder):
    # The clipboard never supplies the prediction. It can veto a bad reading.
    clipboard=w.copy()
    row=stable(w)
    return corroborate(row,decoder,clipboard),row


def summary(rows):
    result={}
    for name in ('old','new'):
        samples=[(t,w,f) for h,t,w,f,*_ in rows if h==name]
        result[name]={}
        for state in ('all','wait','held','void'):
            selected=[a for a in samples if state=='all' or a[0].split()[0]==state]
            result[name][state]=dict(n=len(selected),wide=sum(t==w for t,w,f in selected),
                 format=sum(t==f for t,w,f in selected))
    return result


def run(page):
    math,heads=open_page(page)
    broken=Page(edit(math.raw,'*',9,0))
    restored=Page(edit(broken.raw,'*',9,1))
    demand(restored.raw==math.raw,'rollback')
    checks=Counter()
    records=[]
    media=[]
    spent=set()
    last=None
    bundles=[]
    with private(CARD) as (w,room):
        source=card_font(w)
        sheet=sheet_font(w)
        ear=Listener(room)
        for j,permit in enumerate(PERMITS):
            w.focus('edit')
            card=source_row(w.see('edit'),11+j)
            observed=source.read(card)
            z,expr,guard=prepare(observed,permit,spent,math)
            checks['wrong_window']+=attempt(w.guard,'calc')
            checks['wrong_permit']+=attempt(prepare,observed,PERMITS[j-1],spent,math)
            checks['source_shift']+=attempt(source.read,np.roll(card,1,axis=1))
            checks['plain_equal']+=int(Program(None).numeric(expr)==guard)
            checks['rollback_equal']+=int(Program(restored).numeric(expr)==guard)
            changed=Program(broken).numeric(expr)
            checks['multiply_changes']+=int(changed!=guard)
            checks['damaged_blocked_before']+=attempt(prepare,observed,permit,spent,broken)
            spent.add(z.serial)
            checks['duplicate']+=attempt(prepare,observed,permit,spent,math)
            w.focus('calc')
            # Seed a fresh register with serial and zero balance. No target enters Calc.
            w.cell(str(z.serial)+'000')
            previous=''
            initial=None
            steps=[]
            for stage in range(3):
                if stage==1:
                    w.cell('='+str(z.serial)+'000+'+expr)
                elif stage==2:
                    w.undo()
                digits,row=observe(w,sheet)
                now=event(digits,z,previous or None,guard)
                if stage==0:
                    initial=row
                elif stage==1:
                    checks['stale_no_change']+=attempt(event,z0,z,previous,guard)
                    checks['damaged_blocked_after']+=attempt(event,digits,z,previous,changed)
                    checks['ledger_shift']+=attempt(sheet.read,np.roll(row,1,axis=1))
                    checks['missing_cell']+=attempt(sheet.read,np.full_like(row,255))
                    checks['copied_stale']+=attempt(corroborate,row,sheet,z0)
                    if last is not None:
                        checks['prior_ledger']+=attempt(event,last,z,previous,guard)
                    last=digits
                else:
                    demand(np.array_equal(initial,row),'did not restore original raster')
                    checks['restored']+=1
                frame=Frame(observed,digits,digest(row),digest(card),previous,now)
                got=both(heads,frame,room,ear,media)
                if stage==1:
                    bundles.append(got)
                previous=now
                if stage==0:
                    z0=digits
                steps.append([digits,now,digest(row)])
            records.append([observed,digest(card),steps])
        demand(w.formulas==w.undos==len(PERMITS),'unexpected entry count')
        actions=dict(formulas=w.formulas,undo=w.undos)
    # Reuse the decoded content and original association, not a claimed status.
    mixing=Counter()
    for a in bundles:
        for b in bundles:
            if a is b:
                continue
            for target,foreign in zip(a,b,strict=True):
                mixing['trials']+=1
                mixing['labels_equal']+=int(target.label==foreign.label)
                mixing['rejected_with_original_binding']+=attempt(validate,target.evidence,foreign)
                swapped=replace(foreign,evidence=target.evidence)
                mixing['passed_if_relabelled']+=1-attempt(validate,target.evidence,swapped)
    report=dict(schema='joint_return.1',page=PIN,cleanup=True,source_rows=len(records),
               actions=actions,controls=dict(checks),cross_order=dict(mixing),asr=summary(media),
               media_checked=len(media),av_faults_detected=np.sum([r[6] for r in media],0).tolist(),
               ledger_rows=records)
    return report,media


if __name__=='__main__':
    report,media=run(Path(sys.argv[1]))
    print(json.dumps(report,indent=1,sort_keys=True))
    print(json.dumps(media,separators=(',',':')))
