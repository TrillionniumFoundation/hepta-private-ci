"""Pure synthetic evaluation. The observer never receives these roles."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pizza_panel_synth import rows,data
PACK='3edd91f273a04bb28985ad298a8022f22257b27c17ce7b761525f5051fe9ac75'
MOBILE='7b0c3035db077f15b47b3e36e9155dbd86a83dd50dbd1bf62633f2e253e56615'
def sha(b):return hashlib.sha256(b).hexdigest()
def need(x):
    if not x:raise ValueError('wrong association or replay')
def score(d,folder):
    b=(d/'packet.json').read_bytes();raw=(folder/'visible.json').read_bytes()
    need(sha(b)==PACK and sha((d/'mobile.json').read_bytes())==MOBILE)
    pack=json.loads(b);app=json.loads(raw)
    need(app['packet']==PACK)
    data0=rows()
    need(sha(data([x for x,_ in data0]))==pack['source'])
    arms={}
    for name,snapshot in pack['arms'].items():
        osd=app['observations'].get(name)
        groups=defaultdict(Counter)
        def hit(i):
            targ=data0[i][1]
            return [targ['action'],targ['word']]
        need(len(snapshot['items'])==len(data0)and(osd is None or len(osd)==len(data0)))
        for i,(info,expected)in enumerate(data0):
            pred=snapshot['items'][i]
            need(info=={k:pred[k]for k in ('text','focus')})
            v=pred['output'];goal=hit(i);valid=v==goal
            parent=pack['arms']['parent']['items'][i]['output']
            t=Counter(n=1,complete_tree=int(pred['top']==expected['top']),role_exact=int(valid),
                abstain=int(v is None),wrong_role=int(v is not None and not valid),
                gain=int(valid and parent!=goal),loss=int(not valid and parent==goal))
            if osd is not None:
                row=osd[i]
                need(row['empty']and (v is not None)==row['saved'])
                target=['DRAFT']+v if v else ['EMPTY','NONE','NONE']
                need(row['read']==target)
                t.update(blind_match=1,applied=int(row['saved']),taps=row['taps'],
                    reopen_role_correct=int(row['read']==['DRAFT']+goal),
                    wrong_visible=int(row['saved']and not valid),final_empty=1)
            for g in [expected['part'],'all']:groups[g].update(t)
        arms[name]=dict(groups)
    return dict(n=len(data0),packet=PACK,mobile=MOBILE,source=pack['source'],hia=pack['hia'],
        arms=arms,negative=app['tests'],captures=app['captures'],parent_equals_undo=app['observations']['parent']==app['observations']['undo'],
        images=app['images'],visible_sha=sha(raw))
if __name__=='__main__':
    d,folder=map(Path,sys.argv[1:3]);result=score(d,folder)
    b=data(result)
    with (folder/'summary.json').open('xb')as f:f.write(b)
    print(sha(b),result['negative'],result['captures'])
    for name,value in result['arms'].items():
        print(name,dict(value['all']),[(k,v['role_exact'])for k,v in value.items()if k!='all'])
