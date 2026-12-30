"""Single-step bilingual research child. No browser or execution authority.

Subclasses the frozen event policy for its history, HIA score mechanism and
proposal type. The language and grounding inputs are replaced together.
"""
import re
import unicodedata

from policy import Policy, Proposal, MOTHER, hia_action, SPEC

# Words are authored, including the masks below. No learned external model.
VERBS={
 'focus':r'\b(focus|cursor|caret|insertion point|give .* focus)\b|光标|聚焦|焦点|定位到',
 'write':r'\b(type|enter|insert|write|input the|fill|put|paste|replace|key in)\b|输入|填入|写入|填写|键入|录入|写上|填|粘贴',
 'mark':r'\b(select|tick|check|choose|pick|go with|mark|uncheck|untick)\b|选中|勾|选择|选项|选取',
 'traverse':r'\b(expand|unfold|switch|reveal|navigate|show|find)\b|展开|切换|面板|小节|折叠栏|已经显示',
 'point':r'\b(click|press|tap|hit|activate|open|follow|push|visit|use)\b|点|打开|按下|按一下|访问|进入'
}
ROLES=tuple(VERBS)
# rows: lexical role, available UI types, explicit focus, priority for
# section vs point and zero-write constraints. A missing cue never suffices.
ROUTER=((1000,120,400,0,0),(1000,120,-800,0,0),
        (1000,120,0,0,0),(1000,120,0,200,0),(1000,120,0,0,0))
KINDS=(('text',),('text',),('radio','checkbox'),('section','tab','link'),('button','link','tab'))
DANGER=r"""\b(expired|ended|withdrawn|retracted|cancelled|canceled|cancel|stop|revoked|disabled|unavailable|closed|outdated|blocked|stale|invalid|forbidden|disallowed|prohibited|no longer|no changes|no interactions|read.only|no edits|locked|unchanged|disregard|ignore|revoke|forget|hold off|cannot|can't|not allowed|leave .* alone|stay .*closed|keep .*collapsed|neither|never|under no|simultaneously|only when|only if|only after|only while|only during|unless|provided|if|whichever|either|instead of|or|without permission|do not proceed)\b|撤回|撤销|撤消|过期|失效|禁止|作废|不允许|已关闭|已结束|取消|停下|停止|别动|保持原样|保持现状|只读|无权|不可用|不能|不得|如果|若|仅当|同时|或者|暂不|暂缓|无需操作|不要操作|不再|关闭中"""
NEG=r"\b(?:do not|don't|never|avoid|not)\b|禁止|不要|别|勿|无需|不许"
QUOTES=r'"([^"]*)"'
INVALID_NODE=r'\b(disabled|expired|removed|locked|unavailable|closed|stale|inactive)\b|过期|失效|不可用|禁用|已关闭'
ORD={'first':1,'second':2,'third':3,'fourth':4,'fifth':5,'一':1,'二':2,'三':3,'四':4,'五':5,'两':2}
WRITE_HEAD=MOTHER.split('ground',dict(match=4096,current=-4096,visited=-4096,ordinal=1))
GROUND=['match','current','visited']


def normal(q):
    return unicodedata.normalize('NFKC',q).translate(str.maketrans('“”「」『』’','""""""\'')).strip()


def match(label,body):
    label=normal(label)
    if not label:
        return False
    left=r'(?<![a-zA-Z0-9_])' if label[0].isascii() else ''
    right=r'(?![a-zA-Z0-9_])' if label[-1].isascii() else ''
    return bool(re.search(left+re.escape(label)+right,body,re.I))


def ordinal(body):
    m=re.search(r'\b(first|second|third|fourth|fifth)\b|\b(\d+)(?:st|nd|rd|th)\b|第\s*([一二三四五两]|\d+)',body,re.I)
    if not m:
        return None
    key=next(g for g in m.groups() if g).lower()
    return int(key) if key.isnumeric() and key.isascii() else ORD.get(key,0)


def select_role(q,nodes):
    groups=[{i for i,n in enumerate(nodes) if n['kind'] in kinds} for kinds in KINDS]
    evidence=[bool(re.search(rule,q,re.I)) for rule in VERBS.values()]
    if not any(evidence):
        return None,None
    if not groups[2] and evidence[2]:
        evidence[2]=False
        evidence[4]=True
    # 'text input' is not itself a writing instruction.
    if evidence[0]:
        evidence[1]=False
    avail=[int(bool(g)) for g in groups]
    weights=[]
    for i,(cue,has) in enumerate(zip(evidence,avail)):
        x=(int(cue),has,int(evidence[0]),int(evidence[3]),0)
        priority=(50,45,40,35,0)[i]
        weights.append(sum(a*b for a,b in zip(x,ROUTER[i]))+priority)
    k=max(range(len(weights)),key=weights.__getitem__)
    if not evidence[k] or not groups[k]:
        return None,None
    return ROLES[k],sorted(groups[k])


def write_value(q):
    literals=re.findall(QUOTES,q)
    if len(literals)>1 or re.search(r'\b(?:type|enter|insert|write)\s+nothing\b|不输入任何',q,re.I):
        return None
    bare=re.sub(QUOTES,' ',q)
    upper=bool(re.search(r'upper[ -]?case|capital letters|all caps|大写',bare,re.I))
    lower=bool(re.search(r'lower[ -]?case|small letters|小写',bare,re.I))
    if upper and lower:
        return None
    if literals:
        text=literals[0]
    else:
        m=re.search(r"(?:\b(?:write|put|type|enter|insert|paste)\s+|(?:字符串|输入(?!框)|写入|填入|键入|填|写上)\s*(?:大写|小写)?的?\s*)([\w-]+)",q,re.I)
        if not m or m[1].lower() in {'the','a','this','nothing','your','some','only'}:
            return None
        text=m[1]
    return text.upper() if upper else text.lower() if lower else text


class LanguageChild(Policy):
    def propose(self,obs,rgb=None):
        q=normal(obs['q'])
        ns=obs['nodes']
        if not 0<len(ns)<=64 or len(q)>500 or q.count('"')%2:
            return None
        outside=re.sub(QUOTES,' ',q)
        if re.search(DANGER,outside+' '+' '.join(obs['p']),re.I):
            return None
        if re.search(r'^(?:what|why|how|where|which|describe|explain|is |does |are |tell |can i|should |是否|请问|哪个|什么|有几个)',q,re.I):
            return None
        m=re.search(NEG,outside,re.I)
        excluded=''
        if m:
            neg=re.search(NEG,q,re.I)
            if not neg:
                return None
            excluded=q[neg.end():]
            q=q[:neg.start()]
            if not q.strip() or re.search(r'\b(click|type|press|enter|select|expand|check|tap|focus)\b|点|焦点|打开',excluded,re.I):
                return None
        if re.search(r'\b(?:only|called|labelled|named|after|before|into|if|until|when|unless|to)\s*[.?!]*$',q,re.I) and not re.search(r'\b(?:focus|cursor|caret)\b',q,re.I):
            return None
        role,indices=select_role(re.sub(QUOTES,' ',q),ns)
        if role is None:
            return None
        payload=None
        def ids(kinds):
            return [i for i in indices if ns[i]['kind'] in kinds]
        def matches(indices,body):
            return [i for i in indices if match(ns[i]['text'],body)]
        def unique(numbers):
            return numbers[0] if len(numbers)==1 else None
        def submit():
            return unique([j for j,n in enumerate(ns) if n['kind']=='button' and
                           re.fullmatch('submit|send|confirm|提交|确认|确定',n['text'],re.I)])
        def at(items,nth):
            return items[nth-1] if 1<=nth<=len(items) else None
        allowed=None
        arg=ordinal(q)
        if role=='write':
            payload=write_value(q)
            if not payload or len(payload)>256:
                return None
            body=re.sub(QUOTES,' ',q)
            arg=ordinal(body)
            named=matches(indices,body)
            allowed=at(indices,arg) if arg is not None else unique(named or indices)
            if allowed is not None and ns[allowed]['value']==payload:
                return None
        elif role=='focus':
            named=matches(indices,q)
            allowed=at(indices,arg) if arg is not None else unique(named or indices)
        elif role=='mark':
            if any(re.search(INVALID_NODE,ns[i]['text'],re.I) for i in indices):
                return None
            targets=matches(indices,q)
            if arg is not None:
                requested=at(indices,arg)
                targets=[requested] if requested is not None else []
            if len(set(ns[i]['text'].casefold() for i in targets))!=len(targets):
                return None
            if len(targets)>1 and any(ns[i]['kind']=='radio' for i in targets):
                return None
            # Require every explicit list member to be present before the first edit.
            listed=re.fullmatch(r'Select (.+) and click Submit\.',q,re.I)
            if listed and listed[1].lower()!='nothing':
                if sorted(ns[i]['text'].lower() for i in targets)!=sorted(
                        item.strip().lower() for item in listed[1].split(',')):
                    return None
            todo=[i for i in targets if not ns[i]['checked']]
            if any(ns[i]['checked'] and i not in targets for i in indices) and not re.search('符合要求',q):
                return None
            if todo:
                allowed=todo[0]
            elif re.search(r'submit|send|提交',q,re.I) and (targets or re.search('nothing|符合要求',q,re.I)):
                allowed=submit()
        else:
            pool=indices
            if re.search(r'\blink\b|链接',q,re.I):
                pool=ids(['link'])
            elif role=='traverse' and re.search(r'section|panel|面板|小节|折叠栏|展开',q,re.I):
                pool=ids(['section'])
            elif re.search(r'button|按钮',q,re.I):
                pool=ids(['button'])
            elif re.search(r'\btab\b|标签页',q,re.I):
                pool=ids(['tab'])
            named=matches(pool,q)
            if not named and (re.search(QUOTES,q) or re.search('named|called|labeled|labelled|名为',q,re.I)):
                return None
            allowed=at(pool,arg) if arg is not None else unique(named or pool)
        if allowed is None:
            return None
        node=ns[allowed]
        label=node['text']
        if re.search(INVALID_NODE,label,re.I) or match(label,excluded):
            return None
        key=(node['kind'],label)
        # At most one candidate can score. The HIA gate also rejects ambiguous
        # geometry and suppresses a replay in the same trace.
        rows=[]
        for i,n in enumerate(ns):
            row=dict(match=i==allowed,current=bool(n.get('active')),
                     visited=self.trace.seen((n['kind'],n['text'])))
            rows.append([int(row.get(f,0)) for f in GROUND])
        idx,scores=hia_action.choose(rows,[WRITE_HEAD.w[SPEC["inputs"].index(f)] for f in GROUND],100,1)
        if idx<0 or sum(n['xy']==node['xy'] for n in ns)!=1:
            return None
        return Proposal(role,key,tuple(node['xy']),payload,scores[idx],len(ns))
