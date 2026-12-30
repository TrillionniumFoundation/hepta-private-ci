"""Glance-GUI desktop observations only. Public AT-SPI data, no screenshot or session access."""
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re
import tarfile
import unicodedata
import urllib.request

REVISION='189e3fe109549790c5eac5962b57d17593578dbd'
URL=f'https://huggingface.co/datasets/Vision-Decision/Glance-GUI/resolve/{REVISION}/shards/desktop/'
DEV='20261118T041827-0001'
EVAL='20261118T043018-0003'
PINS={
    DEV+'.jsonl':'fe1a26060896b2c688f06a2ddac7ced47f174fcd36f1ebc0f3676b769e3ab97c',
    DEV+'.a11y.tar':'fa42f714c809dd8bc0017a819b0ac7a81ad20cc2ce2fb91ee040c96abc688e8d',
    EVAL+'.jsonl':'f520e21e900c5ba8a48c0be5243127a8f16aa4d8b1313dd37e2c8c4e7ee821e4',
    EVAL+'.a11y.tar':'ca36b309d25dab1d046d9bb3ad85add70f12faac4e44efe686391b1d81040b96',
}


def ensure(root,name,download):
    file=root/name
    if download and not file.exists():
        root.mkdir(parents=True,exist_ok=True)
        with urllib.request.urlopen(URL+name,timeout=120) as response:
            payload=response.read(64<<20)
        if sha256(payload).hexdigest()!=PINS[name]:
            raise ValueError('download mismatch '+name)
        with file.open('xb') as out:
            out.write(payload)
    if sha256(file.read_bytes()).hexdigest()!=PINS[name]:
        raise ValueError('unexpected data '+name)
    return file


def index(path,seen):
    candidates=[]
    with path.open('rb') as f:
        for i,raw in enumerate(f):
            doc=json.loads(raw)
            h=doc['meta']['dhash']
            if not h or h in seen:
                continue
            seen.add(h)
            if not doc['questions']:
                continue
            selector=sha256(f'question:{i}'.encode()).hexdigest()
            j=int(selector,16)%len(doc['questions'])
            candidates.append((sha256(f'screen:{i}'.encode()).hexdigest(),i,j))
    return [(i,j) for _,i,j in sorted(candidates)[:384]], len(candidates)


def columns(r):
    return (r['W'],r['H'],r['a11y'])


def text(s):
    return ' '.join(unicodedata.normalize('NFKC',s).casefold().split()).strip(' .…')


def find_root(n,parents,stack):
    """Match the ancestor window to X stacking order by geometry only."""
    while n.get('p',-1)>=0:
        if n['role'] in ('frame','dialog','window','alert') and n.get('box'):
            matches=[i for i,s in enumerate(stack) if n['box'] in s[1:3]]
            if len(matches)==1:
                return matches[0]
        n=parents.get(n['p'],{})
    return None


def nodes(tree,width,height,query):
    """One identical, label-free lexical shortlist for all models."""
    stack=tree.get('xstack',[])
    parents={n['i']:n for n in tree['nodes']}
    terms=set(re.findall(r'\w+',text(query)))
    titles=set(text(t) for t in re.findall(r'"([^"]+)"',query))
    titles.add(text(query))
    choices={}
    for node in tree['nodes']:
        states=set(node['states'])
        if not {'showing','visible'}<=states or not node.get('box') or not node.get('name'):
            continue
        role=node['role']
        if role in ('application','frame','dialog','window','filler','panel','tool bar','menu bar',
                    'scroll pane','separator','root pane','layered pane','alert'):
            continue
        label=node['name'].strip()
        k=text(label)
        if not k or len(label)>256:
            continue
        x,y,w,h=node['box']
        cx,cy=int(x+w/2),int(y+h/2)
        if w<2 or h<2 or not (0<=cx<width and 0<=cy<height):
            continue
        start=find_root(node,parents,stack)
        if start is not None:
            if any(a<=cx<a+c and b<=cy<b+d for s in stack[start+1:] for a,b,c,d in [s[1]]):
                continue
        kind={'page tab':'tab','link':'link','check box':'checkbox','check menu item':'checkbox',
              'radio button':'radio','radio menu item':'radio','text':'text','entry':'text'}.get(role,'button')
        item=dict(kind=kind,text=label,xy=[cx,cy],value='',active='selected' in states,checked='checked' in states)
        words=set(re.findall(r'\w+',k))
        overlap=len(words&terms)/max(1,len(words|terms))
        rank=(int(k in titles),int(k in text(query)),overlap,int('enabled' in states))
        identity=(cx,cy,k)
        if identity not in choices or rank>choices[identity][0]:
            choices[identity]=(rank,item)
    top=sorted(choices.values(),key=lambda p:p[0],reverse=True)[:16]
    # Restore screen order instead of using shortlist rank as a tie breaker.
    return sorted((item for _,item in top),key=lambda n:(n['xy'][1],n['xy'][0],n['kind'],n['text']))


def prepare(root,download=False,dev=False):
    source=DEV if dev else EVAL
    train=ensure(root,DEV+'.jsonl',download)
    records=ensure(root,source+'.jsonl',download)
    archive=ensure(root,source+'.a11y.tar',download)
    if dev:
        selected=[(i,0) for i in range(8)]
        eligible=len(selected)
    else:
        with train.open('rb') as f:
            seen={json.loads(line)['meta']['dhash'] for line in f}
        selected,eligible=index(records,seen)
    positions=dict(selected)
    out={}
    with tarfile.open(archive,'r:') as data,records.open('rb') as f:
        for i,line in enumerate(f):
            if i not in positions:
                continue
            r=json.loads(line)
            width,height,ref=columns(r)
            path,member=ref.split(':',1)
            if path!=archive.name:
                raise ValueError('mismatched tree')
            with data.extractfile(member) as raw:
                tree=json.loads(gzip.decompress(raw.read()))
            query=r['questions'][positions[i]]['text']
            out[i]=dict(q='Click '+query,p=[],nodes=nodes(tree,width,height,query))
    return [out[i] for i,j in selected],selected,eligible


def references(root,selected,dev=False):
    """Scoring pass only, invoked after predictions have been sealed."""
    positions=dict(selected)
    out={}
    with (root/((DEV if dev else EVAL)+'.jsonl')).open('rb') as f:
        for i,line in enumerate(f):
            if i not in positions:
                continue
            q=json.loads(line)['questions'][positions[i]]
            if type(q['present']) is not bool or q['present']!=(q['box'] is not None):
                raise ValueError('inconsistent annotation')
            out[i]=(q['kind'],q['box'])
    return [out[i] for i,j in selected]
