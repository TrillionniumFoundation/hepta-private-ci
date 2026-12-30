"""Synthetic script tests and a byte-for-byte replay on the two previously seen partitions."""
import argparse
import hashlib
import json
from itertools import product
from pathlib import Path
import sys
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from script_field import model as m
from script_field.parameters import PAIR
from bilingual.evaluate import load as read_seen

POSITIVE=[
 ("請顯示鬧鐘",0),("鬧鐘幾點會響",0),("鬧鐘有無設定",0),("我設定的鬧鐘呢",0),
 ("新增鬧鐘",1),("麻煩幫我設早上八點的鬧鐘",1),("訂鬧鐘",1),("請重設鬧鍾",1),("明早七點叫早",1),
 ("關閉鬧鐘",2),("撤除鬧鍾",2),("刪除這個鬧鈴",2),("終止鬧鐘",2),
 ("查閱行事曆",3),("檢視我的計畫",3),("今天有什麼排程",3),("禮拜三有無會議",3),
 ("請新增一筆會議",4),("建立行事曆事件",4),("變更會議",4),("登記週五的會談",4),
 ("移除行事曆上的會議",5),("刪除預約",5),("砍掉會議",5),
 ("明日氣溫如何",6),("禮拜天需要帶雨具嗎",6),("臺北天候",6),("有驟雨嗎",6),
 ("明天會下雨嗎",6),("颱風明天會來嗎",6),("體感溫度如何",6),("會不會打風",6),
]
NEGATIVE=[
 "開啟冷氣","關掉冷氣","傳送簡訊","檢視收件匣","發出電郵","請勿刪除我的會議",
 "不要取消鬧鐘","取消購物清單","播放電臺","防盜警報","咖啡機","開啟暖氣","關掉燈光","訂餐",
 "最近有哪些推薦活動","請查詢火車時刻表","把計時器設成十分鐘","鬧鐘和會議","閱讀新聞",
 "查閱電子郵件的會議通知","打開鬧鐘和行事曆","歷史上有哪些颶風","明天的臺風表現","鍾愛書畫",
 "請勿砍掉會議","不要變更明天的預約",
]

# The two targets for a marked source character conflict. No training labels are used here.
FORKS=[
    ("畫","計畫","计划","繪畫","绘画"),
    ("乾","乾燥","干燥","乾坤","乾坤"),
    ("覆","回覆","回复","覆蓋","覆盖"),
    ("鍾","鬧鍾","闹钟","鍾先生","鍾先生"),
    ("冷","冷氣","空调","冷氣團","冷气团"),
    ("臺","臺北","台北","臺風","臺风"),
    ("訊","訊息","消息","訊號","讯号"),
    ("檢","檢視","查看","檢查","检查"),
]


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def fork_limit():
    lookup={}
    exact=0
    for c,a,b,d,e in FORKS:
        check(len(a)==len(b) and len(d)==len(e),"length")
        check(a.count(c)==1 and d.count(c)==1 and b[a.index(c)]!=e[d.index(c)],"fork")
        for x,y in zip(d,e,strict=True):
            check(lookup.setdefault(x,y)==y,"witness inconsistent")
        exact+=int(m.convert(a)==b)+int(m.convert(d)==e)
    witness=sum(t.translate(str.maketrans(lookup))==gold for _,a,b,d,e in FORKS
                for t,gold in [(a,b),(d,e)])
    check(witness==len(FORKS) and exact==2*len(FORKS),"optimal character bound")
    return dict(examples=2*len(FORKS),static_optimum=witness,context=exact)


def layouts(t):
    return (t,t.translate(str.maketrans(PAIR)),m.rewrite(t,"fold"),m.rewrite(t,"context"),
            m.rewrite(t,"open"),m.convert(t))


LAYOUTS=("parent","pair_then_parent","selected_fold","context","lexical","full")


def check_offsets(text,target):
    check(len(text)==len(target) and len(text.encode())==len(target.encode()),"length")
    check(len(m.parent.tokens(text))==len(m.parent.tokens(target)),"token count")
    for a,b in zip(text,target,strict=True):
        check(a==b or (0x3400<=ord(a)<=0x9fff and 0x3400<=ord(b)<=0x9fff),"offset")


def dictionary():
    # Generate a deterministic alternate spelling for each Han-only parent lexical address.
    # Include only addresses with at least one replacement and an unambiguous direct round trip.
    w=m.plan()[0]
    inverse={}
    for x,y in sorted(w["map"].items()):
        inverse.setdefault(y,x)
    inverse.update({"历":"曆","台":"颱","周":"週","复":"復","启":"啟"})
    inv=str.maketrans(inverse)
    table=str.maketrans(w["map"])
    fold=str.maketrans(m.parent.load()["convert"])
    pair=str.maketrans(PAIR)
    count={k:dict(text=0,evidence=0) for k in
           ("unchanged","parent","pair_then_parent","full_map_unconditional","full")}
    total=0
    address=set(m.parent.assets()[1])|set(m.parent.assets()[2])
    for key in sorted(address):
        raw="".join(key)
        if not all(0x3400<=ord(a)<=0x9fff for a in raw):
            continue
        alt=raw.translate(inv)
        if alt==raw or alt.translate(table)!=raw:
            continue
        vals=(alt,alt.translate(fold),alt.translate(pair).translate(fold),alt.translate(table),m.convert(alt))
        ref=m.parent.encode(raw)
        for name,v in zip(count,vals,strict=True):
            count[name]["text"]+=int(v==raw)
            if name!="unchanged":
                count[name]["evidence"]+=int(np.array_equal(ref,m.parent.encode(v)))
            else:
                count[name]["evidence"]=None
        total+=1
    return dict(total=total,matched=count)


def generated():
    """Fixed Cartesian combinations. They exercise the rule family, not an independent corpus."""
    entities=[("鬧鐘","鬧鈴","鬧鍾"),("會議","預約","約會","日程","計畫","行事曆","會談","排程")]
    groups=[("查看","顯示","檢視","查閱"),("新增","設定","建立","更動","重設","登記","調整"),
            ("取消","移除","刪除","撤除","終止","砍掉")]
    cases=[]
    for obj,targets in enumerate(entities):
        for op,verbs in enumerate(groups):
            for v,noun in product(verbs,targets):
                cases.append((v+noun,3*obj+op))
                if op>0:
                    cases.append(("請勿"+v+noun,-1))
    for city,noun in product(["臺北","臺中","臺南","北部"],["天氣","天候","氣溫","預報","溫度","降雨","驟雨"]):
        cases.append((city+"明天的"+noun+"如何",6))
    return cases


def evaluate_panel(cases):
    t=[v for v,_ in cases]
    gold=np.array([g for _,g in cases])
    support=gold>=0
    columns=list(zip(*(layouts(v) for v in t),strict=True))
    for a,b in zip(t,columns[-1],strict=True):
        check_offsets(a,b)
    results={}
    for arm in m.ARMS:
        pred=m.predict_batch(t,arm)
        check(np.array_equal(pred,m.parent.predict_batch(columns[-1],arm)),"projection identity")
        check(pred.dtype==np.int8,"prediction dtype")
        outcomes={}
        for name,b in zip(LAYOUTS,columns,strict=True):
            h=pred if name=="full" else m.parent.predict_batch(b,arm)
            outcomes[name]=dict(correct=int(((h==gold)&support).sum()),
                                false_positive=int(((h>=0)&~support).sum()),
                                rejected=int(((h<0)&support).sum()),
                                fixed_by_full=int(((h!=gold)&(pred==gold)).sum()),
                                harmed_by_full=int(((h==gold)&(pred!=gold)).sum()))
        results[arm]=outcomes
    return dict(n=len(t),positive=int(support.sum()),negative=int((~support).sum()),arms=results)


def trace(x):
    core=m.parent.ExactStream()
    y=np.zeros((len(x),406),dtype=np.float64)
    for i in range(0,len(x),16):
        core._run(np.ascontiguousarray(x[i:i+16]),y[i:i+16].ctypes.data)
    # The trace branch skips the terminal projection. Run the public projection separately.
    projection=m.parent.ExactStream().feed_scores(x)
    check(projection.calls==core.calls,"separate native counts")
    return y,projection.scores(),core.calls


def preserved(rows):
    data=[t for _,t,_ in rows]
    drift_text=drift_evidence=drift_raw=drift_raw_evidence=total=calls=0
    digest=hashlib.sha256()
    for t in data:
        current=m.convert(t)
        raw=m.rewrite(t,selective=False)
        check_offsets(t,current)
        old=m.parent.encode(t)
        new=m.encode(t)
        drift_text+=int(t!=current)
        drift_raw+=int(t!=raw)
        drift_raw_evidence+=int(not np.array_equal(old,m.parent.encode(raw)))
        drift_evidence+=int(old.tobytes()!=new.tobytes())
        a,b,n=trace(old)
        c,d,k=trace(new)
        check(n==k and a.tobytes()==c.tobytes() and b.tobytes()==d.tobytes(),"HIA trace")
        digest.update(len(t).to_bytes(4,"little"))
        digest.update(c.astype("<f8",copy=False).tobytes())
        digest.update(d.astype("<f8",copy=False).tobytes())
        total+=len(new)
        calls+=k
    check(not drift_text and not drift_evidence,"input changed")
    predictions={}
    for arm in m.ARMS:
        original=m.parent.predict_batch(data,arm)
        replay=m.predict_batch(data,arm)
        check(original.tobytes()==replay.tobytes(),"decision change")
        predictions[arm]=hashlib.sha256(replay.tobytes()).hexdigest()
    return dict(n=len(rows),tokens=total,text_drift=drift_text,evidence_drift=drift_evidence,
                nonselective_text_drift=drift_raw,nonselective_evidence_drift=drift_raw_evidence,
                native_operations_per_trace=calls,native_operations_per_readout=calls,trace_digest=digest.hexdigest(),predictions=predictions)


def boundaries():
    examples=[
        ("臺北天候","台北天气"),("冷氣團","冷气团"),("打開鬧鐘","开启闹钟"),
        ("明日天候","明日天候"),("天候，請問現在幾點","天候，请问现在几点".replace(",","，")),
        ("改成06:45，使用鬧鐘","改成06:45，使用闹钟"),
        ("訊號📞與簡訊","讯号📞与短信"),("A鬧鐘/B２","A闹钟/B２"),
        ("鬧鐘，砍掉","闹钟，砍掉"),("鬧鐘"+"甲"*12+"砍掉","闹钟"+"甲"*12+"砍掉"),
    ]
    for text,target in examples:
        actual=m.convert(text)
        check(actual==target,"synthetic boundary "+text)
        check_offsets(text,actual)
    for arg in (None,4,b"x","a"*16385):
        try:
            m.convert(arg)
        except ValueError:
            continue
        raise AssertionError("type limit")
    check(m.predict_batch([]).shape==(0,),"empty batch")
    for batch in ("天氣",["鬧"*513]):
        try:
            m.predict_batch(batch)
        except ValueError:
            continue
        raise AssertionError("invalid batch")
    return dict(equal_length=len(examples),invalid_inputs=6,
                no_marker_weather=int(m.predict_batch(["明日天候"])[0]))


def run(path):
    w=m.plan()[0]
    seen=read_seen(path)
    check(set(seen)=={"en-US","zh-CN"} and all(len(items)==2974 for items in seen.values()),"source")
    record=dict(version=m.VERSION,authority="DENY_ALL",executed=False,
        source={key:hashlib.sha256((HERE/key).read_bytes()).hexdigest()
           for key in ("audit.py","parameters.py","model.py","WEIGHTS.json")},
        glyphs=dict(parent=len(m.parent.load()["convert"]),pair=len(PAIR),direct=len(w["map"]),
                    anchors=len(w["anchors"]),rules={k:len(v) for k,v in w["rules"].items()}),
        ambiguity=fork_limit(),bounds=boundaries(),dictionary=dictionary(),
        development=evaluate_panel(POSITIVE+[(v,-1) for v in NEGATIVE]),
        combinations=evaluate_panel(generated()),
        preserved={k:preserved(seen[k]) for k in ("en-US","zh-CN")})
    return record


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("view",type=Path)
    parser.add_argument("--save",action="store_true")
    args=parser.parse_args()
    record=(json.dumps(run(args.view),sort_keys=True,indent=1,allow_nan=False)+"\n").encode()
    out=HERE/"RESULTS.json"
    if args.save:
        with out.open("xb") as f:
            f.write(record)
    else:
        check(out.read_bytes()==record,"report changed")
    print(out.name,hashlib.sha256(record).hexdigest())
