"""Derive the frozen 12-repository panel without label-dependent selection."""
from collections import Counter,defaultdict
import json
from pathlib import Path

NAMES=["rails/rails","kubernetes/kubernetes","nodejs/node","denoland/deno","vitejs/vite","vuejs/core","facebook/react","redis/redis","elastic/elasticsearch","neovim/neovim","home-assistant/core","llvm/llvm-project"]


def panel(raw):
    if list(raw)!=NAMES:
        raise ValueError('repository order')
    out=[]
    for name,pages in raw.items():
        if len(pages)!=2 or any(len(p)>100 for p in pages):
            raise ValueError('pagination')
        seen={}
        for page in pages:
            for run,wf,when,flag in page:
                seen.setdefault(run,(wf,when,flag))
        groups=defaultdict(list)
        for run,(wf,when,flag) in seen.items():
            if flag in ('success','failure'):
                groups[wf].append((when,run,int(flag=='success')))
        options=[]
        for wf,items in groups.items():
            count=Counter(s[0] for s in items)
            ok=sorted(s for s in items if count[s[0]]==1)
            if len(ok)>=16:
                options.append((-len(ok),wf,ok[-16:]))
        if options:
            neg,wf,items=min(options)
            t,run,y=zip(*items)
            out.append(dict(repo=name,workflow=wf,count=-neg,t=list(t),run_ids=list(run),y=list(y)))
        else:
            out.append(dict(repo=name,missing=True))
    return out

if __name__=='__main__':
    import sys
    print(json.dumps(panel(json.loads(Path(sys.argv[1]).read_bytes())),separators=(',',':')))
