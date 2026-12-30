"""Optional read-only re-extraction of aggregate columns, without importing any upstream programs."""
from pathlib import Path
from hashlib import sha256
import sys,json
def check(v,msg):
    if not v:raise ValueError(msg)
def encode(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
def extract(folder):
    folder=Path(folder)
    files=['audio60_guard_grade','audio60_guard_seal','fashion_guard_grade','phone_negative',
        'phone_guards','joint_01','joint_05','joint_1']
    data={};pins={}
    for stem in files:
        raw=(folder/(stem+'.json')).read_bytes()
        data[stem]=json.loads(raw)
        pins[stem]=sha256(raw).hexdigest()
    audio=data['audio60_guard_grade']
    seal=data['audio60_guard_seal']
    check(seal['pin']==audio['pin'],'seal')
    fashion=data['fashion_guard_grade']['primary']
    check(fashion==data['fashion_guard_grade']['further_filtered'],'same split')
    fsdd=data['phone_negative']
    cfg=data['phone_guards']['configs']
    check(sha256((json.dumps(cfg,indent=1,sort_keys=True)+'\n').encode()).hexdigest()==fsdd['reference'],'FSDD parent config')
    check(cfg['parent']==[0]*10==seal['capture']['identities']['parent']['steps'],'same parent steps')
    identity={}
    for k in ('parent','negative1','negative4'):
        v=data['phone_guards']['versions'][k] if k=='parent' else fsdd['versions'][k]
        check(seal['capture']['identities'][k]['digest']==v,'same frozen head')
        identity[k]=v
    res={}
    for key,pairs in [
        ('audio',[('negative1','parent'),('negative4','parent'),('negative4','negative1'),
          ('negative1','spectrum'),('negative4','spectrum'),('positive','parent')]),
        ('fashion',[('gen1','parent'),('gen4','parent'),('gen4','gen1'),('gen4','pose'),
          ('pose','parent'),('positive','parent')])]:
        a=key=='audio'
        counts=[3000]*10 if a else fashion['counts']
        grades=audio['grades'] if a else fashion['scores']
        for x,y in pairs:
            left,right=grades[x],grades[y]
            pair=audio['comparisons'][x][y] if a else fashion['pairs'][x][y]
            w,l,f=pair['wins' if a else 'gains'],pair['losses'],pair['flips' if a else 'changed']
            res['/'.join((key,x,y))]=dict(n=sum(counts),counts=counts,new=left['class_correct'],
                old=right['class_correct'],wins=w,losses=l,changed=f,
                correct=[left['correct'],right['correct']],
                groups=[pair['speakers_better'],pair['speakers_worse'],pair['worst_delta']] if a else None)
    scores=fsdd['final_rank']
    for x,y in [('negative1','parent'),('negative4','parent'),('negative4','negative1')]:
        pair=scores[x]['vs_original' if y=='parent' else 'vs_first']
        res['fsdd/'+x+'/'+y]=dict(n=sum(pair[t] for t in ('wins','losses','ties')),
          wins=pair['wins'],losses=pair['losses'],correct=[scores[x]['correct'],scores[y]['correct']])
    z=data['joint_01']
    for alt in ['joint_05','joint_1']:
        for item in ('scores','scores_against_spectral','votes'):check(z[item]==data[alt][item],'same replay')
    for x,y in [('first','parent'),('last','parent'),('first','spectral')]:
        pair=z['scores'][x] if y=='parent' else z['scores_against_spectral']
        res['joint/'+x+'/'+y]=dict(n=pair['total'],wins=pair['joint_gains'],losses=pair['joint_losses'],
          correct=[pair['joint'],z['scores'][y]['joint']])
    for key,r in res.items():
        n=r['n']
        x,y=r['correct']
        w,l=r['wins'],r['losses']
        check(w>=0 and l>=0 and x-w==y-l>=0 and x+l<=n,key)
        if 'counts' in r:
            check(sum(r['new'])==x and sum(r['old'])==y and w+l<=r['changed']<=n-y+l,key)
    return dict(results=res,source_sha256=pins,head_sha256=identity,shared_joint_votes=z['votes'])
if __name__=='__main__':print(encode(extract(sys.argv[1])).decode())
