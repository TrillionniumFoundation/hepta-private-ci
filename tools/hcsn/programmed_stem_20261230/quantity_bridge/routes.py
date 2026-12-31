"""Typed operation dispatch via fixed linear threshold units over surface evidence."""
import re,unicodedata
from quantity_external.rules import convert
from quantity_symbolic.exact import need,Outside

MAP=str.maketrans({"餘":"余","拋":"抛","圓":"圆","頂":"顶","離":"离","與":"与","則":"则",
 "幾":"几","軸":"轴","滿":"满","關":"关","過":"过","傾":"倾","為":"为","從":"从","見":"见",
 "極":"极","數":"数","兩":"两","橫":"横","縱":"纵","函":"函","項":"项","儲":"储",
 "點":"点","達":"达","減":"减","時":"时","線":"线","計":"计","裡":"里","真":"真",
 "於":"于","進":"进","並":"并","劃":"划","解":"解","標":"标","負":"负","斷":"断",
 "−":"-","–":"-","×":"*","÷":"/","≦":"≤","≧":"≥","。":",",";":",","、":","})
SUP="⁰¹²³⁴⁵⁶⁷⁸⁹"


def normalize(s):
    need(type(s) is str and 1<=len(s)<=1400,"length")
    s=re.sub("[⁰¹²³⁴⁵⁶⁷⁸⁹]+",lambda m:"^"+"".join(str(SUP.index(v)) for v in m[0]),s)
    t=unicodedata.normalize("NFKC",s)
    t=convert(t).translate(MAP)
    need(not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffd]",t),"control")
    need(t.count("?")<=1 and t.count("$")%2==0,"markers")
    need(not re.search(r"[0-9]\s+[0-9]",t),"juxtaposed")
    t=re.sub(r"^\s*\(\s*\d+\s*分\s*\)","",t)
    t=re.sub(r"\\(?:left|right|quad|qquad|[,! ])","",t)
    t=re.sub(r"\\(?:mathrm|mathbf)\{([a-zA-Z]+)\}",r"\1",t)
    t=re.sub(r"\\(?:cdot|times)","*",t)
    t=re.sub(r"\\(?:leqslant|leq|le)\b","≤",t)
    t=re.sub(r"\\(?:geqslant|geq|ge)\b","≥",t)
    t=re.sub(r"\\(?:dfrac|tfrac)",r"\\frac",t)
    t=re.sub(r"[\s$]","",t)
    need(not re.search(r"不成立|不正确|选项|不满足|百分之|近似|下列|如图|如表|未提供|无法|以上皆|纠正|假设不|无关",t),"unsupported")
    need(t.count("(")==t.count(")") and t.count("{")==t.count("}"),"brackets")
    return t.rstrip("?,。._")


CUES={
 "series":"数列|公差|公比|级数","arithmetic":"等差","geometric":"等比","ordinal":"第|前",
 "equation":"方程|等式","equality":"=","inequality":"[≤≥<>]","int":"整数","max":"最大|最高",
 "min":"最小|最低","abs":r"\|","poly":"多项式|二次式|三次式","factor":"因式|分解",
 "remainder":"余式|余数","divide":"除以|除式","expand":"展开","coeff":"系数",
 "sum":"之和|的和|和为|系数和","root":"根|解为|两解","slope":"斜率","intercept":"截距",
 "point":"点|经过|通过","line":"直线","center":"圆心","diameter":"直径","radius":"半径",
 "circle":"圆","distance":"距离","parallel":"平行","touch":"相切|切线","vertex":"顶点",
 "parabola":"抛物线|二次函数","derivative":"导数|导函数|微分|[fg]'",
 "ordered":"[ab][><][ab]","ratio":r":","ask":"之值|的值|求|多少|为何|为何值|几|为|等于|计算|值是",
 "close":"某数|某个|某一","coord":r"\([^()一-龥]*,[^()一-龥]*\)",
 "plus":"[+]","minus":"[-]","product":"[*]","barrier":"概率|机会|随机|选出|不同排|分配|扑克牌|骰子",
 "log":"log|ln|sin|cos|tan|指数函数","x":"x","y":"y","unknown":r"[abckmn]",
 "square":"平方|二次","number":"[0-9]","function":"[fgh]\\(x\\)|函数","count":"个|多少|几|数量|数目",
 "area":"面积|体积","words":"[一-龥]","axis":"象限|横轴|纵轴","half":"中点|中垂",
 "strict":"[<>]","finite":"正整数|自然数","norm":"√|sqrt","square_complete":"配方|化为",
 "order":"递增|递减|至少|至多","different":"不相同|不相等","mean":"平均","noise":"另有|无关|估计|大约",
}

RULES=[
 ("progression","series ordinal","max min area"),("triplet","series","ordinal max min area"),
 ("lattice","int inequality x","log y series ordered"),("linear_max","x y inequality max","norm circle"),
 ("linear_min","x y inequality min","norm circle"),("quadratic_roots","equation root x equality","log series"),
 ("square","equation x equality square_complete","log root"),("critical","function x equality max","y inequality"),
 ("critical","function x equality min","y inequality"),("critical","vertex x equality","line circle"),("critical","function x equality int","line circle log"),
 ("coefficient_sum","expand coeff sum x","root"),("factor","factor x poly","root divide"),
 ("residue","remainder x divide","log"),
 ("derivative","derivative equality","line circle"),("slope","line slope intercept equality","touch circle"),("parallel","line parallel coord equality","circle"),
 ("circle","circle equality","line area distance"),("lines","line point coord equality","circle parallel distance"),
 ("line_distance","line distance equality","circle coord"),
 ("graph","function equality point coord","vertex root line circle parabola"),
 ("graph","point coord equality x y","line vertex root circle parabola"),
 ("ratio","ratio equality","circle line"),("function_pair","function equality x","log line vertex root remainder derivative"),
 ("constant","number ask","x y unknown equality inequality circle line series"),
 ("constant","number","words x y unknown equality inequality"),("unknown","equality ask unknown","x y circle line log root norm"),
]
FEATURES=tuple(CUES)
OPS=tuple(dict.fromkeys(row[0] for row in RULES))
STEP=2*((len(FEATURES)+7)//8)+2
SIZE=STEP*len(RULES)
assert SIZE*8<=15384 and len(OPS)<255
def encode(keys):
    return sum(1<<FEATURES.index(k) for k in set(keys))


def image():
    raw=bytearray()
    for op,positive,negative in RULES:
        yes=encode(positive.split())
        no=encode(negative.split()+["barrier","log","noise"])
        need(not yes&no)
        for v in (yes,no):raw.extend(v.to_bytes((STEP-2)//2,"little"))
        raw+=bytes((yes.bit_count(),OPS.index(op)+1))
    return bytes(raw)


class Router:
    def __init__(self,bits):
        self.binary=bits is not None
        if self.binary:
            need(type(bits) is bytes and len(bits)==SIZE,"size")
            self.rows=[]
            w=(STEP-2)//2
            for i in range(0,len(bits),STEP):
                a,b=[int.from_bytes(bits[j:j+w],"little") for j in (i,i+w)]
                t,k=bits[i+2*w:i+STEP]
                need(not a&b and k<=len(OPS) and not (a|b)>>len(FEATURES) and t<=len(FEATURES),"row")
                self.rows.append((a,b,t,k))
    def candidates(self,s):
        return self.activate({key for key,pattern in CUES.items() if re.search(pattern,s)})
    def activate(self,tags):
        if not self.binary:
            return tuple(dict.fromkeys(op for op,w,v in RULES if set(w.split())<=tags
                  and not set(v.split()+["barrier","log","noise"])&tags))
        x=encode(tags)
        return tuple(dict.fromkeys(OPS[k-1] for u,v,t,k in self.rows
                     if k and (u&x).bit_count()-(v&x).bit_count()>=t))

def mute(payload,index):
    """Disable one opcode cut. No other row or field is rewritten."""
    Router(payload)
    need(type(payload) is bytes and type(index) is int and 0<=index<len(RULES),"index")
    n=(index+1)*STEP-1
    return payload[:n]+bytes(1)+payload[n+1:]
