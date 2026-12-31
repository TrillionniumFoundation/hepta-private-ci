"""Secondary STAR replay after the utter-only measurement. No change to the predictor."""
import hashlib,json,sys
from pathlib import Path
from collections import Counter
from zipfile import ZipFile
from io import BytesIO
sys.path.insert(0,str(Path(__file__).resolve().parent))
from star_source import REF,load,sortkey,summarize,need

def corrected(raw):
    # First pass repeats every original byte integrity and utter-only check.
    original=summarize(load(raw))
    b=(json.dumps(original,sort_keys=True,separators=(',',':'))+'\n').encode()
    need(hashlib.sha256(b).hexdigest()=='43a911517abd9bd5a54f63052def2fbae942305faaa21891ce9e2de7c2e643df')
    complete=[Counter() for _ in range(10)]
    flags=[Counter() for _ in range(10)]
    values=[]
    order=['dialogues/%d.json'%k for k in range(1,6653)]
    with ZipFile(BytesIO(raw)) as z:
        for j,name in enumerate(sorted(order,key=sortkey)):
            i=j//1024 if j<2048 else min(9,2+(j-2048)//512)
            obj=json.loads(z.read('STAR-'+REF+'/'+name))
            level=obj['CompletionLevel']
            need(level in ('Complete','DisconnectDuringDialogue','EarlyDisconnectDuringDialogue','DisconnectDuringQuestionnaire'))
            complete[i][level]+=1
            t=[]
            for e in obj['Events']:
                role,act=e['Agent'],e['Action']
                if role=='User' and act=='utter':
                    label='customer'
                elif role=='Wizard' and act in ('utter','pick_suggestion'):
                    label='agent'
                else:
                    continue
                need(type(e['Text']) is str)
                flags[i][role+'.'+act]+=1
                t.append((label,e['Text']))
            values.append((level=='Complete',tuple(t)))
    full=summarize(t for _,t in values)
    # Do not compact splits. Excluded records produce no prediction, feedback, or position.
    finished=summarize(t if keep else () for keep,t in values)
    return dict(levels=complete,events=flags,full=full,finished=finished)

if __name__=='__main__':
    print(json.dumps(corrected(Path(sys.argv[1]).read_bytes()),sort_keys=True,separators=(',',':')))
