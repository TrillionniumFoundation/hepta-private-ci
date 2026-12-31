"""Synthetic development probes. Fixed before the challenge seed is derived."""
import sys,json
from pathlib import Path
from copy import deepcopy
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from quantity_math import Machine,image,SIZE,edit,verify
from quantity_math.field import need,OFFSET,ROUTE,TAGS
from quantity_math.physical import sha

cases=[("-3^2+2^3^2",503),("4/2+3",5),(r"计算 $$ (\frac{11}{5}+\sqrt{4})\times3$$=$$\uline{}$$","63/5"),
("计算(5-2)!+|12-15|",9),("2(7+3)-5^2",-5),("2^-3","1/8"),("若 x+5=13，则 x+1 的值为？",9),
("方程 9x+3=12 的解是？",1),("若a+b=7,ab=6,则a^2+b^2的值为",37),
("已知 x^2=4,求 x",None),("已知 x^2=4,求 x^2",4),("已知 x^2=4,求 1/(x-2)",None),
("已知 x^2=4,求 (x-2)/(x-2)",None),("已知 x/x=1，求 x/x",1),
("已知函数 f(x)=3x^2+2,求f(3)+f(-1)",34),
("方程x²-3x+2=0的两根为a,b，求a²+b²",5),
("计算 99 除以 7 的余数",1),("等差数列 1+3+5+…+15 之和",64),("已知 □+4=20，求□",None),
("若 3×(□-1)=36，则方框中的数是多少",None),("□+4=20",16),(r"\frac{1}{2}+\frac{1}{3}","5/6"),
(r"\sqrt[3]{-27}+4",1),("x^2+1=0",None),("若x=2,y=3,则(x+y)^2",25),("2x+y=5，x-y=1，求x",2),("若x^2=9，x是正数，则x",None),("设正整数x满足x^2=9，求x",3),("若 x+y+z=7，求x+y+z",7),("1+6/3*2",5)]

cases.extend([
 ("+4-3",1),
 ("已知x为正数，x=1，y^2=4，求y",None),
 ("已知x,y均为正数，x=1，y^2=4，求y",2),
 (r"计算 \leftarrow{2}+3",None),
 (r"已知 |x-5|+\sqrt{y+1}=0，求xy",-5),
 ("若 (x-1)^2+(y+3)^2=0，求x-y",4),
 ("若a,b是方程x^2+3x-4=0的两个根，求a^2+b^2",17),
 (r"已知 x=2+\sqrt{3},求 x+1/x",4),
 (r"\sqrt{8}-2\sqrt{2}",0),
 (r"\sqrt{2}+3",None),
 (r"已知x=3,y=5,求 |x-y|",2),
 (r"\sqrt{8}/\sqrt{2}",2),
 (r"|\sqrt{2}-2|+\sqrt{2}",2),
 (r"\sqrt{9}^2+100%",10),
 (r"\frac{3}{0}",None),
 (r"\sqrt{-1}+\sqrt{-1}",None),
 ("已知 x/y=2, y=0, 求 x",None),
 ("已知 x/x=1，x=0，求 x",None),
 ("已知 x^2=4, 求1/(1/(x-2))",None),
 ("已知 x^2=4, 求1/(x-2)^0",None),
 ("已知 x^2=4, 求 x^0",1),
 ("已知 x^2=2, 求 x^4",4),
 ("若 x^2=0, 求x^0",None),
 ("若 x^2=2, 求 x",None),
 ("若 x-1=0, x=2, 求 x+1",None),
 ("若 x+y=7, 求 x-y",None),
 ("若 x+y=7, 求 x+y",7),
 ("若 x+y=7, x-y=3, 求 1/(x-5)",None),
 ("已知 x^2=9, x=3，求 x",3),
 ("设有理数x满足x^2=2，求x^2",None),
 ("设正整数x满足2x=5，求x",None),
 ("1/2x",None),("1 2+3",None),("9/0+2",None),
 ("1+2+3+…+10",None),("等差数列1+2+4+…+11之和",None),
 ("9/(5-5)",None),("0^0",None),("0!+3",4),
 ("0^-1",None),("计算 120!",None),("2^5000",None),
 ("2^3^2",512),("(-2)^2",4),("-2^2",-4),
 ("计算8-4-2",2),("计算8/4/2",1),
 ("求|(-4)^3|",64),("请问0.5+2.5×4", "21/2"),
 ("求 3+4 元的两倍",None),("计算9，另有两个要求",None),
 ("计算13除以0的余数",None),("求根号2近似值",None),
 ("计算 3+4 然后变号",None),("3+4?",7),
 ("计算取整 5/3",None),("45.5%", "91/200"),
 (r"\sqrt[3]{-8}^2",4),("2*(3+4",None),
 (r"\unknown{2}+5",None),("给出面积 7*2",None)
])

def disable(raw,keep=()):
    vals=bytearray(raw)
    for i,name in enumerate(TAGS):
        if name not in keep:vals[OFFSET+ROUTE.size*(i+1)-1]=0
    return bytes(vals)

def probes():
    raw=image()
    m=Machine(raw)
    base=Machine(None)
    zero=Machine(disable(raw))
    scored=0
    operations=set()
    routes=set()
    for i,(q,y) in enumerate(cases):
        expect=None if y is None else str(y)
        v,reason,proof=m.prove(q)
        need(v==expect and base.answer(q)==expect and zero.answer(q) is None,"case "+str((i,y,v,reason)))
        if v is not None:
            scored+=1
            need(verify(q,proof)==v)
            wrong=deepcopy(proof);wrong["value"]="invalid"
            need(verify(q,wrong) is None)
            routes.add(proof["frame"])
            for row in proof["terms"]:operations.update(row.get("program",[]))
    def wrong(label,source,query,unchecked):
        faulty=Machine(source)
        value=faulty.prove(query,False)[0]
        need(value==unchecked and value!=m.answer(query) and faulty.answer(query) is None,label)
        return label
    changes=[]
    for label,key,offset,b,q,incorrect in [
        ("infix_order","*",1,10,"2+3*4","20"),
        ("operand_sign","-",8,1,"8-3","11"),
        ("power_association","^",2,81,"2^3^2","64"),
        ("unary_minus","neg",2,100,"-3^2","9"),
        ("denominator","%",10,50,"25%","1/2"),
        ("lost_domain","/",4,0,"已知x=0，求1/(1/x)","0")]:
        mutated=edit(raw,key,offset,b)
        changes.append(wrong(label,mutated,q,incorrect))
        need(sum(a!=b for a,b in zip(raw,mutated))==1)
    for bad in (raw+b"x",raw[:-1],b"\xff"*SIZE):
        try:Machine(bad)
        except ValueError:continue
        raise AssertionError("invalid page")
    from quantity_math.field import ORDER
    need(set(ORDER)<=operations and routes==set(TAGS),"unused row")
    return dict(accepted=scored,rejected=len(cases)-scored,rows_touched=len(ORDER),
        route_kinds=len(routes),faults_detected=changes,invalid_pages=3,page=sha(raw),bytes=SIZE)

if __name__=="__main__":
    print(json.dumps(probes(),sort_keys=True,indent=2))
