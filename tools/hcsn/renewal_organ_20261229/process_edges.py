"""Check temporal boundary cases in both directions without a task corpus."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from process_live import *
import process_place_window as proposal

def try_cases():
    parent,p,eng=start(ROOT/'story_admitted.json',ROOT/'lexical_head.json',ROOT/'eventfield.b64')
    v,z=write(parent,p,eng)
    prior,_=grid(ROOT/'process_readout.json')
    models=dict(online=Gate(parent,p,eng,prior,False),guarded=Gate(parent,p,eng,v,False),
       policy=Gate(parent,p,eng,prior,True),context=Gate(parent,p,eng,v,True),
       selfedit=Tracker(p,eng,variant(parent,63),True),causal=Tracker(p,eng,variant(parent,63),False))
    init,_=tables()
    final,_=updated()
    cases=[]
    def add(lines,answer):
        row=dict(participants=['copper'],sentence_texts=lines)
        out={k:m.predict(row)for k,m in models.items()}
        out['window']=proposal.predict(row)
        values=[]
        for retro in (False,True):
            args=(retro,'window' if retro else None)
            orig=gridlife(p,row,out,init,*args)[0][-1]
            alt=resolve(p,row,out,final,*args)[0][-1]
            values.append([orig,alt])
        cases.append(dict(lines=lines,answer=answer,results=values))
    for text,ref in [('disappears.','-'),('does not disappear.','?'),('is in the pad.','pad'),
        ('moves into the box.','box'),('moves from the pad.','?')]:
        add(['Copper '+text],ref)
    first='Copper is in the pad.'
    for subject in ('Copper','It'):
        for verb,ref in [('stays.','pad'),('moves.','?'),('moves into the box.','box'),
           ('does not move.','pad'),('moves from the pad.','?'),('disappears.','-'),
           ('does not disappear.','pad')]:
            add([first,subject+' '+verb],ref)
    hit=[[sum(c['results'][d][i]==c['answer']for c in cases)for i in (0,1)]for d in (0,1)]
    return dict(cases=cases,hits=hit,program=digest(Path(__file__).read_bytes()))
if __name__=='__main__':print(json.dumps(try_cases(),indent=1,sort_keys=True))
