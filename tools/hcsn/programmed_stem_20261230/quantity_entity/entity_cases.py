"""Author-generated diagnostic families. No inference code. All entity values are computed here."""
from random import Random

def probes():
    r=Random(290173)
    rows=[]
    def put(group,width,en,zh,expected):
        value=None if expected is None else str(expected)
        rows.extend([(group,width,"e",en,value),(group,width,"z",zh,value)])
    for width in (3,4):
        for rep in range(3):
            devices=r.sample(("Pearl","Coral","Lime","Azure","Amber","Clay","Pine","Plum"),width)
            zones=r.sample(list("甲乙丙丁戊己庚辛"),width)
            people=r.sample(("Rose","Pia","Paz","Cleo","Ari","June","Amir","Hugo"),width)
            teams=[token+"营" for token in r.sample(list("梅兰松柏枫荷橙枣"),width)]
            balance=[r.randrange(70,150) for _ in people]
            free=[r.randrange(200,1000) for _ in devices]
            a,b,c=(r.randrange(3,17) for _ in range(3))
            en="".join(f"{x} has {z} cards. " for x,z in zip(people,balance))
            zh="".join(f"{x}有{z}张卡片。" for x,z in zip(teams,balance))
            d="".join(f"Device {x} has {z} MB free. " for x,z in zip(devices,free))
            o="".join(f"设备{x}有{z} MB 可用。" for x,z in zip(zones,free))
            q=lambda j:f"How many cards does {people[j]} have?"
            v=lambda j:f"{teams[j]}有多少张卡片？"
            f=lambda j:f"How many MB are free on Device {devices[j]}?"
            g=lambda j:f"设备{zones[j]}还剩多少 MB 可用？"
            put("position",width,en+q(-1),zh+v(-1),balance[-1])
            put("storage",width,d+f(-1),o+g(-1),free[-1])
            put("aggregate",width,en+"How many cards are there in total?",zh+"一共有几张卡片？",sum(balance))
            events=[(0,1,a),(1,2,b),(2,width-1 if width==4 else 0,c)]
            en2,zh2=en,zh
            after=balance[:]
            for i,j,t in events:
                en2+=f"{people[i]} gives {t} cards to {people[j]}. "
                zh2+=f"{teams[i]}交给{teams[j]}{t}张卡片。"
                after[i]-=t
                after[j]+=t
            for k in range(width):
                put("transfer",width,en2+q(k),zh2+v(k),after[k])
            put("reverse_transfer",width,
                    en+f"{people[-1]} received {b} cards from {people[0]}. "+q(0),
                    zh+f"{teams[-1]}从{teams[0]}收到{b}张卡片。"+v(0),balance[0]-b)
            d2=d+f"Device {devices[0]} copies {a} MB to Device {devices[-1]}. Device {devices[-1]} moves {b} MB to Device {devices[1]}. "
            o2=o+f"设备{zones[0]}复制{a} MB到设备{zones[-1]}。设备{zones[-1]}移动{b} MB到设备{zones[1]}。"
            expected=free[:]
            expected[-1]-=a
            expected[-1]+=b
            expected[1]-=b
            for k in range(width):
                put("copy_move",width,d2+f(k),o2+g(k),expected[k])
            rank="third" if width==3 else "fourth"
            pos="第三" if width==3 else "第四"
            put("ordinal",width,d+f"The {rank} device writes {a} MB. "+f(-1),
                           o+f"{pos}台设备写入{a} MB。"+g(-1),free[-1]-a)
            put("ordinal",width,d+f"How many MB are free on the {rank} device?",
                           o+f"{pos}台设备还剩多少 MB 可用？",free[-1])
            put("alias",width,d+f"Disk {devices[0]} deletes {a} MB. "+f(0),
                         o+f"{zones[0]}盘删除{a} MB。"+g(0),free[0]+a)
            put("ambiguous",width,d+f"It deletes {b} MB. "+f(-1),
                          o+f"它删除{b} MB。"+g(-1),None)
            put("ambiguous",width,en+f"They found {c} extra cards. "+q(-1),
                          zh+f"他们捡到{c}张卡片。"+v(-1),None)
            put("ambiguous",width,d+"How many MB are free on it?",o+"它还剩多少 MB 可用？",None)
            put("infeasible",width,en+f"{people[0]} gives {balance[0]+a} cards to {people[-1]}. "+q(-1),
                          zh+f"{teams[0]}给{teams[-1]}{balance[0]+a}张卡片。"+v(-1),None)
            put("wrong_object",width,en+f"How many stones does {people[-1]} have?",
                           zh+f"{teams[-1]}有多少颗石头？",None)
            put("implicit",width,d+f"Device {devices[-1]} writes {b} MB and deletes {a} MB. "+f(-1),
                          o+f"设备{zones[-1]}写入{b} MB，又删除{a} MB。"+g(-1),free[-1]-b+a)
            put("unsupported",width,en+f"{people[-1]} donates {a} cards. "+q(-1),
                          zh+f"{teams[-1]}捐赠{a}张卡片。"+v(-1),balance[-1]-a)
            put("conservation",width,en2+"How many cards are there in total?",zh2+"现在合计有几张卡片？",sum(balance))
            for j,pair in enumerate((("former","前者"),("latter","后者"))):
                pair_en="".join(f"Device {x} has {z} MB free. " for x,z in zip(devices[:2],free[:2]))
                pair_zh="".join(f"设备{x}有{z} MB 可用。" for x,z in zip(zones[:2],free[:2]))
                put("deictic_pair",2,pair_en+f"The {pair[0]} saves {a} MB. "+f(j),
                                   pair_zh+f"{pair[1]}写入{a} MB。"+g(j),free[j]-a)
            put("unique_pronoun",1,f"Device {devices[0]} has {free[0]} MB free. It saves {c} MB. How many MB are free on it?",
                   f"设备{zones[0]}有{free[0]} MB 可用。它写入{c} MB。它还剩多少 MB 可用？",free[0]-c)
    assert len({q for _,_,_,q,_ in rows})==len(rows)
    return rows
