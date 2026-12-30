"""Hand-set spatial comparison field. Unknown reference, infeasible or tied -> abstain."""
from dataclasses import dataclass
from datetime import datetime
import re

from language_child import normal, match, QUOTES
from spatial import SpatialChild
from policy import Proposal, hia_action

# [eligible, signed distance from anchor, absolute cross-axis offset].
# Candidates are in x=0..164, y=50..359. 512 dominates the maximum 309 distance.
EDGE = {'east':(1,0),'west':(-1,0),'north':(0,-1),'south':(0,1)}
W = (1024,-1,-512)


def relative(nodes,anchor,direction,aligned=False):
    """Find closest forward point, preferring alignment lexicographically."""
    if not nodes or len(nodes)>64 or direction not in EDGE:
        return None
    ax,ay=anchor
    dx,dy=EDGE[direction]
    rows=[]
    for n in nodes:
        x,y=n['xy']
        if type(x)!=int or type(y)!=int or not(0<=x<165 and 50<=y<360):
            return None
        a,b=x-ax,y-ay
        forward=a*dx+b*dy
        cross=abs(a*dy-b*dx)
        rows.append([int(forward>0 and (not aligned or not cross)),max(0,forward),min(cross,1) if not aligned else cross])
    idx,score=hia_action.choose(rows,W,1,1)
    return nodes[idx] if idx!=-1 else None


def unique(items):
    return items[0] if len(items)==1 else None


def named(nodes,text):
    return [n for n in nodes if match(n['text'],text)]


def focus_body(ns,q,hints):
    if re.search(r'\b(?:notice|warning|validation|invalid|errors?)\b|错误|提示|更正',q,re.I):
        if re.search('containing|值为',q,re.I):
            values=re.findall(QUOTES,q)
            return unique([n for n in ns if n['value'] in values])
        labels=named(ns,hints)
        if labels and re.search('latest|last|最后|最近|最新',q,re.I):
            return max(labels,key=lambda n:hints.rfind(n['text']))
        return unique(labels)
    blank=re.search('blank|empty|unfilled|未填写|未填|空白',q,re.I)
    if blank:
        ns=[n for n in ns if not n['value']]
        if re.search('必填|required',q,re.I):
            ns=[n for n in ns if '*' in n['text']]
        ns=sorted(ns,key=lambda n:(n['xy'][1],n['xy'][0]))
        if re.search('second|第二',q,re.I):
            return ns[1] if len(ns)>=2 else None
        if re.search('first|首|第一',q,re.I):
            return ns[0] if ns else None
        return unique(ns)
    if re.search(r'有内容|已填|nonempty|non-empty',q,re.I):
        return unique([n for n in ns if n['value']])
    return None


def scene(obs):
    """Closed compositional cases. A recognized but unresolved relation must abstain."""
    q=normal(obs['q'])
    bare=re.sub(QUOTES,' ',q)
    ns=obs['nodes']
    hints=' '.join(obs['p'])
    group=lambda k:[n for n in ns if n['kind']==k]
    if re.search(r'\b(?:withdrawn|expired|revoked|rescinded|wait for me|take that back|on conflict|do nothing|do not|only if|no longer|if |not allowed|ignore (?:it|the))\b|撤回|撤销|不算了|作废|不要动|不允许|失效|已过期|暂缓|请勿',bare+' '+hints,re.I):
        return True,None,None
    focus=bool(re.search(r'\bfocus\b|光标|插入点|焦点|定位到|点进|\bcursor\b',bare,re.I))
    lower=bare.lower()
    if group('tab') and re.search('selected|current|已选|当前',lower):
        d='west' if re.search('left|左',lower) else 'east' if re.search('right|右',lower) else None
        if d:
            a=unique([n for n in group('tab') if n['active']])
            return True,relative(group('tab'),a['xy'],d) if a else None,None
    if re.search('collapse|折叠起来|收起(?!的)',lower) and group('section'):
        return True,unique([n for n in group('section') if n['active']]),None
    d=None
    for label,s in [('below|下方|下面紧','south'),('just above|上方|上面紧','north'),
                    ('left of|immediately before|左侧紧邻','west'),('right of|immediately after|右侧紧邻','east')]:
        if re.search(label,lower):
            d=s
            break
    same_row=bool(re.search('same row|同行|同一行',lower))
    if d or same_row:
        mentions=named(ns,q)
        anchor=unique([n for n in mentions if n['kind']!=('text' if focus else 'button')])
        if not anchor:
            anchor=unique(mentions)
        if anchor:
            pool=group('text') if focus else group('section') if 'section' in lower or '展开' in q else group('button')
            if not pool:
                return True,None,None
            if d:
                return True,relative(pool,anchor['xy'],d,same_row),None
            return True,unique([n for n in pool if n['xy'][1]==anchor['xy'][1] and n!=anchor]),None
    if focus:
        n=focus_body(group('text'),q,hints)
        if n:
            return True,n,None
    if re.search('only .*not selected|唯一.*未勾|唯一.*未选',lower):
        return True,unique([n for n in group('checkbox') if not n['checked']]),None
    if re.search('remove the check|取消勾选|去除勾选|清除勾选|uncheck ',lower):
        chosen=[n for n in group('checkbox') if n['checked']]
        return True,unique(named(chosen,q) or chosen),None
    if re.search('switch from|set the choice to|选中',lower) and group('radio'):
        radio=[n for n in group('radio') if not n['checked']]
        matched=named(radio,q)
        if matched and len(named(group('radio'),q))<=1 or 'switch from' in lower:
            return True,unique(matched),None
    fields=group('text')
    if (re.search(r"(?<![-\w])copy(?![-\w])|抄到",lower) and fields):
        src=unique([n for n in group('textarea')+fields if n['value']])
        dest=unique([n for n in fields if not n['value']])
        return True,dest if src else None,src['value'] if src else None
    if re.search('blank|未填|空白',lower) and len(re.findall(QUOTES,q))==1 and fields:
        literal=re.findall(QUOTES,q)[0]
        return True,unique([n for n in fields if not n['value']]),literal
    if 'format' in lower and 'date' in lower and fields:
        date=re.search(r'\b([A-Za-z]+ \d{1,2}, \d{4})\b',q)
        fmt=next((s for s in ('YYYY/MM/DD','YYYY-MM-DD','MM/DD/YYYY') if s in hints.upper()),None)
        if date and fmt:
            try:
                s=datetime.strptime(date[1],'%B %d, %Y').strftime(
                    fmt.replace('YYYY','%Y').replace('MM','%m').replace('DD','%d'))
                return True,unique(fields),s
            except ValueError:
                pass
        return True,None,None
    if re.search('冒号后|after the colon',lower):
        lit=re.findall(r'[:：]\s*(\d+)\b',hints)
        return True,unique(named(fields,q)) if len(lit)==1 else None,unique(lit)
    return False,None,None


class RelationChild(SpatialChild):
    def propose(self,obs,rgb=None):
        if not 0<len(obs['nodes'])<=64:
            return None
        resolved,n,payload=scene(obs)
        if not resolved:
            return super().propose(obs,rgb)
        if not n or (payload is not None and (not payload or len(payload)>256)):
            return None
        if sum(m['xy']==n['xy'] for m in obs['nodes'])!=1:
            return None
        key=(n['kind'],n['text'])
        # One active event, replay suppression from the shared HCSN trace.
        i,s=hia_action.choose([[1,int(self.trace.seen(key))]],[1024,-2048],1,1)
        if i<0:
            return None
        role={'text':'focus' if payload is None else 'write','section':'traverse','tab':'traverse',
              'checkbox':'mark','radio':'mark','button':'point','link':'point'}[n['kind']]
        return Proposal(role,key,tuple(n['xy']),payload,s[0],len(obs['nodes']))
