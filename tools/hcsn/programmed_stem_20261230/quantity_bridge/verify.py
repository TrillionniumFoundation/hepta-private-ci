"""Deterministic synthetic checks. No external questions, options or gold fields."""
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import hashlib,json,sys,itertools
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from quantity_bridge import image,Cell,mute,SIZE
from quantity_bridge.routes import RULES,OPS,FEATURES,STEP,Router
from quantity_symbolic.field import image as field
from quantity_symbolic.exact import Outside,need

def examples():
    yield "progression","等差數列第2項為8、第5項為20，求第9項為何？",36
    yield "progression","一等比数列首项为3，公比为2，求前四项和？",45
    yield "triplet","若 a，4，8 构成等比数列，求这三项之和。",14
    yield "coefficient_sum","求多项式 (x+4)^3 展开式中所有系数之和。",125
    yield "factor","把多项式 2x²+5x+2 分解因式为 (x+a)(bx+c)，其中 a,b,c 为整数，则 a+b+c 的值是？",5
    yield "square","方程 x²-8x+12=0 配方化为 (x-a)^2=b，则 a+b 是多少？",8
    yield "critical","抛物线 y=x^2+4x+10 的顶点是 (a,b)，求 a-b 的值。",-8
    yield "critical","二次函数 f(x)=x^2+ax+16 顶点为 (3,b)，求最小值。",7
    yield "critical","二次函数 f(x)=(n^2-16)x^2+7 开口向下，整数 n 有几个？",7
    yield "residue","多项式 f(x)=x^3+4 除以 x-2 的余式是多少？",12
    yield "residue","多项式除以x^2-4余式为x+7，除以x+2的余式为何？",5
    yield "residue","若 f(x)+x 除以 x-7 的余式为13，则 f(7) 为何？",6
    yield "residue","若 x^3+ax+b 除以 x^2-1 的余式为2x+1，则 a+b 为何？",2
    yield "function_pair","若 f(x)+g(x)=5x 且 f(x)-g(x)=x，求 f(3)+g(2) 的值。",13
    yield "derivative","函数 g(x)=4f(x)-3x^2+2，且 f'(3)=2，求 g'(3)=？",-10
    yield "circle","圆 x^2+y^2+2x-4y=20 的直径为多少？",10
    yield "graph","函数 y=ax+4 的图形过点 (-2,10)，求 a 的值。",-3
    yield "slope","求直线 4x+2y=10 的斜率与 y 轴截距之和。",3
    yield "parallel","过点 (0,1),(3,a) 的直线与 y=2x+9 平行，则 a 为何？",7
    yield "lines","直线 x+2y=7 与 2x-y=4 交于点 (a,b)，求 a+b。",5
    yield "line_distance","若两直线 3x+4y=c 与 3x+4y=0 的距离为2，且 c>0，则 c 为何？",10
    yield "ratio","已知 a:b=4:7 且 a+b=33，求 b-a 的值。",9
    yield "constant","求 ｜3-7｜+16÷4 的值。",8
    yield "unknown","已知 3k-4=17，则 k 为何？",7
    yield "lattice","满足 -4≤x<8 的正整数 x 有几个？",7
    for n in range(1,12):
        for d in [-6,-3,0,2,8]:
            yield "progression",f"等差数列首项为{n}，公差为{d}，求前{n+7}项之和。",sum(n+i*d for i in range(n+7))
            yield "lattice",f"满足 |2x+({d})|<{n} 的整数 x 有几个？",sum(abs(2*x+d)<n for x in range(-30,31))
            yield "lattice",f"不等式 x²+({d})x≤{n} 的整数解共有几个？",sum(x*x+d*x<=n for x in range(-30,31))
            if d!=n:
                yield "quadratic_roots",f"方程 (x-{n})(x-({d}))=0 的两根为 a,b 且 a>b，则 a-b 为多少？",abs(n-d)
        for p,q in [(2,-3),(-1,-1),(-7,4),(2,3)]:
            for ty,fn,key in [("最大",max,"linear_max"),("最小",min,"linear_min")]:
                domain=[p*x+q*y+3 for x in range(n+1) for y in range(n+1-x)]
                yield key,f"已知 x≥0，y≥0，x+y≤{n}，求 f(x,y)=({p})x+({q})y+3 的{ty}值。",fn(domain)


BAD=["若整数 x>3，共有几个整数 x？","不等式 x^2>9 的整数解共有几个？",
     "同时满足 x≥0 且 x≤4 的整数有几个？","|x|≤99999的整数共有几个？",
     "不等式 x/x≤4 的整数解共有几个？","若 x≥0，y≥0，求 f(x,y)=x+y 的最大值。",
     "若 x>0，y>0，x+y<4，求 f(x,y)=x+y 的最大值。",
     "若 x≥8，x≤2，y≥1，求 f(x,y)=x+y 的最小值。",
     "整数 x≥0，y≥0，x+y≤4，求 f(x,y)=x+y 的最大值。",
     "若方程 x²-9=0 的两根为 a,b，求 a-b 的值。",
     "若方程 x²+9=0 的两根为 a,b，求 a+b 的值。",
     "若方程 x²-7=0 的两根为 a,b，求 a+b 的值。",
     "等差数列第4项为5，求第8项。","等差数列首项为3，公差为1，求第8000项。",
     "求 8/0 的值。","多项式除以x^2-4余式为x+7，除以x+3的余式为何？",
     "圆 x^2+y^2+8=0 的直径为多少？","计算 5+4，另有7个数，求平均。","求 5 4+7 的值。",
     "若函数 y=ax+3 过点 (0,3)，求 a 的值。","若两点 (2,3),(2,7) 的直线与 y=ax+2 平行，则 a 为何？",
     "请问 x23 的含义？","无关 3+2","求 3+2 的近似值。","求 4+5 的值？另求 2+2 的值？",
     "随机选出数列中的元素。","若 k^2=9，则 k 为何？","6/(3-3)","",None]

def tests():
    payload=image()
    bits=field()
    model=Cell(bits,payload)
    direct=Cell(None,None)
    zero=Cell(bits,bytes(SIZE))
    totals=Counter()
    covered=set()
    for n,(op,s,num) in enumerate(examples()):
        row=model.trace(s)
        need(row==direct.trace(s) and zero.answer(s) is None,"binary")
        need(row[0]==str(F(num)) and op in row[2],str((n,op,row)))
        totals[op]+=1
        if op not in covered:
            edited=payload
            log=[]
            for i,rule in enumerate(RULES):
                if rule[0]==op:
                    log.append((i,edited[STEP*(i+1)-1]))
                    edited=mute(edited,i)
            need(Cell(bits,edited).answer(s) is None,"mute")
            restored=bytearray(edited)
            for i,opcode in reversed(log):restored[STEP*(i+1)-1]=opcode
            need(bytes(restored)==payload,"restore")
            covered.add(op)
    need(set(OPS)==covered,"coverage")
    for i,s in enumerate(BAD):
        x=model.trace(s)
        need(x==direct.trace(s) and x[0] is None,"negative "+str((i,x)))
    r,d=Router(payload),Router(None)
    probes=0
    for i,(op,required,forbidden) in enumerate(RULES):
        base=set(required.split())
        for tag in ("",)+FEATURES:
            v=base.symmetric_difference({tag}) if tag else base
            need(r.activate(v)==d.activate(v))
            z=Router(mute(payload,i))
            need(set(r.activate(v))-set(z.activate(v))<={op})
            need(set(z.activate(v))<=set(r.activate(v)))
            probes+=1
    for bad in (payload[:-1],payload+bytes(1),b"\xff"*len(payload)):
        try:Router(bad)
        except Outside:continue
        raise ValueError("validation")
    ambiguity="多项式 f(x)=x2+7 除以 x-5 的余式是多少？"
    explicit=Cell(bits,payload,"explicit")
    need(model.answer(ambiguity)=="32" and explicit.answer(ambiguity) is None)
    need(model.answer(ambiguity.replace("x2","x*2"))=="17")
    return dict(positive=sum(totals.values()),negative=len(BAD),examples_by_op=totals,
                exercised_opcodes=len(covered),single_bit_feature_neighborhoods=probes,
                invalid_pages=3,collapsed_notation_counterexample=True,bytes=SIZE,
                page=hashlib.sha256(payload).hexdigest(),field=hashlib.sha256(bits).hexdigest())


if __name__=="__main__":
    print(json.dumps(tests(),indent=2,sort_keys=True))
