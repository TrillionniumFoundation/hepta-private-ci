"""Verify the equivalence of complete repository-wide filtering to a workflow panel."""
from pathlib import Path
from datetime import datetime,timezone
import sys
import json

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent/'causal_forward_check_20261229'))
from gate import read,audit,require,TABLE,w


def project(inventory,normalized):
    sources={s['repo']:s for s in TABLE['rows']}
    require(set(inventory)==set(normalized)==set(sources),'roster')
    for repo,s in sources.items():
        it=inventory[repo]
        x=normalized[repo]
        target=w.page_url(s).replace('/workflows/'+str(s['workflow'])+'/runs?','/runs?')
        require(it['observed_at']==x['observed_at'] and it['url']==target,'selection')
        if it['complete'] is not True:
            require(x['pages']==[],'incomplete projection')
            continue
        pages=it['pages']
        total=pages[0]['total_count']
        require(type(total)==int and 0<=total<1000 and len(pages)==max(1,(total+49)//50),'limit')
        selected=[]
        seen=set()
        for j,p in enumerate(pages):
            require(p['page']==j+1 and p['total_count']==total and
                    len(p['entries'])==min(50,total-j*50),'pagination')
            for number,workflow in p['entries']:
                require(w._integer(number) and w._integer(workflow) and number not in seen,'entry')
                seen.add(number)
                if workflow==s['workflow']: selected.append(number)
        observed=[e['id'] for p in x['pages'] for e in p['workflow_runs']]
        require(observed==selected,'projection mismatch')
        require(len(x['pages'])==max(1,(len(selected)+49)//50) and
                all(p['total_count']==len(selected) for p in x['pages']),'workflow total')


def verify(path):
    roster=read((path/'targets.json').read_bytes())
    require(roster=={s['repo']:w.page_url(s) for s in TABLE['rows']},'URLs')
    seen=[]
    now=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    for p in sorted(path.glob('s[0-9][0-9].json')):
        snap=read(p.read_bytes())
        if p.stem=='s01':
            require(all(not x['pages'] for x in snap.values()),'first API rejection')
        else:
            project(read((path/(p.stem+'-inventory.json')).read_bytes()),snap)
        seen.append(snap)
        result=audit(seen,now)
        require(result==read((path/(p.stem+'-gate.json')).read_bytes()),'evidence chain')
        print(p.stem,max(s['observed_at'] for s in snap.values()),result['coverage'],result['final_window'])
    require(bool(seen),'no evidence')


if __name__=='__main__':
    verify(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT)
