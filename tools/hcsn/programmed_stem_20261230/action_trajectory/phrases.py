"""Controlled Mandarin paraphrases. No demonstration labels, action instruction or user data."""
from event import *
PAGES={"settings":"设置","preferences":"偏好设置","profile":"个人资料","menu":"菜单","details":"详情",
       "history":"历史记录","help":"帮助","about":"关于","favorites":"收藏夹","library":"资料库",
       "home":"首页","calendar":"日历","language":"语言","timer":"计时器","stopwatch":"秒表",
       "alarm":"闹钟","weather":"天气","reminders":"提醒列表","notes":"笔记"}
REVERSE={v:k for k,v in PAGES.items()}
APP=r"(?:the )?([a-z][a-z0-9]*(?: [a-z][a-z0-9]*){0,4}) (?:app|application)"
OPEN=r"(?:open|launch|access|start|go to|navigate to)"
NAVIGATE=r"(?:view|open|see|show|visit|go to|navigate to|access|check)"
PAGE=r"(?:the )?("+"|".join(PAGES)+r")(?: page| tab| section)?"
PATTERNS=(OPEN+" "+APP,OPEN+" "+APP+r" and (?:then )?"+NAVIGATE+" "+PAGE,
          NAVIGATE+" "+PAGE+r" (?:in|on|using) "+APP)

def surfaces(english):
    if english.risk or not english.app:return ()
    s=" ".join(english.seq)
    s=s.removeprefix("please ").removesuffix(" please")
    for n,p in enumerate(PATTERNS):
        m=re.fullmatch(p,s)
        if m is None:continue
        name=m[2] if n==2 else m[1]
        if key(tokens(name))!=english.app:return ()
        if n==0:return ("打开《"+name+"》应用。","请帮我把《"+name+"》启动起来。")
        page=PAGES[m[1] if n==2 else m[2]]
        return ("打开《"+name+"》应用，再查看"+page+"。","我想查看"+page+"，请带我进入《"+name+"》。")
    return ()


def recognize(text,narrow=False):
    m=re.search("《([a-z0-9 ]+)》",text)
    blank=goal((),True)
    if m is None or text.count("《")!=1 or text.count("》")!=1:return blank
    if narrow and not text.startswith("打开"):return blank
    if not any(t in text for t in ("打开","启动","进入")):return blank
    obj=[k for k in REVERSE if k in text]
    if len(obj)>1:obj=[x for x in obj if not any(x!=y and x in y for y in obj)]
    if len(obj)>1:return blank
    terms=("open",*tokens(m[1]),"app")
    if obj:terms+=("and","view",REVERSE[obj[0]])
    return goal(terms,False)
