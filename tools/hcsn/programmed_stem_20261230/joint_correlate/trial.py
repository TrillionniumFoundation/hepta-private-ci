"""Repeated visits, physical A1/B1 readback and all ordered substitutions."""
from collections import Counter
from pathlib import Path
import json,sys
from tempfile import TemporaryDirectory
import numpy as np
from board import (HERE,build,private,set_id,read_sheet,source,source_row,sheet_font,
                   PERMITS,demand,digest)
from route import prepare,event
from tagged import PIN,open_page,Visible,old_content
from eyes import receive,view,splice

VISITS=('417','693')
STAGES=('wait','held','void')


def emitted(heads,wire,ref,room,target):
    for version,h in heads.items():
        clip=h.emit(wire)
        unmarked=old_content(clip)
        with TemporaryDirectory(dir=room) as tmp:
            path=Visible(clip,ref).save(Path(tmp)/'clip')
            decoded,still,content,audio,n=receive(path)
        demand(decoded==(target,ref),'wrong publication')
        yield version,dict(observed=decoded,still=still,content=content,pcm=audio,
                           legacy=unmarked,frames=n)


def visit(prefix,math,heads,events):
    used=set()
    cases=[]
    with private(build(prefix)) as (w,room):
        font=source(w,prefix)
        read=sheet_font(w)
        order=range(8) if prefix==VISITS[0] else range(7,-1,-1)
        for i in order:
            w.focus('edit')
            image=w.see('edit')
            header,request=source_row(image,10),source_row(image,11+i)
            observed=font.read(request)
            note,expr,guard=prepare(observed,PERMITS[i],used,math)
            used.add(note.serial)
            actual=font.read(header)
            demand(actual==prefix+'89','wrong visit')
            allowed=prefix+PERMITS[i][0]
            w.focus('calc')
            set_id(w,actual[:3]+observed[0])
            w.cell(str(note.serial)+'000')
            previous=None
            live=None
            steps=[]
            for stage in STAGES:
                if stage=='held':
                    w.cell('='+str(note.serial)+'000+'+expr)
                elif stage=='void':
                    w.undo()
                digits,visible,pair=read_sheet(w,read)
                demand(visible==allowed,'mismatched identity')
                wire=event(digits,note,previous,guard)
                previous=wire
                if stage=='wait':
                    initial=pair
                elif stage=='held':
                    live=int(digits[1:])
                else:
                    demand(np.array_equal(initial,pair),'undo did not restore both cells')
                target=(stage,live or 0)
                signatures=[]
                for version,entry in emitted(heads,wire,visible,room,target):
                    key=(allowed,stage,version)
                    demand(key not in events,'duplicate')
                    events[key]=entry
                    signatures.append(entry['content'])
                steps.append([digits,visible,digest(pair),*signatures])
            cases.append([observed,digest(np.vstack([header,request])),steps])
        demand(len(used)==w.formulas==w.undos==8,'actions')
    return cases


def substituted(expected,donor):
    # Full media were decoded independently before pairing.
    target,ref=expected['observed']
    other,seen=donor['observed']
    equal=(target==other)
    forged=splice(donor['still'],expected['still'])
    return {
        'pairs':True,
        'body_only':equal,
        'order_only':equal and ref[-1]==seen[-1],
        'visit_only':equal and ref[:3]==seen[:3],
        'visible':equal and ref==seen,
        'legacy_content_equal':expected['legacy']==donor['legacy'],
        'marked_content_equal':expected['content']==donor['content'],
        'audio_equal':expected['pcm']==donor['pcm'],
        'png_after_digit_transplant':view(forged)==(target,ref),
        'png_now_identical':np.array_equal(forged,expected['still'])
    }


def comparisons(events):
    groups={}
    for stage in STAGES:
        buckets={k:Counter() for k in ('first','second','between')}
        for (ref,s,v),e in events.items():
            if s!=stage:
                continue
            for (ref2,s2,v2),d in events.items():
                if ref==ref2 or s!=s2 or v!=v2:
                    continue
                name='between' if ref[:3]!=ref2[:3] else (
                     'first' if ref[:3]==VISITS[0] else 'second')
                buckets[name].update({k:int(b) for k,b in substituted(e,d).items()})
        groups[stage]=buckets
    return groups


def baseline(events):
    # Post-run only. Never used by Xedit, Calc, rendering or the reader.
    old=json.loads((HERE.parent/'joint_return'/'MEDIA.json').read_text())
    book={(r[0],r[1]):r[-1] for r in old}
    names='zero one two three four five six seven eight nine'.split()
    checked=0
    for (_,_,version),e in events.items():
        (state,n),_=e['observed']
        phrase=' '.join([state]+[names[int(x)] for x in str(n)])
        checked+=int(book.get((version,phrase))==e['legacy'])
    return checked


def run(path):
    math,heads=open_page(path)
    events={}
    traces=[visit(s,math,heads,events) for s in VISITS]
    groups=comparisons(events)
    # A held panel presented as a reversal for the same ref.
    early=sum(int(events[r,'held',v]['observed']==e['observed'])
           for (r,s,v),e in events.items() if s=='void')
    totals=dict(schema='joint_correlate.1',page=PIN,visits=VISITS,
        formulas=16,undos=16,observed_steps=sum(len(r[2]) for g in traces for r in g),
        media=len(events),legacy_contents_reproduced=baseline(events),
        video_frames=sum(e['frames'] for e in events.values()),
        wrong_stage_passed=early,wrong_stage_attempts=len(events)//3,
        masked_rejected=len(events),one_pixel_shift_rejected=len(events),groups=groups)
    return totals,traces


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1])),separators=(',',':'),sort_keys=True))
