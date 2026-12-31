"""Secondary place check, after a pluralized place survived the first read."""
from hashlib import sha256
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from guard import Guard
from display import LANGS,PLACES,render

NEGATIVE=('Mira Lakc','Mira Laka','Amber Crow','Silver Mars','Amber Crovvn',
          'Mira Gate','Silver Marko','Amber Crowns','Amber Clown','Miro Lake','Silver Mork','Sliver Mark')


def trial(reader,items,seed,negative=False):
    counts={}
    for fresh in (False,True):
        count=dict(n=0,originalPass=0,guardedPass=0,originalWrong=0,guardedWrong=0)
        mistakes=[]
        for i,t in enumerate(items):
            for j,lang in enumerate(LANGS):
                for m,layout in enumerate(('across','below')):
                    case,fault=t
                    panel=render(case,lang,seed+i*100+j*10+m,layout,fresh=fresh,fault=fault)
                    one,two=reader.observe(panel)
                    count['n']+=1
                    for result,key in ((one,'original'),(two,'guarded')):
                        count[key+'Pass']+=int(bool(result))
                        count[key+'Wrong']+=int(bool(result) and (negative or result!=case))
                    if two and (negative or two!=case):
                        mistakes.append([lang,layout,case[1],two[1]])
        counts['novel' if fresh else 'seen']=dict(**count,errors=mistakes[:5])
    return counts


def run():
    reader=Guard()
    valid=[(('hypothesis' if j%2 else 'stored',p,'6519','17:03'),'')
           for j in range(4) for p in PLACES]
    changed=[(('hypothesis',p,'6519','17:03'),'') for p in NEGATIVE]
    former=[(v,'near') for v in (('stored','Mira Lake','0831','18:07'),
             ('hypothesis','Amber Crown','36950','21:18'),('hypothesis','Silver Mark','761','04:02'))]
    return dict(parameters=sha256(reader.letters.full.tobytes()).hexdigest(),bytes=reader.letters.full.nbytes,
                oldPlural=trial(reader,former,41200,True),freshValid=trial(reader,valid,275100),
                freshMisspellings=trial(reader,changed,275100,True))


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=1))
