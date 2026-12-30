"""Label-free AT-SPI geometry, popup ownership and direct integer evidence."""
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
BASE=HERE if (HERE/"bound_desktop.py").is_file() else HERE/"tools/hcsn/grounded_stem_20261230"
sys.path.insert(1,str(BASE))
from bound_desktop import nodes as old_nodes, text, find_root

# Exact own title, partial title, type match, parent, region, enabled,
# sensitive, wrong type, not enabled+sensitive.
OPEN=(2048,1024,128,64,32,16,8,0,0)
STRICT=OPEN[:-2]+(-4096,-4096)
HEADS=(OPEN,STRICT)
MINIMUM=(1024,2048)
SKIP={'application','frame','dialog','window','filler','panel','tool bar','menu bar',
      'scroll pane','separator','root pane','layered pane','alert'}
MENU={'menu','menu item','radio menu item','check menu item'}
KINDS={'page tab':'tab','link':'link','check box':'checkbox','check menu item':'checkbox',
       'radio button':'radio','radio menu item':'radio','text':'text','entry':'text'}
TYPES={'button':{'push button','toggle button','button','push button menu'},
       'checkbox':{'check box','check menu item'},'radio button':{'radio button','radio menu item'},
       'menu':{'menu'},'menu item':MENU-{'menu'},'link':{'link'},'tab':{'page tab'},
       'label':{'label','static'},'list item':{'list item','table cell'},'cell':{'table cell'},
       'combo box':{'combo box'},'text field':{'text','entry'},'heading':{'heading'},
       'image':{'image','icon'},'slider':{'slider'}}
TYPED=re.compile('^\\s*('+'|'.join(sorted(TYPES,key=len,reverse=True))+r')\b',re.I)


def words(s):
    return set(re.findall(r'\w+',text(s)))


def inside(x,y,rect):
    a,b,c,d=rect
    return a<=x<a+c and b<=y<b+d


def own_menu(role,rect,overlays):
    """Restore only rows whose bounds agree with the top override-redirect popup."""
    if role not in MENU or not overlays:
        return False
    top=overlays[-1]
    if top[3] is not True:
        return False
    x,y,w,h=rect
    a,b,c,d=top[1]
    return (w*2>=c and h<=d and x>=a-2 and y>=b-2 and
            x+w<=a+c+2 and y+h<=b+d+2)


def title(s):
    return text(s).replace('&','').replace('…','').rstrip('.').strip()


def target(query):
    quoted=re.findall(r'"([^"]+)"',query)
    kind=None
    if quoted:
        name=quoted[0]
        suffix=query.split('"',2)[-1]
        tag=TYPED.match(suffix)
        if tag:
            kind=tag[1].lower()
        parent=quoted[1] if len(quoted)>1 else ''
    else:
        name=re.sub(r'\s+icon$','',query,flags=re.I)
        parent=''
    return title(name),kind,title(parent)


def features(candidate,query,width,height):
    obj,kind,parent=target(query)
    label=title(candidate['label'])
    exact=bool(obj and label and (obj==label or title(query)==label))
    token=words(label)
    shared=token & words(obj)
    partial=not exact and bool(shared) and (len(shared)>=2 or
            (min(len(token),len(words(obj)))==1 and max(map(len,shared))>=4))
    typed=kind is not None
    match=typed and candidate['role'] in TYPES[kind]
    group=bool(parent and parent in candidate['parents'])
    x,y=candidate['xy']
    hint=query.rsplit('"',1)[-1].casefold()
    flags=[check for w,check in [('left',3*x<width),('right',3*x>=2*width),
                                ('top',3*y<height),('bottom',3*y>=2*height)]
           if re.search(r'\b'+w+r'\b',hint)]
    region=bool(flags) and all(flags)
    states=candidate['states']
    on='enabled' in states
    allowed='sensitive' in states
    return tuple(map(int,(exact,partial,match,group,region,on,allowed,typed and not match,
                          not (on and allowed))))


def selectable(tree,width,height,query,scale):
    if type(scale) not in (int,float) or scale not in (1,2):
        raise ValueError('only 1x or 2x screen coordinates')
    scale=int(scale)
    stack=tree.get('xstack',[])
    parents={n['i']:n for n in tree['nodes']}
    terms=words(query)
    titles={text(t) for t in re.findall(r'"([^"]+)"',query)}|{text(query)}
    old={}
    popup={}
    for node in tree['nodes']:
        states=set(node['states'])
        if not {'showing','visible'}<=states or not node.get('box') or not node.get('name'):
            continue
        role=node['role']
        if role in SKIP:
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
        overlays=[] if start is None else [s for s in stack[start+1:] if inside(cx,cy,s[1])]
        if overlays and not own_menu(role,node['box'],overlays):
            continue
        ancestors=[]
        p=node
        while p.get('p',-1)>=0 and len(ancestors)<64:
            p=parents.get(p['p'],{})
            ancestors.append(title(p.get('name','')) if p.get('role')!='application' else '')
        lexical=words(label)
        overlap=len(lexical&terms)/max(1,len(lexical|terms))
        rank=(int(k in titles),int(k in text(query)),overlap,int('enabled' in states))
        identity=(cx,cy,k)
        xy=(int((x+w/2)*scale),int((y+h/2)*scale))
        c=dict(xy=xy,logical=(cx,cy),label=label,role=role,states=states,parents=ancestors,
               popup=bool(overlays),rank=rank,identity=identity)
        dest=popup if overlays else old
        if identity not in dest or rank>dest[identity]['rank']:
            dest[identity]=c
    return old,popup


def prepare(tree,width,height,query,scale):
    baseline=old_nodes(tree,width,height,query)
    old,pop=selectable(tree,width,height,query,scale)
    keep=[]
    for n in baseline:
        c=old[(*n['xy'],text(n['text']))]
        if c['label']!=n['text'] or KINDS.get(c['role'],'button')!=n['kind']:
            raise ValueError('original centres changed')
        keep.append(c)
    def visible(c):
        return 0<=c['xy'][0]<width and 0<=c['xy'][1]<height
    # Preserve the original shortlist before extending it. Drop any corrected
    # off-screen point, even if the unscaled coordinate would have been in range.
    prefix=[c for c in keep if visible(c)]
    ids={c['identity'] for c in keep}
    rest=[c for c in [*old.values(),*pop.values()] if c['identity'] not in ids and visible(c)]
    rest.sort(key=lambda c:(c['rank'],c['popup']),reverse=True)
    seen=set()
    unique=[]
    for c in prefix+rest:
        if c['identity'] not in seen:
            unique.append(c)
            seen.add(c['identity'])
    wide=unique[:64]
    return dict(obs=dict(q='Click '+query,p=[],nodes=baseline),
                raw=[list(c['logical']) for c in keep],converted=[list(c['xy']) for c in keep],
                scale=scale,width=width,height=height,
                all_xy=[list(c['xy']) for c in unique],cut=len(prefix),
                popup=[c['popup'] for c in wide],
                bits=[features(c,query,width,height) for c in wide])


def pick(scores,minimum):
    if not scores:
        return -1
    best=max(scores)
    if best<minimum or scores.count(best)!=1:
        return -1
    return scores.index(best)
