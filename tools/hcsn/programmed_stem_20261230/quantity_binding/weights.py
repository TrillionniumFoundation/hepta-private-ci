"""Direct lexical and signed relation weights. No corpus access."""
import json,zlib,hashlib
import numpy as np

# Independent bilingual observation bank. No problem strings, proper names or task constants.
WORDS="""ADD|和|与|新增|新增了|gets|plus|and|adds|added|extra|another|addition|additional|arrived|received|receives|gains|gained|earned|got|pooled|collect|combined|flow in|joined|joins|joining|from the reserve|further|donation|加上|再加|补送|多装|新存入|补进|收到|增加|获赠|倒进|加入|添|另有|增加了|另付|另用|另传|另留|另|加|合并|添入|得到|送来|倒入|写入|放回|放进|放入|混合|总计|首尾相接|又有
SUB|completed|trimmed|回收|分出|取样|样品|pays for|in use|selling|put in storage|minus|less|discarded|discards|deleted|removed|removing|reserved|reservation|reserves|leave|used|uses|sold|lost|gave away|gives away|set aside|setting aside|held back|spent|paid|expense|trim|trimming|waste|reject|rejected|stored|storage|off|discounted|saved|saves|returns|returned|spends|including|setup|empty|offline|break|already available|on hand|went to|left|unusable|cut out|取出|拿出|裁去|移走|移出|留出|留下|用掉|节省|去掉|去除|除去|扣除|抽样|截去|删掉|删除|用去|领走|领用|交还|骑走|卖了|先卖|卖掉|卖出|送出|减少|取消|用来|耗时|占用|固定占|不合格|空盒|空瓶|空箱|开场|校准|损耗|拿走|空重|去皮|已有|开机|含有|包括|剪去|裁掉|剪出|花了|倒出|还给
TOTAL|total|both|together|altogether|combined|in all|between them|合计|总共|总数|总量|一共|共|总长|总重|总价|一起|合起来
PAIR|each|every|per|apiece|of|with|holding|holds|lasting|contain|contains|costs|每|各|单价|每个|各长|各含|各用|均为|每排|每箱|每捆|每份
STRONG_PAIR|each|apiece|every|with|holding|lasting|per|on each|各|单价|均为|每|每排|每箱|每捆|每份
SHARE|split|shared|share|equally|evenly|equal|divided|divide|distributed|spread|allocated|among|average|apportioned|分成|平分|均分|等分|均摊|平均分|均摊|平均装|均摊|平摊|平均|分装|分配给|等长|等量|等重|同样的|工时相同|分给
UNITARY|per|each|apiece|every|average|individually|single|每|平均|一份|一个|单个|一次
WHOLE|whole|intact|packs of|complete|exactly|每盒|几盒|完整|需要几|恰好
POOL|pooled|combine|combined|those|such|new|another|later|more|requires|required|form a pool|of the|of these|of those|times|再做|改做|同样|原来|需要|其中|同时|倍|再按|另取|重复|播放|回放|原速|安装|同长|合在一起
CONTAINER|boxes|trays|crates|bags|cases|bags|sets|rows|packs|cartons|batches|packets|pallets|jars|bottles|tins|bundles|racks|箱|袋|盒|捆|组|包|桌|排|列|篮|卷|盘|台|块|根
SAME|uniform|identical|same|equal|rate|speed|constant|equivalent|original|匀速|相同|同一|等大|等长|同样|同长|等重|等量|原来|等高|速率
SCALE|percentage points|百分点
P_GAIN|increased|increase|raises|raised|adds|additional|gain|gains|more|增加|提高|上升|增长|增加了|再加|上涨
P_LOSS|decreased|decrease|saves|less|removed|discounted|set aside|uses|used|sent out|reduced|withdrawn|spends|拿出|减少|抽样|消耗|降低|耗去|减去|折扣|降低了
P_PART|pays|paid|share|receives|receipts|gets|of|worth|contributes|占|比例|只需付|卖了|压缩为|相当于
HEAD|percent|percentage|比例|百分比|百分之
LEFT|left|remainder|remaining|remain|remained|remains|keep|free|available|retains|retain|balance|others|净|还差|剩|结存|余下|其余|可用|空着|未抽样|剩下
INVERSE|originally|before|original|initially|started|start|initial|原来|原本|原有|起初|开始
COMPARE|than|compared with|比
MORE|more|greater|higher|longer|larger|extra|多|增加了|提高|增长|增加
LESS|less|fewer|lower|shorter|smaller|少|降低
PRICE|cost|price|expenses|costing|income|net|dollars|bill|money|价|几元|钱|费用|收入
MEASURE|speed|rate|period|time|constant|distance|unit|匀速|速度|速率|时速|平均
JOINT|ratio|times|倍|同样多
ASK|how much|how many|how long|how far|what is|what was|what does|what volume|what length|what radius|what percentage|what amount|what number|what share|what fraction|what time|what distance|what total|calculate|express|多少|多久|多高|多长|几|多大|求
INCOMPLETE|unknown|some|several|shorter|longer|offcut|different sizes|different lengths|neither category|both kinds|or|at least|approximately|about|might|maybe|unable|not enough|不清楚|若干|未知|一些|或者|可能|不相等|较短|较长|剩下一截|至少|大约|都收到了|两类都有
WITNESS|recorded|same log|report|also states|states|also says|also claims|snapshot|taking in|清点|统计表|检验表|却|注明|又称|记载|写着
TEXT|write|describe|explain|give the color|name of|color only|which color|which of|name only|回答|指标|说明统一|写出|解释|不用数字|名字|代号
EXACT|exactly|precisely|恰好|精确
SIZE|perimeter|circumference|square|rectangle|rectangular|矩形|周长|长方形|四边
RATE|per hour|per minute|per second|each hour|every hour|hourly|/s|/h|每秒|每分钟|每小时|时速|每分|每周
ENERGY|watt-hours|watt-hour|mwh|wh|瓦时|瓦特时|瓦小时
EXPENSE|expense|cost|paid|fee|parking|park|charge|bill|charged|income|paid|支出|付|收费|费用
SECTION|setup|break|opening|intermission|calibration|cleanup|开场|片头|校准|检查|连接耗时
OBJECTIVE|count|many|number|个|几|只|件|数量|个数
ALL|total|together|still|in all|altogether|combined|sum|合计|一共|总计|共|合起来
RECEIPT|change|找回|找零
UNSET|reserved|set aside|on hand|storage|put aside|already available|discarded|returned|存入|取出|退还|移走
FREED|will free|freed|frees|释放
SOLD|lost|gave|sold|selling|handed|gave away|removed|seller|分给|送出|卖出|卖掉|交给|丢失|拿去
MULTIRATE|另一个|第二|二号|合计|共|another|second|combined|total
OUTCOME|now|final|today|at closing|was left|how many remain|now measures|available|站满|现在|一共|最终|此时|最后|全部|共计|剩余|仍有"""
UNITS="""W 1 watt watts w 瓦 瓦特
W 1/1000 mw 毫瓦
E 3600 wh watt-hours watt-hour 瓦时 瓦特时 瓦小时
E 18/5 mwh 毫瓦时
T 1 seconds second sec 秒
T 60 min minute minutes 分钟
T 3600 hours hour 小时
T 86400 days day 天
T 604800 weeks week 周
L 1 meter metre m 米
L 1/1000 millimeters millimeter millimetres millimetre 毫米
L 1/100 centimeters centimeter centimetres centimetre 厘米
L 1000 kilometers kilometer kilometres kilometre 公里 千米
V 1 milliliter milliliters millilitres millilitre 毫升
C 1/100 cents cent 美分
B 1000 kilobytes kilobyte kb
B 1000000 megabytes megabyte mb
B 1000000000 gigabytes gigabyte gb
B 1000000000000 terabytes terabyte tb
B 1024 kib
B 1048576 mib
B 1073741824 gib
B 1099511627776 tib
D 1 百分点"""

# Signed additive votes over observable cues. Split and pooling require a count-valued argument.
VOTES={
 "gain":{"increase":7,"paired":2,"join":4,"expense_income":-9,"price_total":5,
          "positive_role":2,"released":11,"reserve":-3,"later_section":7,"capacity_write":-9},
 "lose":{"negative_role":2,"decrease":7,"reserve":7,"expense_income":11,"price_total":-5,"inventory":5,
          "later_section":-8,"released":-10,"paired":-2,"capacity_write":10},
 "divide":{"share":10,"portion":5,"denominator":7,"multiple":-7,"pool":-4},
 "multiply":{"pool":9,"multiple":10,"piece_count":6,"share":-7},
 "portion":{"percent":7,"partial":4,"increase_pct":-5,"decrease_pct":-5},
 "surcharge":{"increase_pct":12,"partial":-1},
 "remainder":{"decrease_pct":12,"partial":-1},
 "more":{"compare_more":12,"collective":3},
 "less":{"compare_less":12,"collective":3},
 "pair":{"strong":8,"container":6,"link":3,"different":2,"delimited":-9,
         "distribution":-14,"price":6,"product_hint":6,"explicit_rate":10,"head":1},
 "parallel":{"clock":7,"multi":3,"compared":8,"proportion":8,"group":3},
 "reverse":{"prior":7,"removal":5,"outcome":6,"change":17},
 "check":{"report":16,"explicit":5},
 "skip":{"uncertain":20,"non_numeric":20}
}
FEATURES=sorted({f for row in VOTES.values() for f in row})
CLASSES=tuple(VOTES)
BITS=71680

def field():
    tokens={r.split("|")[0]:sorted(set(r.split("|")[1:])) for r in WORDS.splitlines()}
    entries=dict(tokens=tokens,units=UNITS.splitlines(),features=FEATURES,classes=CLASSES)
    desc=json.dumps(entries,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
    comp=zlib.compress(desc,9)
    weights=np.asarray([[VOTES[c].get(f,0) for f in FEATURES] for c in CLASSES],dtype="i1")
    block=b"QBF1"+len(comp).to_bytes(2,"little")+comp+weights.tobytes()
    if len(block)*8>BITS:raise ValueError("field too small")
    return np.unpackbits(np.frombuffer(block.ljust(BITS//8,b"\0"),"u1"),bitorder="little")

if __name__=="__main__":
    bits=field()
    print(len(FEATURES),len(CLASSES),bits.size,int(bits.sum()),hashlib.sha256(bits.tobytes()).hexdigest())
