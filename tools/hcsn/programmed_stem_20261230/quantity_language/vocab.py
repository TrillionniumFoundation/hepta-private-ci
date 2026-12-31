"""Hand-specified lexical parameters. No benchmark strings, identifiers or reference values."""
import zlib
import numpy as np
# tag | natural language surface forms. Unit tag = axis, numerator, denominator.
# Axes C currency, T seconds, L metres, B decimal bytes, M grams (or ml in volume mode), N count.
VOCAB="""IN|receive|received|gets|got|gains|gained|acquire|acquired|added|adds|add|brought in|refill|refilled|recharged|charges|earned|earns|deposit|deposited|returns|returned|arrive|arrived|picked|collects|collected|finds|found|进货|补货|补充|补入|补了|收到|收进|入库|获得|新增|增加|加了|再加|买来|存入|存了|充入|装入|赚了|赚取|得到|送来|运来|归还|退回|拿到|又有|添了|加入|回收|下载|写入
OUT|lose|lost|loses|leaves|leaks|wasted|uses|used|spent|spends|gave|gives|give|pays|paid|ate|eats|breaks|broke|takes|took|removed|removes|delete|deletes|deleted|sends|sent|drains|consumes|consumed|deducted|donated|discarded|distributed|shipped|damaged|threw|handed|costs|用去|用了|用掉|使用了|花掉|花了|花去|支出|支付|取出|拿走|取走|移出|出库|送出|送给|送了|消耗|耗去|耗电|减少|扣除|减去|损失|丢了|丢失|吃了|吃掉|吃去|发出|分给|捐出|借出|删除|删掉|释放|损坏|运走|浪费|退掉|消去|倒出
SELL|sold|sell|sells|卖出|售出|卖了|出售
BUY|bought|buy|buys|purchased|purchases|买了|购入|买入|购买
TOTAL|total|altogether|together|combined|in all|sum|总共|共计|合计|一共|总计|加起来|总数|总量|总价|共用|共需|总长
LEFT|left|remaining|remain|remains|still|remainder|balance|剩下|剩余|剩了|还剩|结余|还留|还有|余下|可用
START|originally|initially|at first|start with|started with|original|before|at the beginning|原有|原来|起初|开始时|起始|最初|初始|原价|之前
END|now|finally|ended with|afterwards|in the end|final|现在|最后|现有|此时|最终|过后
HAVE|has|had|have|contains|contained|holds|owns|there are|there were|有|存着|装有|持有|存有|存放|拥有|包括
PLUS|plus|more than|higher|greater|longer|extra|additional|more|多出|多了|多|增加了|提高|上涨|提升
MINUS|minus|less|fewer|lower|shorter|cheaper|少了|少|低于|少于|降低|下降|缩短
DIFF|difference|apart|相差|差多少|差几|之差|差额
EACH|per|each|every|apiece|a piece|for each|for every|每|单价|平均|各|一个要|一件要
EVEN|equally|evenly|shared|split|divide|divided|among|平分|均分|平均分|分成|等分|平均给|平均装
TIMES|times|倍
PRICE|price|cost|costing|worth|pay|spend|bill|价格|价钱|售价|费用|花费|付钱|多少钱|收费|应付|付了|定价
RATE|speed|rate|pace|速度|速率|时速|流量|传输率|带宽
GROUP|boxes|box|bags|bag|packs|pack|batches|batch|sets|set|groups|group|rows|row|cases|cartons|carton|bottles|bottle|trays|tray|crates|crate|箱|盒|袋|组|包|批|筐|捆|排|瓶|桶|辆|篮
PEOPLE|people|students|children|kids|friends|workers|teams|persons|人|学生|朋友|孩子|队|工人|同学
CAP|capacity|holds up to|full|maximum|limit|space|容量|上限|满载|最多|空间|总容量
USED|occupied|in use|taken up|already used|占用|已用|用量|占了|已经使用|已存
FREE|free|available|空闲|空余|可用空间|空出|空着
DISC|discount|off|sale price|decreased|reduced|折扣|优惠|打折|便宜|降价|打了
INC|increased|increase|tax|tip|interest|涨价|上调|加收|小费|利息|税
RATIO|percent|%|比例|百分比|占比
NEED|needs|need|required|requires|target|goal|needed|需要|目标|应有|要用|还要|还需
ASK|how many|how much|how long|how far|what is|what was|find the|calculate|多少|几|求|是多长|多久|问
NEG|not|never|either|or|at least|at most|about|unknown|approximately|some|several|between|somewhere|perhaps|unless|incorrect|conflicting|contradicts|claimed|another record|没有|并未|并非|不知道|未知|不详|缺失|不足以|未给|一些|若干|几个或|或者|还是|可能|大约|至少|至多|不超过|不一致|冲突|错误|另有记录|矛盾
CHECK|reported|reports|says|states|according|claims|recorded|log|记录|声称|显示|写着|记载|报告|登记|标明
C1|$|usd|dollar|dollars|yuan|元|块钱|美元|人民币|￥|¥
C1/100|cent|cents|美分|分钱
C1/10|角钱|角
T1|second|seconds|sec|s|秒钟|秒
T60|minute|minutes|min|mins|分钟|分
T3600|hour|hours|hr|hrs|h|小时|时|钟头
T86400|day|days|天|日
T604800|week|weeks|星期|周
T1/1000|ms|milliseconds|毫秒
L1|m|meters|meter|metres|metre|米
L1000|km|kilometres|kilometers|kilometer|kilometre|千米|公里
L1/100|cm|centimeters|centimetres|厘米
L1/1000|mm|millimeters|毫米
L1609344/1000|miles|mile|英里
B1|b|byte|bytes|字节
B1000|kb|kilobytes|千字节
B1000000|mb|megabytes|兆字节
B1000000000|gb|gigabytes|吉字节
B1024|kib
B1048576|mib
B1073741824|gib
M1|g|gram|grams|克
M1000|kg|kilograms|kilogram|千克|公斤
M1000000|tonne|tonnes|吨
V1|ml|milliliters|毫升
V1000|liters|liter|litres|litre|l|升
N1|个|只|件|枚|本|张|颗|支|条|台|块|份|把|次|项|个数
THAN|than|比
THEN|then|next|later|after|another|又|再|然后|接着|随后|后来
BOTH|both|两者|二者|所有|全部
DIST|distance|traveled|travelled|drive|drives|runs|ran|walked|长度|路程|行驶|距离|跑了|走了
PERIOD|daily|hourly|weekly|每天|每小时|每周|每分钟|每秒
EQUAL|equal|same|as many|equals|相同|等于|一样
DOUBLE|twice|double|doubled|两倍|翻倍
HALF|half|一半
REST|the rest|rest of|remaining part|其余|剩下的
CHARGE|battery|电量|电池
SPLIT|respectively|分别|各自"""
def body():return zlib.compress(VOCAB.encode(),9)
ROLES='UNK IN OUT SELL BUY USED FREE PLUS MINUS HAVE START END LEFT TOTAL NEED CAP'.split()
def parameter(k):
    role=ROLES[k&15]
    money,capacity,aggregate,compare,first=[(k>>j)&1 for j in range(4,9)]
    change={'IN':1,'OUT':2,'BUY':1+money,'SELL':2-money,
            'USED':2 if capacity else 0,'FREE':3 if capacity else 0,
            'PLUS':1,'MINUS':2}.get(role,0)
    if role in ('END','LEFT','TOTAL','NEED'):change=3
    if first or role in ('START','CAP'):change=4
    elif role in ('HAVE','UNK') and aggregate:change=1
    elif compare and role in ('PLUS','MINUS'):change+=4
    return change|(k<<3)|(int(role in ('IN','OUT','BUY','SELL','USED','FREE','PLUS','MINUS'))<<12)|(int(first)<<13)
def field():
    raw=body()
    bits=np.unpackbits(np.frombuffer(len(raw).to_bytes(2,'little')+raw,'u1'),bitorder='little')
    out=np.zeros(1237*28,'u1')
    assert len(bits)<=len(out)-7168,len(bits)
    out[:len(bits)]=bits
    out[-7168:]=((np.array([parameter(i) for i in range(512)])[:,None]>>np.arange(14))&1).ravel()
    return out.reshape(-1,28)
if __name__=='__main__':
    print(len(VOCAB.splitlines()),VOCAB.count('|'),len(body()),len(body())*8+16+7168)
    field()
