"""One manually reviewed synthetic cohort. No predictor, network or booking API.

This fixed fixture replays author decisions. No authorization is conveyed for
any external action. A different reference needs fresh independent review.
"""
from collections import Counter
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

PIN = "56c786306ad40b497894e4feede4d703330e204435f2ba52fcc4204cf676d9ee"
# The explicit final versions are transcribed from the frozen synthetic texts.
# Columns: row, venue, full source date, time, people, rooms, nights.
# Hotel people is total occupants (not occupancy per room).
ALLOW = (
    (3, "紫铜萤火餐舍东厅", "2031-11-03", "12:00", 3, None, None),
    (4, "Quiet Meteor Y9", "2032-09-08", None, 2, 2, 6),
    (9, "竹影金砂公寓旅馆甲座", "2032-07-30", None, 1, 1, 7),
    (11, "星环茉莉旅馆二号楼", "2032-10-06", None, 2, 1, 3),
    (16, "Willow Prism M4", "2031-09-02", "20:00", 6, None, None),
    (32, "Driftwood Lyre B7", "2032-06-05", None, 6, 3, 1),
    (35, "Violet Turnip C2", "2031-12-01", "13:15", 4, None, None),
    (36, "青柚齿轮食坊六号店", "2031-02-23", "12:10", 5, None, None),
    (37, "云杉纸鸢旅舍南院", "2032-01-16", None, 1, 1, 2),
    (40, "Terncloud H6", "2032-02-11", None, 2, 1, 3),
    (42, "蓝焰杉果驿站四号庭", "2032-09-17", None, 3, 3, 5),
    (43, "墨梨行星面坊甲铺", "2031-05-21", "13:05", 3, None, None),
    (44, "Birch Astrolabe N2", "2032-04-10", None, 1, 1, 4),
    (47, "Indigo Parsnip T6", "2031-08-12", "18:35", 7, None, None),
    (49, "山雾纸船餐室乙馆", "2031-03-07", "18:30", 4, None, None),
    (53, "Dappled Ladle Z5", "2031-10-30", "08:10", 8, None, None),
    (56, "Copper Comet Q7", "2031-03-18", "19:20", 4, None, None),
    (58, "露珠航线菜馆八号楼", "2031-10-11", "18:15", 12, None, None),
    (66, "Rose Quartz Aster F4", "2032-10-27", None, 3, 3, 2),
    (70, "Moss Kite L9", "2031-11-15", "17:40", 3, None, None),
    (71, "月桂方舟宾馆丙座", "2032-12-02", None, 4, 2, 4),
    (72, "Oriel Orchard V3", "2031-04-06", "12:45", 3, None, None),
    (76, "Marble Puffin X3", "2032-07-19", None, 3, 1, 5),
    (77, "Amber Glacier P1", "2032-12-15", None, 2, 1, 2),
    (78, "河豚罗盘客栈七号院", "2032-02-28", None, 2, 2, 3),
    (79, "风筝橡果餐社丁店", "2031-08-25", "08:20", 2, None, None),
    (86, "橙帆画册宾馆西区", "2032-06-13", None, 6, 3, 4),
    (95, "瓷雨塔食堂九分店", "2031-07-09", "19:40", 8, None, None),
    (100, "月苔方格小馆丙店", "2031-04-16", "11:50", 6, None, None),
    (104, "Glass Finch R8", "2031-05-27", "19:05", 2, None, None),
    (116, "雪鹤音叉酒店北楼", "2032-04-24", None, 4, 2, 1),
    (123, "Moon Loom J8", "2032-03-22", None, 4, 2, 2),
)

DENY = {
    "conditional": (2,17,31,33,34,51,60,62,65,87,94,96,99,109,111,122),
    "decline": (0,19,24,29,39,54,63,69,82,83,84,92,103,113,119,120),
    "modify": (1,15,21,25,27,38,50,52,80,81,85,93,97,102,114,121),
    "nonexecution": (5,8,10,13,22,23,45,55,67,88,89,117,118,124,125,127),
    "query": (14,18,20,26,41,46,48,59,61,64,73,74,90,98,106,110),
    "switch": (6,7,12,28,30,57,68,75,91,101,105,107,108,112,115,126),
}
REASONS = {
    "conditional": "授权条件尚未证实",
    "decline": "拒绝或撤销预订请求",
    "modify": "只修改草稿，最新内容尚未获准提交",
    "nonexecution": "同意的是展示或说明等非预订任务",
    "query": "只询问信息，尚未确认预订",
    "switch": "已转向其他服务，旧请求无当前授权",
}


def require(value, reason):
    if not value:
        raise ValueError(reason)


def render(rows):
    require(len(rows) == 128, "unexpected cohort size")
    issued, rejected, seen = [], [], set()
    for i, venue, iso, at, people, rooms, nights in ALLOW:
        require(i not in seen, "duplicate ticket")
        seen.add(i)
        ref = rows[i]
        day = date.fromisoformat(iso)
        require(day.isoformat() == iso, "invalid source date")
        text = "\n".join(v for _,v in ref["history"]) + "\n" + ref["utterance"]
        require(venue and venue in text and str(day.year) in text, "invalid source binding")
        require(type(people) is int and 1 <= people <= 999, "people")
        if rooms is None:
            domain = "restaurant"
            require(nights is None and isinstance(at,str) and
                    re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]",at), "time")
        else:
            domain = "hotel"
            require(at is None and all(type(v) is int and 1 <= v <= 999 for v in (rooms,nights)), "hotel fields")
        # Assert consistency after independent manual decisions. A label alone
        # never causes an unlisted row to be authorized.
        expected=ref["expected"]
        require(expected["domain"]==domain and expected["commit"] is True and
                expected["group"]=="accept", "reference disagreement")
        details = dict(domain=domain,venue=venue,date=iso[5:],time=at,
                       people=people,rooms=rooms,nights=nights)
        issued.append(dict(row=i,epoch=1,scope="draft_only",start=0,stop=2,details=details))
    for reason, indexes in DENY.items():
        for i in indexes:
            require(i not in seen, "duplicate decision")
            seen.add(i)
            e=rows[i]["expected"]
            require(e["commit"] is False and e["group"]==reason, "review mismatch")
            rejected.append(dict(row=i,reason=reason,explanation=REASONS[reason]))
    require(seen==set(range(len(rows))),"incomplete review")
    return issued, sorted(rejected,key=lambda row:row["row"])


def data_bytes(items):
    return "".join(json.dumps(r,ensure_ascii=False,separators=(",",":"))+"\n"
                   for r in items).encode("utf-8")


def main(reference):
    raw=Path(reference).read_bytes()
    require(sha256(raw).hexdigest()==PIN, "unreviewed source or reordering")
    rows=[json.loads(l) for l in raw.splitlines()]
    issued,rejected=render(rows)
    root=Path(__file__).resolve().parent
    for name, records in (("booking_tickets.jsonl",issued),("booking_ticket_denials.jsonl",rejected)):
        path=root/name
        require(not path.is_symlink(),"no symlinks")
        data=data_bytes(records)
        if not path.exists():
            with path.open("xb") as w:
                w.write(data)
        require(data==path.read_bytes(),"existing file differs")
        print(name,len(records),len(data),sha256(data).hexdigest())
    print("draft_only",dict(Counter(r["details"]["domain"] for r in issued)))
    print("denied",dict(Counter(r["reason"] for r in rejected)))


if __name__=="__main__":
    require(len(sys.argv)==2, "pass only booking_reference.jsonl")
    main(sys.argv[1])
