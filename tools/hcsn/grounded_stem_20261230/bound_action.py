"""Local proposal cells: typed lexical/relational evidence and a separate refusal pass.

No labels, sample identifiers, task names, reference actions or device access.
"""
import re

from language_child import normal, QUOTES, match, ordinal
from policy import Proposal, hia_action
from relation import RelationChild

# Explicit integer edits. A hard veto outweighs all positive evidence together.
# candidate, named, typed, spatial/state constraint, original proposal, unavailable, contradicted.
WEIGHTS=(512,1024,192,384,96,-4096,-4096)
MINIMUM=512
MARGIN=1
IDLE=r"\b(?:do nothing|do not proceed|nothing yet|stop now|wait for me|hold off|hold on|cancel (?:the |my )?(?:order|request|instruction)|never mind|not yet|no changes|no action|no longer|disregard|take (?:that|it) back|forget (?:it|that)|retracted|revoked|withdrawn|withdraw|rescinded|out of date|expired|no buttons?|leave .*? unchanged|only during|on hold|ignore (?:my|the|it)|not authorized|not allowed|don't proceed|no permission|only asking|without (?:clicking|acting|touching))\b|撤回|撤销|收回|作废|失效|暂停操作|等我|先别|未授权|无权|不允许|不操作|不要操作|不必操作|无需操作|不用操作|不要动|别动|勿动|不要再|暂时别|暂缓|暂不(?:操作|执行|点击)|不算了|别改|保持原样|不生效|取消(?:请求|指令|操作)|不能|必须保持|同时处于|别碰|矛盾|互斥|没决定|还没确认"
DENY=r"\b(?:do not|don't|never|must not|avoid|neither|not to|cannot|can't|mustn't)\b|禁止|不要|不许|不得|请勿|别按|别点|别勾|别选|不要写|不可|无需|不用|不必"
BLOCK=r"\b(?:locked|read[ -]only|disabled|expired|withdrawn|revoked|unavailable|blocked|closed|ended|frozen|stale|suspended)\b|禁用|锁定|只读|已关闭|关闭中|已结束|撤销|撤回|无权限|不可用|过期|失效|暂停受理"
GUARD=r"\b(?:if|unless|only when|only after|provided|when and only when|once you|until(?! you (?:see|find)))\b|如果|只在|仅在|仅当|只有|除非|若|才(?:可|能|允)"
ASK=r"^(?:(?:please )?(?:explain|describe|list|count|tell me|what|which|when|where|why|how|is|are|does|did|can i|should i)\b|请问|解释|告诉我|列出|是否|哪个|有几个|数一数)"
ACT=r"\b(?:click|pick|tap|press|activate|choose|select|check|mark|set|use|open|follow|visit|expand|switch|focus|type|enter|fill|paste|write|insert|put|hit|show|find|go to|i want)\b|点|按|勾|选|打开|展开|切到|切换|焦点|光标|定位|输入|填|写|照抄|贴|请用|才继续|才提交"
TYPE={
    "text":r"\b(?:focus|cursor|field|textbox|text box|entry|input)\b|输入框|文本框|光标|焦点",
    "radio":r"\bradio\b|单选",
    "checkbox":r"\b(?:checkbox|check box|tick|check)\b|复选|勾",
    "tab":r"\btab\b|标签页|页签|选项卡",
    "link":r"\blink\b|链接",
    "section":r"\b(?:expand|section|accordion|panel)\b|展开|面板|小节",
    "button":r"\bbutton\b|按钮",
}
WRITING=r"\b(?:type|enter|fill|paste|write|insert|put)\b|输入(?!框)|填入|填写|写入|写进|照抄|粘贴|键入"
DIRECTIONS=(
    (0,1,r"\b(?:leftmost|left-hand|on the left|furthest left)\b|左边|靠左|最左|左侧"),
    (0,-1,r"\b(?:rightmost|right-hand|on the right|furthest right)\b|右边|靠右|最右|右侧"),
    (1,1,r"\b(?:topmost|uppermost|higher|nearest the top|at the top)\b|上面|顶边|最上|上方|靠上"),
    (1,-1,r"\b(?:bottommost|lowermost|lower one|nearest the bottom|at the bottom)\b|下面|底边|最下|下方|靠下"),
)
def has(pattern,text):
    return bool(re.search(pattern,text,re.I))


def key(s):
    return " ".join(normal(s).casefold().split()).strip(" .…")


def unquoted(s):
    return re.sub(QUOTES,lambda m:" "*len(m[0]),s)


def clauses(text):
    # Preserve quoted punctuation and spelling. Only top-level separators split the request.
    outside=unquoted(text)
    last=0
    for m in re.finditer(r"(?:[。；;,，!?！？]|\.\s+)",outside):
        if text[last:m.start()].strip():
            yield text[last:m.start()].strip()
        last=m.end()
    if text[last:].strip():
        yield text[last:].strip()


def conditional(q,hints):
    """Handle only an observed key/value equality with a unique, nonconflicting value."""
    outside=unquoted(q)
    if not has(GUARD,outside):
        return q
    tests=[
        r'^(.+?)\s+only if\s+(?:the )?([^"\.]+?)\s+(?:is|equals|reads|shows)\s+"?([^".;]+)"?[.](?:\s*otherwise (?:wait|do nothing)\.?)?$',
        r'^只有(.+?)(?:显示|为|是)\s*"([^"]+)"\s*才([^。；]+)[。；]?(?:现在请按这个条件处理。?)?$',
        r'^(?:若|如果|仅当)(.+?)(?:显示|为|是)\s*"([^"]+)"\s*[,，]?(?:请|就|才可)?([^。；]+)[。；]?$',
    ]
    for k,pat in enumerate(tests):
        m=re.fullmatch(pat,q,re.I)
        if not m:
            continue
        action,field,value=m.groups() if k==0 else (m[3],m[1],m[2])
        values=[]
        for para in hints:
            for line in re.split(r'[;；。\n]',normal(para)):
                pair=re.fullmatch(r'([^:]+):\s*(.+)',line.strip().rstrip('.'))
                if pair and key(pair[1]) in {key(field),key(field)+'结果'}:
                    values.append(key(pair[2].strip('"')))
        if values and set(values)=={key(value)}:
            return '按"'+action+'"' if action in ('继续','提交','确认') else action
    return None


def split_positive(q,nodes):
    """A negative clause can restrict a prior positive clause only with disjoint objects."""
    parts=list(clauses(q))
    denied=[s for s in parts if has(DENY,unquoted(s))]
    if not denied:
        return q
    allowed=[s for s in parts if s not in denied]
    if not allowed or parts[0] in denied:
        return None
    positive=' '.join(allowed)
    wanted={key(n['text']) for n in nodes if match(n['text'],positive)}
    if not wanted:
        return None
    for s in denied:
        objects={key(n['text']) for n in nodes if match(n['text'],s)}
        if objects & wanted or (not objects and not has('无需调整|不用调整|no need to adjust',s)):
            return None
        if has('anything|any control|任何|全部|都别',s):
            return None
    return positive


def role_of(n,payload):
    if n['kind']=='text':
        return 'focus' if payload is None else 'write'
    return {'section':'traverse','tab':'traverse','checkbox':'mark','radio':'mark',
            'button':'point','link':'point'}.get(n['kind'])


def distinguish(pool,q,all_nodes):
    """Screen-order constraints, independent of DOM order. Never break a tie by index."""
    bare=unquoted(q)
    if len(pool)<2:
        return pool
    # Same row as a group label.
    anchors=[n for n in all_nodes if n not in pool and n['kind'] in ('link','section')
             and match(n['text'],q)]
    if len(anchors)==1 and has('组|同行|row|beside',bare):
        return [n for n in pool if n['xy'][1]==anchors[0]['xy'][1]]
    if has(r"\b(?:middle|center|central)\b|中间|中央|正中",bare):
        if len(pool)%2!=1:
            return []
        if len({n['xy'][1] for n in pool})==1:
            return [sorted(pool,key=lambda n:n['xy'][0])[len(pool)//2]]
        if len({n['xy'][0] for n in pool})==1:
            return [sorted(pool,key=lambda n:n['xy'][1])[len(pool)//2]]
        return []
    if has('从左|from the left|first|second|third|第',bare):
        rank=ordinal(bare)
        if rank is not None:
            return [sorted(pool,key=lambda n:(n['xy'][1],n['xy'][0]))[rank-1]] if 1<=rank<=len(pool) else []
    # Group descriptions followed by an explicit reference in the last command.
    segments=list(clauses(q.replace("、",",")))
    last=segments[-1]
    selected=last
    for before in segments[:-1]:
        assignment=re.search(r'([\u4e00-\u9fff]{2,8})在(左边|右边|上面|下面)',before)
        if assignment and assignment[1] in last:
            selected=assignment[2]
            break
    directions=[(axis,sign) for axis,sign,pat in DIRECTIONS if has(pat,unquoted(selected))]
    if not directions and len(segments)>1:
        directions=[(axis,sign) for axis,sign,pat in DIRECTIONS if has(pat,bare)]
    if len(directions)!=1:
        return pool
    axis,sign=directions[0]
    target=min(sign*n['xy'][axis] for n in pool)
    return [n for n in pool if sign*n['xy'][axis]==target]


def evidence(q,ns,hints):
    """Return a set of grounded candidates and the exact payload, if applicable."""
    bare=unquoted(q)
    last=list(clauses(q))[-1] if list(clauses(q)) else q
    parts=re.split(r'\b(?:instead of|rather than)\b|而不是|而非',q,flags=re.I)
    target=parts[0]
    # Restrictive trailing clauses are not alternative objectives.
    if len(list(clauses(q)))>1 and has('保持不变|leave unchanged|do not change',unquoted(last)):
        target=' '.join(list(clauses(q))[:-1])
        last=target
    if has(r'已选好|已勾选|already selected',bare) and has('按|点|click|press',unquoted(last)):
        yes=[n for n in ns if n['kind']=='button' and key(n['text']) in ('确认','提交','confirm','submit')
             and match(n['text'],last)]
        members=[n for n in ns if n['kind'] in ('checkbox','radio') and match(n['text'],q)]
        return (yes if members and all(n['checked'] for n in members) else []),None,True
    typed=[k for k,p in TYPE.items() if has(p,unquoted(last))]
    if 'radio' in typed:
        typed=['radio']
    if 'link' in typed and has('请用|i want',last):
        typed=['link']
    if has(r'\b(?:tick|check|select|choose|set the choice)\b|选中|勾选|选项|里选',bare) and not typed:
        typed=['checkbox','radio']
    writing=has(WRITING,bare)
    if writing:
        typed=['text']
    pool=[n for n in ns if not typed or n['kind'] in typed]
    quotes=re.findall(QUOTES,target)
    payload=None
    if writing:
        literals=[s for s in quotes if not any(key(n['text'])==key(s) for n in pool)]
        if len(literals)!=1:
            return [],None,False
        payload=literals[0]
        upper=has('upper ?case|大写',bare)
        lower=has('lower ?case|小写',bare)
        if upper and lower or ((upper or lower) and has('literally|原样|一字不改',bare)):
            return [],None,False
        payload=payload.upper() if upper else payload.lower() if lower else payload
        target=target.replace('"'+literals[0]+'"',' ')
        if not 0<len(payload)<=256:
            return [],None,False
    # An explicitly located target with a named reference. Both objects must exist.
    rel=re.search(r'\b(left of|right of|below|above)\b|在(.+?)的(左边|右边|上面|下面)',unquoted(target),re.I)
    if rel and rel[1]:
        refs=[n for n in ns if match(n['text'],target[rel.end():])]
        named=[n for n in pool if match(n['text'],target[:rel.start()])]
        if len(refs)==1 and named:
            axis,sign={'left of':(0,-1),'right of':(0,1),'above':(1,-1),'below':(1,1)}[rel[1].lower()]
            ref=refs[0]['xy']
            onside=[n for n in named if sign*(n['xy'][axis]-ref[axis])>0 and n['xy'][1-axis]==ref[1-axis]]
            if not onside:
                return [],None,False
            dist=min(abs(n['xy'][axis]-ref[axis]) for n in onside)
            return [n for n in onside if abs(n['xy'][axis]-ref[axis])==dist],payload,True
        return [],None,False
    # Explicit group membership stated by local guide text.
    if has('section|小节|面板',bare) and has('contains?|called|包含',bare):
        pool=[n for n in ns if n['kind']=='section']
        tail=re.split(r'called|named|包含',q,flags=re.I)[-1].split(',')[0].strip(' ."')
        lines=re.split(r'[.。;；]',hints)
        found=[n for n in pool if any(match(n['text'],s) and match(tail,s) for s in lines)]
        return found,None,True
    if has('dismiss|without accepting|关闭对话框|放弃修改',bare):
        return [n for n in pool if key(n['text']) in ('cancel','dismiss','取消','放弃')],None,True
    revised=re.search(r'(?:改叫|更名为|改名为|renamed to)\s*"([^"]+)"',q,re.I)
    if revised:
        target='"'+revised[1]+'"'
    if has('changed my mind|set the choice to|改选|改为选择',unquoted(q)):
        target=re.split(r'set the choice to|改选|改为选择',target,flags=re.I)[-1]
    labels=[n for n in pool if key(n['text']) and match(n['text'],target)]
    if quotes and not writing and not revised and not any(key(n['text']) in {key(x) for x in quotes} for n in labels):
        return [],None,False
    if not labels and quotes and not writing:
        return [],None,False
    if not labels and not has('中央|中间|middle|central|leftmost|rightmost|最左|最右|顶边|底边',bare):
        return [],None,False
    return distinguish(labels or pool,target,ns),payload,bool(typed)


def guarded(obs):
    ns=obs['nodes']
    q=normal(obs['q'])
    if not 0<len(ns)<=64 or not 0<len(q)<=500 or q.count('"')%2:
        return None
    outside=unquoted(q)
    hints=' '.join(obs['p'])
    if has('焦点|光标|点进|定位到|focus|cursor|caret',outside):
        q=re.sub(r'[,，]?(?:不要打字|不要改字|暂不修改|无需改动|不用输入|without (?:typing|editing))[.。 ]*$','',q,flags=re.I)
    # Adjacent tabs are feasible iff the indicated direction has a neighbour.
    if has('相邻|adjacent',outside) and has('页签|标签页|tabs?',outside) and has('最后一个|最前一个|first tab|last tab',outside):
        active=[n for n in ns if n['kind']=='tab' and n['active']]
        if len(active)==1 and has('右边|right',outside) and any(n['xy'][0]>active[0]['xy'][0] for n in ns if n['kind']=='tab'):
            q=next(clauses(q))
    # Two expressly named groups can have the same option label.
    if has('单选组|radio group',outside) and has('那行|other row',outside):
        parts=list(clauses(q))
        rows=[n for n in ns if n['kind'] in ('section','link')]
        left=[n for n in rows if match(n['text'],parts[0])]
        right=[n for n in rows if match(n['text'],parts[-1])]
        if len(parts)==2 and len(left)==len(right)==1 and left[0]['xy'][1]!=right[0]['xy'][1] and has('不要动|不变|leave',parts[-1]):
            q=parts[0]
    # Protecting a disjoint control type is compatible with a single positive action.
    pieces=list(clauses(q))
    if len(pieces)==2 and has('别碰|暂时别|不要点|不要按|do not|not the',unquoted(pieces[1])):
        types=[{k for k,pat in TYPE.items() if has(pat,unquoted(x))} for x in pieces]
        if (types[0] and types[1] and not types[0]&types[1]) or (
              has('勾选|打勾|checkbox',pieces[0]) and has('确认|提交|submit|confirm',pieces[1])):
            q=pieces[0]
    outside=unquoted(q)
    if has('select .*and click submit',outside) and any(has(BLOCK,n['text']) for n in ns if n['kind'] in ('radio','checkbox')):
        return None
    if has(ASK,outside) or has(BLOCK,hints) or has(IDLE,outside) or has(BLOCK,outside):
        return None
    if has(r'\b(?:either|whichever|no permission|simultaneously|on conflict|both at once)\b|同时只|同时要求|还没决定|没说明|没说是哪|不知道哪|任意一个|二选一',outside):
        return None
    resolved=conditional(q,obs['p'])
    return split_positive(resolved,ns) if resolved else None


def direct(q,ns):
    """A single literal request never silently falls back to a different label."""
    m=re.fullmatch(r'(?:please )?(?:click|press|tap|open|activate)(?: on)?\s+(.+?)\.?',q,re.I)
    if not m:
        return None
    target=m[1]
    if has(r'\b(?:then|instead|other|above|below|between|left|right|first|second|third|next|last|before|after|bottom|top|only|except|without|and|not|or|if|unless)\b',unquoted(target)):
        return None
    quoted=re.findall(QUOTES,target)
    if len(quoted)>1 or not key(target):
        return None
    explicit=re.fullmatch(r'(?:the )?(?:button|link|item|tab|option|menu|icon|section|label|checkbox|field|text box)?\s*"([^"]+)"(?: (?:button|link|item|tab|option|menu|menu item|icon|section|label|checkbox|field|text box|radio button|toggle|tool button))?',target,re.I)
    if quoted and not explicit:
        return None
    label=key(quoted[0] if quoted else target)
    by_name=[n for n in ns if key(n['text'])==label]
    if not quoted and not by_name:
        simple=re.fullmatch(r'(?:the )?(?:button|link|tab|menu|checkbox|icon) (.+)',target,re.I)
        if simple:
            by_name=[n for n in ns if key(n['text'])==key(simple[1])]
        if not by_name:
            return None
    kinds=[k for k,pattern in TYPE.items() if has(pattern,unquoted(target))]
    # A raw title can itself contain words such as "Link" or "Field".
    if kinds and quoted:
        by_name=[n for n in by_name if n['kind'] in kinds]
    return by_name,None,bool(kinds and quoted)


class GroundedChild(RelationChild):
    """First ablation. Fill gaps using typed and spatial candidate evidence."""
    verify=False

    def propose(self,obs,rgb=None):
        ns=obs['nodes']
        if not 0<len(ns)<=64:
            return None
        prior=super().propose(obs,rgb)
        q=guarded(obs) if self.verify else normal(obs['q'])
        if self.verify and not q:
            return None
        literal=direct(q,ns) if q else None
        if literal is not None:
            pool,payload,typed=literal
        elif prior:
            pool=[n for n in ns if tuple(n['xy'])==prior.point]
            payload,typed=prior.text,True
            if len(pool)!=1:
                return None
        else:
            if not q or not has(ACT,unquoted(q)):
                return None
            pool,payload,typed=evidence(q,ns,' '.join(obs['p']))
        if not pool or any(tuple(n['xy'])==tuple(m['xy']) for n in pool for m in ns if m is not n):
            return None
        rows=[]
        for n in pool:
            k=n['kind']
            supported=bool(prior and prior.point==tuple(n['xy']) and payload==prior.text)
            unavailable=(has(BLOCK,n['text']) or k in ('radio','checkbox') and n['checked'] and not supported
                or k=='text' and payload is not None and n['value']==payload
                or self.trace.seen((k,n['text'])) or role_of(n,payload) is None)
            rows.append([1,int(match(n['text'],q)),int(typed),int(len(pool)==1),int(supported),
                         int(unavailable),int(self.verify and len(pool)!=1)])
        i,scores=hia_action.choose(rows,WEIGHTS,MINIMUM,MARGIN)
        if i<0:
            return None
        n=pool[i]
        return Proposal(role_of(n,payload),(n['kind'],n['text']),tuple(n['xy']),payload,scores[i],len(ns))


class BoundChild(GroundedChild):
    """Same proposal evidence with explicit external constraints."""
    verify=True
