"""A separate single-turn proposal child for re-labelled and repeated UI targets."""
import re

from language_child import LanguageChild, normal, QUOTES, DANGER, hia_action

# Negative scope and explicit revocations dominate positive evidence.
HALT = (r"\b(?:no (?:button|buttons|link|links|text|field|inputs?|edits?|changes?|interaction|action)|"
        r"do nothing|take (?:it|that) back|rescinded|canceling|revoke|dismiss (?:the|my) request|"
        r"not valid|disallowed|cannot|suspended|withdraw|off limits|on hold|out of date|"
        r"read[ -]only|no permission|abandon|leave .{0,35} as (?:it is|is)|not yet|"
        r"without clicking|cancel my|invalidated)\b|"
        r"不要展开|不要切换|不要输入|不要再|不用|停用|关闭了|暂停|任何操作|收回|请勿|作废|不再|失效|先别|不可|无效|"
        r"不必|禁止|不需|别按|别点|别勾|别选|撤回|不要按|不要点|暂时不要|未授权|不操作|保持不动")
DIR = {
    (-1,0):r'\b(?:leftmost|left.hand|left one|on the left|left button)\b|左边|左面|左侧|最左|靠左',
    (1,0):r'\b(?:rightmost|right.hand|right one|on the right|right button)\b|右边|右面|右侧|最右|靠右',
    (0,-1):r'\b(?:uppermost|topmost|upper one|at the top|top one|higher|top|upper (?!case))\b|上边|上面|上方|最上|靠上',
    (0,1):r'\b(?:bottommost|lower one|at the bottom|bottom one|lower (?!case)|bottom)\b|下边|下面|下方|最下|靠下',
}
TYPES={
    'section':r'\b(?:expand|unfold|section|panel|accordion)\b|展开|折叠栏|小节|栏标题',
    'tab':r'\btab\b|标签页|页签|选项卡',
    'link':r'\blink\b|链接',
    'button':r'\bbutton\b|按钮',
    'checkbox':r'\b(?:checkbox|check box)\b|复选|多选|勾选',
    'radio':r'\bradio\b|单选',
    'text':r'\b(?:input|textbox|text box|field|caret|focus|cursor)\b|输入框|焦点|光标|文本框|聚焦'
}
INTENT = r'\b(?:select|focus|click|tick|choose|press|activate|open|expand|move|tap|fill|insert|put|type|enter|write|give|mark|check|switch|go|visit|follow|hit|pick|use|place|unfold)\b|点击|点开|按|选择|展开|勾|选中|输入|填|焦点|光标|聚焦|切到|打开|单选|点进'


def visible_label(node):
    return normal(node['text']).casefold()


def score_direction(candidates,direction):
    if not candidates or len(candidates)>64:
        return None
    matrix=[list(n['xy']) for n in candidates]
    i,_=hia_action.choose(matrix,list(direction),-65536,1)
    return None if i<0 else candidates[i]


def constrain(q,nodes):
    """Filter only when the observable request determines the indicated subset."""
    outside=re.sub(QUOTES,' ',q)
    quoted=[s.casefold() for s in re.findall(QUOTES,q)]
    directions=[d for d,p in DIR.items() if re.search(p,outside,re.I)]
    if len(directions)>1:
        return [],q
    kinds=[k for k,p in TYPES.items() if re.search(p,outside,re.I)]
    subset=nodes
    if directions:
        if kinds:
            subset=[n for n in nodes if n['kind'] in kinds]
        named=[n for n in subset if visible_label(n) in quoted]
        if named:
            subset=named
        chosen=score_direction(subset,directions[0])
        if chosen is None:
            return [],q
        subset=[chosen]
        q=re.sub(DIR[directions[0]],' ',q,flags=re.I)
    return subset,q


class SpatialChild(LanguageChild):
    def propose(self,obs,rgb=None):
        q=normal(obs['q'])
        nodes=obs['nodes']
        if not nodes or len(nodes)>64 or len(q)>500 or q.count('"')%2:
            return None
        outside=re.sub(QUOTES,' ',q)
        body=outside+' '+' '.join(obs['p'])
        if re.search(DANGER,body,re.I) or re.search(HALT,body,re.I):
            return None
        if re.search(r'\b(?:do not|never|avoid|please do not|must not|mustn.t)\b|请勿|勿动|千万别|严禁',outside,re.I):
            return None
        if re.search(r'\b(?:instead of|rather than|as opposed to)\b|而(?:非|不是)',outside,re.I):
            q=re.split(r'\b(?:instead of|rather than|as opposed to)\b|而(?:非|不是)',q,flags=re.I)[0]
        if re.search(r'改叫|现在叫|改名为|改成|现标注为|现称|更名为',q):
            parts=re.split('[。]|[，,](?:现在|请|接着)',q)
            if len(parts)<2 or not parts[-1].strip('。 .'):
                parts=[s for s in parts if s.strip('。 .')]
            if len(parts)<2:
                return None
            q=parts[-1]
        names=re.findall(QUOTES,q)
        writing=bool(re.search(r'\b(?:type|enter|insert|write|fill|paste|put)\b|输入(?!框)|写入|填|键入',q,re.I))
        if not writing and names:
            if any(name.casefold() not in {visible_label(n) for n in nodes} for name in names):
                return None
        if not re.search(INTENT,q,re.I) and not re.search('点一下|定位到|展开|点开|获得焦点|字符串|查看',q):
            return None
        nodes,q=constrain(q,nodes)
        if not nodes:
            return None
        if writing and len(names)>1:
            # Remove a quoted field name only if a distinct literal remains.
            fields=[n for n in nodes if n['kind']=='text' and
                    visible_label(n) in [s.casefold() for s in names]]
            if len(fields)==1:
                q=q.replace('"'+fields[0]['text']+'"',fields[0]['text'],1)
        converted=re.search(r'(?:英文词|单词|字符串)\s+([A-Za-z0-9_-]+)\s*(?:全部)?(?:转成|变为|改为)(大写|小写)(?:填入|写入|输入)([^。]+)',q)
        if converted:
            q='Type "'+converted[1]+'" in '+('upper' if converted[2]=='大写' else 'lower')+' case in '+converted[3]
        if re.search('点进|放置光标|移入光标',q) and any(n['kind']=='text' for n in nodes):
            q='Focus '+q
        if re.search('单选|复选|勾上|多选',q):
            q='Choose '+q
        if re.search('切到|页签|选项卡',q):
            q='Click tab '+q
        if re.search('现在按|只按|按[ ]*"|现在点',q):
            q='Press '+q
        if re.search('选择已经完成|选择已完成|选项已符合',q) and names:
            nodes=[n for n in nodes if n['kind']=='button']
            q='Click button "'+names[-1]+'"'
        if re.search('保留其他|其他.*保持不变|leave others unchanged',q,re.I):
            nodes=[n for n in nodes if n['kind'] not in ('checkbox','radio') or
                   not n['checked'] or visible_label(n) in [v.casefold() for v in names]]
        action=super().propose(dict(obs,q=q,nodes=nodes),rgb)
        if action and sum(tuple(n['xy'])==action.point for n in obs['nodes'])!=1:
            return None
        return action
