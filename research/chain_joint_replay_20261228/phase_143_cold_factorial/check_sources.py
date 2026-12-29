import re,json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from project import decode,project,HERE,need,H
def run():
    x=decode(HERE/'factorial.zb64')
    need(project(x)==json.loads((HERE/'measurements.json').read_text()),'projection')
    src=json.loads((HERE/'sources.json').read_text())
    need(set(src)==set("ABCD"),'arms')
    for key,folder,case,tree,h,roster in x['layouts']:
        s=src[key]
        need([s['tree'],s['binary'],s['roster']]==[tree,h,roster],key)
        if key=='A':
            need(not s['files'] and s['public_commit']=='1b2bedcd13554c7abe07aa0a37b3c27a923fe3a7','base')
            continue
        need((s['public_commit']=='f233aef5d0749e14900734eddf900bb8d12d80f9') if key=='D' else s['public_commit'] is None,'authority')
        p=HERE/({'B':'source','C':'groups','D':'joint'}[key]+'.patch')
        raw=p.read_text()
        pairs=re.findall(r'^diff --git a/(.+?) b/\1\nindex ([a-f0-9]{40})\.\.([a-f0-9]{40}) 100644$',raw,re.M)
        need(len(pairs)==len(s['files'])==raw.count('diff --git '),'files')
        need({k:[a,b] for k,a,b in pairs}=={k:v[:2] for k,v in s['files'].items()},'patch headers')
        print(key,tree,len(pairs),H(p.read_bytes()))
    print('OK 4 source/roster/binary identities, 32 native calls, patch headers')
if __name__=='__main__':run()
