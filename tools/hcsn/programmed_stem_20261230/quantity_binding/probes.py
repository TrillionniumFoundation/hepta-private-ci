"""Independent small arithmetic for authored perturbations only. Never imported by inference."""
from fractions import Fraction
from random import Random

def build():
    rng=Random(913087)
    rows=[]
    def add(family,lang,text,y):
        rows.append((family,lang,text,None if y is None else str(Fraction(y))))
    for i in range(8):
        a,b=rng.randrange(25,101),rng.randrange(3,21)
        t=rng.randrange(2,9)
        r=rng.randrange(3,18)
        u,v=(("Zara","Vince"),("Lukas","Suki"),("Mika","Ellis"),("Nell","Ivo"))[i%4]
        x,y=(("东站","西站"),("铜组","银组"),("松队","竹队"),("白组","青组"))[i%4]
        for sign,word,zh in [(1,"more","多"),(-1,"fewer","少")]:
            n=2*a+sign*b
            for j in (0,1):
                add("joint","e",f"{u} and {v} have {n} coupons in total. {u} has {b} {word} coupons than {v}. How many coupons does {(u,v)[j]} have?",(a+sign*b,a)[j])
                add("joint","z",f"{x}和{y}合计有{n}把钥匙。{x}比{y}{zh}{b}把。{(x,y)[j]}有几把钥匙？",(a+sign*b,a)[j])
                add("relative","e",f"{u} has {a} coupons. {v} has {b} {word} coupons than {u}. How many coupons does {(u,v)[j]} have?",(a,a+sign*b)[j])
                add("relative","z",f"{x}有{a}把钥匙。{y}比{x}{zh}{b}把。{(x,y)[j]}有几把钥匙？",(a,a+sign*b)[j])
        for err in (0,1):
            family="contradiction" if err else "agreement"
            add(family,"e",f"A jug contained {a} ml. After {b} ml was removed, a report gives {a-b+err} ml as the final volume. How much remains in ml?",None if err else a-b)
            add(family,"z",f"大厅原有{a}张椅子，移走{b}张。清点时写着还剩{a-b+err}张。还剩多少张椅子？",None if err else a-b)
            add(family,"e",f"A light stayed on for {t} minutes. The report states it was on for {60*t+err} seconds. How many seconds was the light on?",None if err else 60*t)
            add(family,"z",f"电机每秒生产{t}件，运行{a}秒。记录写着产量共{a*t+err}件。共产多少件？",None if err else a*t)
        add("distribute","e",f"Divide {a*t} liters evenly among {t} tubs. We transfer liquid from {min(t,r)} such full tubs into one vat and add {b} liters. How many liters are in that vat?",a*min(t,r)+b)
        add("distribute","z",f"有{a*t}升冷水，平均分成{t}份。取其中{min(t,r)}份，另加{b}毫升水。总共多少毫升？",1000*a*min(t,r)+b)
        add("rate","e",f"One motor turns {a*t} times in {t} hours. A second motor turns {b} more times per hour than the first. What is the combined number of turns per hour?",2*a+b)
        add("rate","z",f"第一台设备{t}小时装配{a*t}件。第二台每小时比第一台少装{b}件。两台同时工作{r}小时共装多少件？",(2*a-b)*r)
        add("percentage","e",f"A tank holds {a} liters. Its contents increased by {b}%. Later {r} liters were removed. How many liters remain?",Fraction(a*(100+b),100)-r)
        add("percentage","z",f"线材原长{a}米，增加{b}%，再剪去{r}厘米。还剩多少厘米？",a*(100+b)-r)
        add("storage","e",f"A drive of {a} GB has {b} GB in use. Another {r} MB are added. How many free MB remain?",1000*(a-b)-r)
        add("storage","z",f"装置内还有{a} GB 空闲容量，写入{b} GB 后又删除{r} MB。现在可用多少 MB？",1000*(a-b)+r)
        add("attribution","e",f"{u} owns {a} tokens and {v} owns {b} tokens. How many tokens belong to {v}?",b)
        add("attribution","z",f"{x}有{a}本画册，{y}有{b}本画册。{y}单独有几本画册？",b)
        add("missing","e",f"Two workers share {a} credits in an unknown ratio. One has {b} credits in an unrelated wallet. How many of the shared credits did the other get?",None)
        add("missing","z",f"{x}原有{a}件。{y}拿走了一些，又送来{b}件。{x}现在还剩多少件？",None)
        add("mix","e",f"A barrel contains {a} liters of syrup and {b} grams of powder. How much does it hold in liters in total?",None)
        add("mix","z",f"将{a}克粉末加入{b}毫升液体，体积一共为多少毫升？",None)
    rows=list(dict.fromkeys(rows))
    assert len({q for _,_,q,_ in rows})==len(rows)
    return rows
