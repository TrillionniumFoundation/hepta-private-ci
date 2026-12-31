"""Hand-assigned quantity policies. Does not load a corpus, prediction, answer or test option."""
import re
import unicodedata
from fractions import Fraction as F
from dataclasses import dataclass
import math
import ast
import numpy as np

# Closed vocabulary of local lexical and dimensional facts. No sentence or entity keys.
CLUES = {
 "weightlb":r"\b(?:pounds?|lbs?)\b", "ounce":r"\b(?:ounces?|oz)\b",
 "toounce":r"(?:weigh|in|many)\s+(?:in\s+)?(?:ounces?|oz)\b",
 "fraction":r"\d\s*/\s*\d", "dozen":r"\bdozens?\b", "quarter":r"\bquarter\b",
 "kilo":r"kilograms?|\bkg\b|千克|公斤", "gram":r"\bgrams?\b|(?<!千)克",
 "unitcost":r"\bcosts?\b|单价|售价", "price":r"\b(?:price|charge[sd]?|costs?|pay|sell|sold|spent|buys?)\b",
 "profit":r"\bprofits?\b", "annual":r"\byear(?:ly)?\b", "monthly":r"\bmonth(?:ly)?\b",
 "peritem":r"\bper (?:unit|item|piece|component|ticket|share|meter|vehicle)\b",
 "share":r"\bshares?\b", "increase":r"increas|rais(?:e|ed)|上升|提高|增加", "revenue":r"revenue",
 "fixed":r"\binitial\b|\bfixed\b|一次性", "expense":r"\bexpenses?\b|expenditure",
 "pertraveller":r"per (?:passenger|ticket|person)", "morepeople":r"(?:more|additional) (?:passengers|people|persons)",
 "minimum":r"\b(?:least|minimum|smallest)\b|至少|最少",
 "maximum":r"\b(?:maximum|most|greatest|largest)\b|最多|最大",
 "separate":r"without mixing|不混合", "identical":r"identical|完全相同",
 "equal":r"\bequal(?:ly)?\b|平均分", "left":r"left|remainder|remaining|剩余|余下",
 "no_left":r"no\b.*\bleft|不剩|恰好分完", "keep":r"keep|留给自己",
 "travel":r"\b(?:travels?|traveling|travell?ed|driv\w*|runs?|mov(?:e|ing)|cyclist|cars?)\b|行驶|骑行|行了",
 "miles":r"\bmiles?\b", "dist":r"\bmiles?\b|\bkm\b|kilomet(?:er|re)s?|千米|公里", 
 "rate":r"\bmph\b|per\s+(?:one\s+)?hour|/\s*(?:hr|hour|h)\b|kmph|每小时|时速",
 "wanttime":r"how (?:much time|long|many hours)|time (?:elapsed|taken)|几小时|多少小时|多长时间",
 "minute":r"\bminutes?\b|分钟", "wantmin":r"how many minutes|多少分钟|几分钟",
 "secrate":r"per second|每秒", "minrate":r"per minute|每分钟", "faster":r"faster|as fast",
 "speed":r"\bspeeds?\b|\brate\b|时速|速度", "avg":r"\baverage\b|arithmetic mean|平均",
 "round":r"round[\s-]?trip|往返|来回", "return":r"\breturn\b|回来|返回|原路",
 "opposite":r"\bopposite\b|相向|相对而行|两地同时", "same_dir":r"same direction|同向|同一方向",
 "same_path":r"same (?:route|path|distance)|原路|相同路程|同一条路",
 "meet":r"\bmeet(?:ing)?\b|相遇|碰面", "speed_diff":r"(?:increas\w*|decreas\w*)\s+(?:\w+\s+){0,3}speed|提速",
 "speed_pair":r"\b(?:mph|kmph|per hour)\b.*\b(?:mph|kmph|per hour)\b|(?:每小时|时速).*(?:每小时|时速)",
 "pergallon":r"per gallon|每升", "lap":r"\blaps?\b|圈", "more":r"\bmore\b|多",
 "east":r"\beast\b|东", "north":r"\bnorth\b|北", "west":r"\bwest\b|西","south":r"\bsouth\b|南",
 "far":r"how far|距离|相距", "leg":r"\bdistance\b|路程|全长",
 "delay":r"\blate\b|\blater\b|晚到|延误", "normal":r"\b(?:usual|normal|original)\b|原速",
 "legtime":r"\bhours?\b|\bhrs?\b|小时", "seconds":r"\bseconds?\b|秒",
 "speed_late":r"\bslowed|减速", "pass":r"\bpass\w*|穿过|通过", "total_time":r"total\s+(?:time|journey|duration)|共用",
 "length":r"\blength\b|多长|总长", "cube":r"\bcube|正方体", "sizes":r"\bsmaller|较小",
 "pieces":r"pieces?|段|截", "shorter":r"\bshorter|短", "longer":r"\blonger|较长|长的",
 "cut":r"\bcuts?\b|锯|剪|切", "ratecut":r"cuts? (?:per|a|each) minute|每分钟.*(?:锯|剪|切)",
 "passpoint":r"\bpoint\b|through (?:the )?gates|隧道口|电线杆",
 "sameinstant":r"simultaneous|同时", "every":r"\bevery|每隔", "again":r"\bagain\b|再次",
 "worker":r"\b(?:workers?|men|laborers?)\b|工人", "constant":r"same rate|效率相同|效率不变|相同效率",
 "work":r"\b(?:workers?|work|job|task)\b|工程|工作", "alone":r"\balone\b|单独",
 "together":r"\btogether\b|\bboth\b|合作|合做|合修|共同", "join":r"\bjoin\w*|加入",
 "half":r"\bhalf\b|一半", "fill":r"\bfill\w*|注满|灌满", "hose":r"\b(?:hoses?|pipes?)\b|水管",
 "pool":r"\bpool\b|水池", "drain":r"drain|放出|排出",
 "quantity":r"\bquantity\b|\bamount\b|总量", "less":r"\bless\b|少", "greater":r"\bgreater\b|大于",
 "age":r"\bages?\b|\bold\b|年龄|岁", "age_now":r"\bnow\b|\bcurrent\b|今年|现在",
 "after":r"\bafter\b|年后|以后", "back":r"years? (?:back|ago)|年前", "third":r"one[ -]third|三分之一",
 "ratio":r"\bratio\b|\d\s*:\s*\d|比为", "pair_ratio":r"\d\s*:\s*\d.*\d\s*:\s*\d",
 "minus":r"\bsubtract\w*|减去|各减", "smaller":r"\bsmaller\b|较小",
 "larger":r"\blarger\b|较大", "first_greater":r"\bmore than\b|比.+多", "reduced":r"reduced|缩短",
 "mother":r"\bmother\b|母亲|妈妈", "son":r"\bson\b|儿子",
 "sons":r"\bsons\b", "daughters":r"\bdaughters\b", "nephew":r"\bnephews?\b",
 "two_kinds":r"\b(?:boys?|girls?|women|men|adults?|children)\b|男生|女生|成人|儿童",
 "ask_women":r"(?:number|many) (?:of )?(?:women|girls)|女生(?:有)?多少|女生有几",
 "ask_all":r"\b(?:total|altogether|in all)\b|一共|共有|总共",
 "ask_one":r"\beach (?:person|worker|musician|share)\b|每人",
 "child":r"\b(?:child|children|kids)\b|儿童|孩子", "adult":r"\badults?\b|成人",
 "fare":r"\bfare\b|票价", "population":r"population|总人口",
 "times":r"\btimes\b|倍", "fast":r"\bfaster\b", "ageparent":r"\bfather\b|父亲",
 "pair_product":r"\bproduct\b|乘积", "mult":r"\btwice\b|\bdouble\b|两倍",
 "proportional":r"proportional|正比", "shadow":r"\bshadows?\b|影长", "map":r"\bmap\b|地图",
 "actual":r"\bactual\b|实际", "altitude":r"\b(?:height|high)\b|身高|高度",
 "out_of":r"\bout of\b|\bfrom a list", "selected":r"\b(?:select\w*|pick\w*)\b|选出|挑选",
 "each":r"\beach\b|每个", "attend":r"attend\w*|出席", "bought":r"\bbuy\b|买",
 "rank":r"\b(?:line|row|queue)\b|排队|队伍", "front":r"\b(?:front|left end)\b|从前|从左",
 "backrank":r"\b(?:back|right end)\b|从后|从右", "shift":r"\bshift\w*|移动",
 "between":r"\bbetween\b|之间", "handshake":r"hand\s*shakes?|握手",
 "maxboth":r"\bboth\b|两者", "books":r"\bbooks?\b|本书", "category":r"\bwhich\b|其中",
 "covered":r"\bcovered\b|覆盖", "growth":r"\bdoubles\b|翻倍",
 "crawl":r"\bjumps?\b|爬", "slip":r"\b(?:falls?|slips?)\b|滑", "duration":r"\bdays?\b|几天",
 "amounts":r"\b(?:cost|money|amount|paid|payment)\b|元", "budget":r"\b(?:funding|budget|funds)\b|预算",
 "employees":r"employees|员工", "moremoney":r"more money|还差多少钱", "extra":r"\bextra\b|额外",
 "lakh":r"\blakhs?\b", "fee":r"\bfee\b|手续费", "payment":r"\bpayment\b|款项",
 "unit":r"\bunits?\b|件", "unithr":r"/hr|per hour|每小时", "helpers":r"\bhelpers?\b|帮手",
 "fuel":r"\bfuel\b|燃油", "litre":r"\blit(?:er|re)s?\b|升", "service":r"\bservice\b|服务",
 "wage":r"\bwages?\b|工资", "replace":r"\breplaced?\b|换成", "weight":r"\bweigh\w*|体重|重量",
 "vessel":r"\b(?:container|tin|box|basket)\b|容器|筐|桶", "empty":r"\bempty\b|空桶|空筐",
 "eaten":r"\beaten\b|吃掉", "median":r"\bmedian\b|中位数", "score":r"\b(?:scores?|marks?|runs?)\b|得分|成绩",
 "previous":r"\bfirst\b|前", "last":r"\blast\b|后", "final":r"finals?|最后",
 "maxmark":r"maximum mark|满分", "convert":r"convert\w*|折合",
 "days":r"\bdays?\b|天", "repeat":r"\bevery\b|每",
 "tablet":r"\b(?:tablets?|doses?|pills?)\b|药片", "interval":r"\bevery\b|每隔",
 "periodic":r"every\s+\d+(?:\.\d+)?\s+minutes", "simultaneous":r"both|同时",
 "gap":r"\b(?:minus|difference)\b|相差|差是", "assignment":r"\bdivide\w*\b|分给",
 "sum":r"\bsum\b|和是|之和|和为", "contribute":r"contribut\w*|出资",
 "editorial":r"\b(?:ignore|pretend|except|uncertain|approximately|estimate|maybe)\b|忽略|大约|估算|如果不",
 "extra_sentence":r"\b(?:unrelated|irrelevant|instead|not given)\b|无关|另有|另外|无从确定",
 "range":r"\bbetween\b|range|约为", "none":r"\bno information\b|未知|无法确定",
 "two_spd":r"\b(?:speed|rate)\b.*\b(?:speed|rate)\b", "per":r"\bper\b|每",
 "strong":r"\b(?:how|find|what|calculate|determine)\b|几|多少|多长",
 "twoweights":r"(?:average|mean).*(?:average|mean)|平均.*平均",
 "bet":r"\b(?:coin|heads|tails)\b", "linecost":r"(?:under|without).*membership",
 "membership":r"\bmembership\b|会员", "become":r"\bworth\b|划算|合算",
 "driving":r"\b(?:drive|driving|car)\b", "assembly":r"\b(?:assembly|manufactur\w*|production)\b",
 "time_back":r"\bback\b|返", "onehour":r"\bone hour\b|一小时",
 "separate_rate":r"each\b.{0,48}\bper second|各自每秒",
 "how_many":r"\bhow many\b|多少个", "fortnight":r"fortnight|两周",
 "capacity":r"\b(?:contains?|hold|capacity)\b|容量|装有",
 "maximum_only":r"\bno more than\b|不超过", "logic":r"\blogic\b|\bpuzzle\b|猜谜",
 "four_times":r"\bfour times\b|四倍", "five_times":r"\bfive (?:times|as much)\b|五倍",
 "unit_mis":r"(?:^|[^\d])(?:million|thousand)\b|[亿万]",
 "share_ratio":r"ratio.*\b(?:red|first)\b|(?:红|甲).*比", "second_known":r"\d+\s+(?:green|second)|乙有\d+",
 "first_asked":r"how many (?:red|first)|甲有多少", "greater_first":r"\d+\s*(?:litre|liter|kg)s? more",
 "double_fill":r"\bhalf\b.{0,28}\b(?:jar|tank|pool|container|job)\b|一半工作",
 "adult_half":r"(?:child|children).*half|儿童.*半",
 "want_both":r"total\s+(?:time|length|distance|fare|cost|wage|weight)|总共|一共",
 "remaining":r"\bremaining\b|剩余|剩下", "drop":r"\bless\b|下降|减少|少",
 "big":r"\b(?:new|larger|longer|bigger)\b|较长|较大", "oldage":r"\byears? old\b",
 "fareprice":r"(?:cost|price|charges?).*each|每.+收费", "request_dist":r"what (?:is )?(?:the )?distance|how (?:many miles|far)|相距多少|相距几",
 "same":r"same|相同", "steady":r"\b(?:constant|steady)\b|匀速", "satisfaction":r"\b(?:required|needed)\b|需要",
 "uratio":r"\bratio\b.{0,45}\b(?:of|to)\b|比为",
}
# Allocate unused columns to explicit Chinese cues, still 224 coordinates.
for _k in ("uratio","median","big","mult","quantity","ask_one","duration","bet","driving",
           "after","fortnight","between","range","simultaneous","first_greater","fast",
           "linecost","steady","drop","covered","sameinstant","pool","oldage","ageparent"):
    CLUES.pop(_k)
CLUES.update({
 "zh":r"[\u4e00-\u9fff]",
 "perzh":r"每(?!天都)|均分|平均|同样|一样|这样的",
 "cmpzh":r"比|相差|多出|少了|更(?:多|少)|多几|少几|多多少|少多少",
 "multzh":r"倍",
 "subzh":r"还剩|还差|剩下|找回|找给|找零|还要|余下|还需|剩余",
 "partzh":r"送给|取出|花掉|花去|用[了去掉]|运[去走]|买[了走]|卖[了掉出]|吃[掉了去]|借[出走]|去掉|剪[去掉]|跑了|行了|已经|已[经做]|拿[出走]",
 "totalzh":r"共(?:有|是|需|用|花|要|长|重|得|多少|买|收|做)|总(?:共|数|价|长|重)|合计|一共",
 "targetzh":r"(?:还剩|一共|总共|共有|合计|相差|多|少|共需|还差).{0,7}(?:多少|几)",
 "ask_each":r"(?:每.|平均).{0,8}(?:多少|几)",
 "ask_rem":r"(?:还剩|还差|剩下|找回|找给|找零|余下|还要|还需|剩余).{0,6}(?:多少|几)",
 "ask_sum":r"(?:一共|总共|总计|共有|共需|合计|共计|总价|共).{0,8}(?:多少|几)",
 "ask_cmp":r"(?:比.{0,7}(?:多|少|长|重|高)|相差).{0,4}(?:多少|几)",
 "ask_totalcost":r"(?:用|花|需|付|要|值|卖|价格|售价|买).{0,5}(?:多少|几)(?:钱|元)",
 "ask_alt":r"(?:剩|找|余|还差|还要|合计|一共|平均|比|多几|少几|共需)",
 "splitzh":r"平均分|平均每|分给|平均装|平均放|平均分成|分成",
 "packzh":r"每(?:个|只|盒|箱|包|份|袋|排|列|组|层|本|辆|小时|天|人|班|套|瓶|把|件|张|筐|棵|桌|米|分钟|千克|周)",
 "xzh":r"是.{1,9}的.{0,8}倍",
 "reversezh":r"倍.{1,16}(?:原来|已知|反而)",
 "timezh":r"月|星期|年|:|时刻|上午|下午|年龄|[一二三四五六七八九十]天|第[一二三四五六七八九十]",
 "same_units":r"(?!)",
 "cash_count":r"(?!)",
 "group_12":r"(?!)",
 "changezh":r"又|再|随后|然后|先|剩|还|买|少了",
 "ask_mid":r"(?:平均|每).{0,4}(?:多少|几)",
})
LEX=tuple(CLUES)
FACTS=tuple(re.compile(p) for p in CLUES.values())
MAXF=224
MAXR=100
RECORD=25*28
MAXOPS=32
REQUIRED_VETO="editorial extra_sentence none logic"
OPS=("a b c d e f g h i j 0 1 2 3 4 5 6 7 8 10 12 16 24 60 100 1000 100000 "
     "plus sub mul div rem abs ceil floor sqrt gcd lcm smaller larger").split()
assert len(LEX)<=MAXF and len(OPS)<127
EXTRACT=re.compile(r"(?<!\d)(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)(?:\s*/\s*[0-9]+)?")
CHARS=re.compile(r"[\u4e00-\u9fff]")

@dataclass(frozen=True)
class Rule:
    key:str
    n:int
    expr:str
    need:str
    veto:str=""
    exact:bool=False

# If a rule declares dimensions, bind inputs by dimension in stable mention order.
# Repeated dimensions remain sensitive to within-group order.
BINDS=("","PX","VD","VVD","DVV","TVV","HVH","SDS","VHV")
BINDING={
    "unit_lb_oz":"PX", "one_way_minutes":"VD", "one_way_hours":"VD",
    "round_time":"VVD", "meet":"DVV", "share_distance":"VVD", "separate":"VVD",
    "work_ratio":"TVV", "round_delta":"HVH", "average_schedule":"VHV",
    "passage_time":"SDS", "round_fuel":"DVV",
}
def dimensions(z):
    ds=[]
    for m in EXTRACT.finditer(z):
        tail=z[m.end():].lstrip()
        if re.match(r"(mph|kmph|(?:kilomet(?:er|re)s?|miles?|km|cm|m|met(?:er|re)s?)\s*(?:/|per)\s*(?:one )?(?:hour|gallon|hr|h)|千米每小时)",tail):
            d="V"
        elif re.match(r"(pounds?|lbs?)\b",tail):d="P"
        elif re.match(r"(ounces?|oz)\b",tail):d="X"
        elif re.match(r"(?:kilomet(?:er|re)s?|miles?|km|cm|m|met(?:er|re)s?)\b|公里|千米",tail):d="D"
        elif re.match(r"(seconds?|secs?|s)\b|秒",tail):d="S"
        elif re.match(r"(minutes?|mins?)\b|分钟",tail):d="T"
        elif re.match(r"(hours?|hrs?|h)\b|小时",tail):d="H"
        else:d="N"
        ds.append(d)
    return "".join(ds)


def regroup(values,ds,binding):
    if not binding:return values
    if sorted(binding)!=sorted(ds):raise ValueError
    available=list(zip(ds,values))
    out=[]
    for tag in binding:
        i=next(j for j,(letter,_) in enumerate(available) if tag==letter)
        out.append(available.pop(i)[1])
    return out


RULES=[]
def add(key,n,expr,need,veto="",exact=False):
    RULES.append(Rule(key,n,expr,need,veto,exact))

# Input positions follow mention order. Units and roles are additional preconditions.

add("unit_lb_oz",2,"16*a+b","weightlb ounce toounce","avg price")
add("unit_mass_quarter",2,"4*a*b/1000","quarter kilo gram unitcost","avg")
add("unit_mass_linear",2,"a*b/1000","kilo gram unitcost","quarter avg")
add("retail_dozen_pair",3,"(a+b)*c*12","unitcost dozen want_both","fraction")
add("unit_linear_cost",3,"b*c/a","proportional unitcost","avg")
add("royalty_count",2,"b/a","share increase peritem","ratio",True)
add("production_floor",3,"b+c/(12*a)","annual monthly profit unit peritem minimum","ratio")
add("break_even",3,"a/(c-b)","fixed expense revenue unit","ratio",True)
add("profit_break",3,"floor(a/c)+1-b","pertraveller morepeople profit","ratio",True)
add("subscription",3,"ceil(b/(a-c))","membership minimum become","ratio",True)
add("service_quantity",4,"c*(a+b*d)","service fuel litre ask_all","ratio")
add("average_delta",3,"c+a*b","weight avg replace increase","age")
add("average_gap",2,"a+b","twoweights less greater gap","ratio")
add("batch_average",3,"(b-a)/c","avg weight vessel","replace eaten ratio")
add("empty_mass",3,"a-(a-c)/b","weight vessel empty eaten fraction","avg")
add("wage_intersect",7,"c*d+e*f-a*b","wage avg previous last days","ratio")
add("sum_difference_large",2,"(a+b)/2","pieces shorter longer length","ratio")
add("sum_difference_drain",2,"(a+b)/2","drain litre less","ratio")
add("simple_sum_diff",2,"(a+b)/2","sum gap larger","ratio age")
add("simple_sum_diff_small",2,"(a-b)/2","sum gap smaller","ratio age")
add("population_rest",2,"a-b","population adult child","fraction ratio",True)
add("cost_balance",4,"a+b-c-d","left amounts bought","fraction ratio")
add("staff_budget",3,"a*c-b","budget employees moremoney","ratio")
add("per_capita",3,"(b-c)/a","payment fee equal","ratio")
add("contribution",3,"(c-a)*100000/b","contribute lakh extra","ratio",True)
add("adult_discount",3,"a*(b+c/2)","adult child fare adult_half","ratio")
add("bound_intersection",3,"smaller(b,c)","maximum maxboth capacity category","ratio",True)
add("selection_incidence",3,"b*c/a","selected each times out_of","ratio",True)
add("handshake",1,"a*(a-1)/2","handshake","ratio",True)
add("queue_rank",2,"a+b-1","rank front backrank","ratio shift",True)
add("minimum_bins",3,"(a+b+c)/gcd(gcd(a,b),c)","minimum separate equal","ratio",True)
add("greatest_batch",2,"gcd(a,b)","maximum identical no_left","ratio",True)
add("remain_division",3,"a%b","assignment keep equal","ratio",True)
add("felling",3,"floor(b*c/(a-1))","ratecut pieces cut minute","ratio",True)
add("work_men",3,"a*b/c","worker constant legtime work","ratio")
add("work_ratio",3,"a*b/c","same_path minute wantmin rate","ratio")
add("job_fraction",3,"a*c/(a-b-c)","hose fill alone together","ratio")
add("job_infer_time",2,"a*b/(a-b)","together join work legtime","ratio")
add("job_half",2,"2*a*b/(a+2*b)","alone double_fill minute","ratio")
add("job_symmetric",2,"a*b/(a+b)","alone together legtime","half join ratio")
add("dual_constant_rates",3,"a*b*c/(a+b)","periodic minute wantmin","again ratio")
add("dual_same_rate",2,"b/(2*a)","separate_rate together fraction","ratio")
add("capacity_hours",5,"ceil((d/a+e/b)/c)","helpers legtime satisfaction unithr","ratio",True)
add("sync_period",2,"lcm(a,b)","minute again every","ratio",True)
add("dose_time",3,"(a-1)*b","interval tablet minute","ratio",True)
add("one_way_minutes",2,"60*b/a","travel miles rate wantmin","ratio round")
add("one_way_hours",2,"b/a","dist rate wanttime travel","ratio round minute")
add("round_time",3,"c*(1/a+1/b)/2","round miles speed_pair wanttime","ratio")
add("round_fuel",3,"abs(2*a*(1/b-1/c))","round pergallon more","ratio")
add("round_distance",2,"a*b/(a+b)","same_path onehour request_dist","ratio minute")
add("round_delta",3,"a*b*c/(a-c)","leg return speed_diff legtime","ratio")
add("round_harmonic",4,"4/(1/a+1/b+1/c+1/d)","avg speed rate","time_back ratio")
add("meet",3,"a/(b+c)","opposite meet wanttime speed_pair","ratio")
add("separate",3,"c/abs(a-b)","same_dir speed_pair wanttime","ratio meet")
add("share_distance",3,"a*c/(a+b)","meet speed_pair leg","same_dir wanttime ratio")
add("overtake_laps",3,"60*c/abs(a-b)","lap wantmin speed_pair","ratio")
add("engine_delay",4,"b*(1-a)*(1/c-1)/d","fraction normal speed delay","ratio")
add("average_schedule",3,"b/4+3*a*b/(4*c)","quarter speed_late total_time","ratio")
add("travel_rectangle",4,"sqrt((a-c)*(a-c)+(b-d)*(b-d))","north east south west far","ratio")
add("passage_time",3,"b*c/(a-c)","seconds passpoint pass length","ratio")

add("pipe_shadow",3,"a*c/b","shadow altitude","ratio")
add("map_scale",3,"a*c/b","map actual leg fraction","ratio")
add("faster_equivalence",3,"60*a/(b*c)","secrate minrate faster times","ratio")
add("climb",3,"ceil((a-b)/(b-c))+1","crawl slip days","ratio",True)
add("variable_scale",3,"a*b/c","maxmark convert score","ratio")
add("direct_proportion",3,"a*c/b","attend bought how_many","ratio",True)
add("partition_ratio",3,"floor(c/(a+b))*b","maximum_only ratio ask_women","pair_ratio",True)
add("cross_scale",3,"a*c/b","share_ratio second_known first_asked ratio","pair_ratio",True)
add("rescale_length",3,"a*c/b","length reduced ratio","pair_ratio")
add("ratio_difference",3,"a*c/(a-b)","ratio greater_first litre","pair_ratio")
add("ratio_shift",5,"smaller(a,b)*c*(d-e)/(d*b-e*a)","pair_ratio minus smaller","age")
add("class_fraction",2,"a*b/(1-a)","fraction ask_women two_kinds","ratio",True)
add("age_parent",3,"b*c/a","age ratio mother son","pair_ratio age_now")
add("age_offset",2,"(b-a)/3+a","age back third age_now","ratio")
add("scaled_lens",2,"abs(a-b)/3","four_times price","ratio")
add("vector_distribution",4,"4*a/(5*b+4*c+d)","sons daughters nephew four_times five_times","ratio")
add("mean_last",3,"(b-a)/(c-a)","score avg final","ratio")
add("output_fast",3,"a*b/c","worker capacity constant","ratio")


# Elementary Chinese count/rate rules share the same weighted selector.
ZH_VETO="timezh fraction unit_mis ratio"
add("join",2,"a+b","zh ask_sum same_units",ZH_VETO+" perzh cmpzh subzh multzh")
add("join_three",3,"a+b+c","zh ask_sum same_units",ZH_VETO+" perzh cmpzh subzh multzh partzh")
add("remain",2,"a-b","zh ask_rem same_units",ZH_VETO+" perzh cmpzh multzh")
add("remain_two",3,"a-b-c","zh ask_rem same_units partzh",ZH_VETO+" perzh cmpzh multzh")
add("compare_units",2,"abs(a-b)","zh ask_cmp same_units",ZH_VETO+" perzh subzh multzh")
add("cost_per",2,"a*b","zh cash_count ask_totalcost",ZH_VETO+" splitzh cmpzh subzh multzh ask_each")
add("pack_count",2,"a*b","zh ask_sum packzh",ZH_VETO+" ask_each cmpzh subzh multzh same_units")
add("divide_equally",2,"larger(a,b)/smaller(a,b)","zh ask_each splitzh",ZH_VETO+" cmpzh subzh multzh ask_sum")
add("multiplier",2,"a*b","zh xzh",ZH_VETO+" cmpzh subzh ask_each ask_sum reversezh same_units")
add("multiplier_sum",2,"a*(b+1)","zh xzh ask_sum",ZH_VETO+" cmpzh subzh ask_each reversezh same_units")
add("sum_then_share",3,"(a+b)/c","zh splitzh ask_each group_12",ZH_VETO+" cmpzh subzh multzh partzh")


def formula(s):
    codes={ast.Add:"plus",ast.Sub:"sub",ast.Mult:"mul",ast.Div:"div",ast.Mod:"rem"}
    def walk(x):
        if isinstance(x,ast.BinOp):
            return walk(x.left)+walk(x.right)+[codes[type(x.op)]]
        if isinstance(x,ast.Call):
            return sum([walk(a) for a in x.args],[])+[x.func.id]
        if isinstance(x,ast.Name):
            return [x.id]
        if isinstance(x,ast.Constant):
            return [str(x.value)]
        raise ValueError
    return walk(ast.parse(s,mode="eval").body)


def bits(n,k):
    assert 0<=n<1<<k
    return [(n>>j)&1 for j in range(k)]


def compile_row(r):
    p,q=r.need.split(),(r.veto+" "+REQUIRED_VETO).split()
    ops=formula(r.expr)
    assert set(p+q)<=set(LEX) and not set(p)&set(q) and len(set(p))==len(p)
    assert len(ops)<=MAXOPS and max([ord(x)-97 for x in ops if x in "abcdefghij"]+[-1])<r.n
    row=bits(1,1)+bits(r.n,4)+bits(len(p),8)+bits(len(ops),6)+bits(r.exact,1)+bits(BINDS.index(BINDING.get(r.key,"")),5)+bits(0,3)
    for words in [p,q]:
        row+=[int(f in words) for f in LEX]+[0]*(MAXF-len(LEX))
    for token in ops:
        row+=bits(OPS.index(token)+1,7)
    row+=[0]*(RECORD-len(row))
    assert len(row)==RECORD
    return row


def field():
    if not __debug__: raise ValueError("need contract checks")
    out=np.zeros(2560*28,dtype="u1")
    for i,r in enumerate(RULES):
        out[i*RECORD:(i+1)*RECORD]=compile_row(r)
    assert len(RULES)<=MAXR
    return out.reshape(2560,28)

def observe(text):
    if not isinstance(text,str) or not 8<=len(text)<=2048:
        return None
    z=unicodedata.normalize("NFKC",text).casefold().replace("\u2044","/")
    z=re.sub(r"\brs[.]\s*(?=\d)","rs ",z)
    z=re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))","",z)
    z=re.sub(r"\s+"," ",z)
    if z.count("?")>1 or re.search(r"\d[ ]*[:]\d{2}\b.*(?:am|pm)\b|%|=(?!=)|\b(?:not|without sufficient)\b",z):
        return None
    try:
        values=[F(re.sub(r"\s+","",m[0])) for m in EXTRACT.finditer(z)]
    except (ZeroDivisionError,ValueError):
        return None
    if not 1<=len(values)<=10 or min(values)<=0 or max(values)>10**12:
        return None
    clues=np.fromiter((int(bool(p.search(z))) for p in FACTS),dtype="i2")
    if "?" not in z and not clues[LEX.index("strong")]:
        return None
    if CHARS.search(z):
        measures=[]
        for m in EXTRACT.finditer(z):
            a=re.match(r"(?:千米|千克|公[里斤]|厘米|分钟|小时|毫升|[元角个只盒箱包份袋排列组层本辆天人班套瓶把件张筐棵桌米克周支岁颗条页斤台朵枝块升分根])",z[m.end():].lstrip())
            measures.append(a[0] if a else "")
        clues[LEX.index("same_units")]=int(all(measures) and len(set(measures))==1)
        clues[LEX.index("cash_count")]=int(len(measures)==2 and "元" in measures and all(measures)
             and len(set(measures))==2 and not set(measures)&{"角","分","岁","周","天"})
        clues[LEX.index("group_12")]=int(len(measures)==3 and all(measures) and measures[0]==measures[1]!=measures[2])
    return values,clues,dimensions(z)


def integer(x):
    if x.denominator!=1:
        raise ValueError
    return int(x)


def root(x):
    r=F(math.isqrt(x.numerator),math.isqrt(x.denominator))
    if r*r!=x:raise ValueError
    return r


UNARY={"abs":abs,"ceil":math.ceil,"floor":math.floor,"sqrt":root}
BINARY={"plus":lambda x,y:x+y,"sub":lambda x,y:x-y,"mul":lambda x,y:x*y,
        "div":lambda x,y:x/y,"rem":lambda x,y:integer(x)%integer(y),
        "gcd":lambda x,y:math.gcd(integer(x),integer(y)),
        "lcm":lambda x,y:math.lcm(integer(x),integer(y)),
        "larger":max,"smaller":min}


def compute(tokens,values,exact):
    stack=[]
    for s in tokens:
        if s in "abcdefghij" and len(s)==1:
            stack.append(values[ord(s)-97])
        elif s.isdigit():
            stack.append(F(int(s)))
        elif s in UNARY:
            stack.append(F(UNARY[s](stack.pop())))
        else:
            y=stack.pop();x=stack.pop()
            stack.append(F(BINARY[s](x,y)))
        if max(abs(stack[-1].numerator),stack[-1].denominator).bit_length()>256:
            raise ValueError
    if len(stack)!=1 or stack[0]<0 or (exact and stack[0].denominator!=1):
        raise ValueError
    return str(stack[0])


def _num(bits):
    return sum(int(x)<<i for i,x in enumerate(bits))


class Reader:
    def __init__(self,layer,mode="normal"):
        a=np.asarray(layer)
        if a.shape!=(2560,28) or a.dtype!=np.uint8 or not np.isin(a,[0,1]).all():
            raise ValueError("expected a binary 2560 by 28 block")
        if mode not in ("normal","one","weak","wrong","none","ordered"):
            raise ValueError("unknown ablation")
        z=a.reshape(-1)
        if z[MAXR*RECORD:].any():
            raise ValueError("used tail")
        w=z[:MAXR*RECORD].reshape(MAXR,RECORD)
        self.live=w[:,0].copy()
        self.W=w[:,28:28+MAXF].astype("i2")-w[:,28+MAXF:28+2*MAXF].astype("i2")
        self.ns=np.array([_num(row[1:5]) for row in w])
        self.bias=np.array([_num(row[5:13]) for row in w])
        self.exact=w[:,19].copy()
        self.bind=[BINDS[_num(row[20:25])] for row in w]
        self.ops=[]
        for i,row in enumerate(w):
            size=_num(row[13:19])
            if not self.live[i]:
                if row.any():raise ValueError("nonzero inactive row")
                self.ops.append([])
                continue
            if not 1<=size<=MAXOPS or not 1<=self.ns[i]<=10 or row[25:28].any():
                raise ValueError("malformed header")
            if np.sum(self.W[i]==1)!=self.bias[i] or self.bias[i]==0:
                raise ValueError("bad score threshold")
            codes=[_num(v) for v in row[28+2*MAXF:].reshape(MAXOPS,7)]
            if not all(1<=v<=len(OPS) for v in codes[:size]) or any(codes[size:]):
                raise ValueError("bad instruction")
            self.ops.append([OPS[v-1] for v in codes[:size]])
        if mode=="ordered": self.bind=[""]*MAXR
        if mode=="weak":
            self.W[self.W<0]=0
            self.bias=np.maximum(1,self.bias-1)
        if mode=="none":
            self.live[:]=0
        if mode=="one":
            for i,ops in enumerate(self.ops):
                if sum(s in BINARY or s in UNARY for s in ops)>1:self.live[i]=0
        if mode=="wrong":
            for k in range(1,11):
                active=np.flatnonzero(self.live & (self.ns==k))
                before=[self.ops[j] for j in active]
                for j,t in enumerate(active):self.ops[t]=before[j-1]

    def candidates(self,text):
        packet=observe(text)
        if packet is None:return []
        values,x,ds=packet
        hit=np.flatnonzero(self.live & (self.ns==len(values)) & (self.W@x>=self.bias))
        results=[]
        for j in hit:
            try:
                answer=compute(self.ops[j],regroup(values,ds,self.bind[j]),self.exact[j])
            except (ArithmeticError,ValueError,IndexError):
                continue
            results.append((int(j),answer))
        return results

    def answer(self,text):
        c={x[1] for x in self.candidates(text)}
        return c.pop() if len(c)==1 else None


def direct(text):
    # Same lexical prior, directly test conjunctions; no learned coefficients or layer.
    p=observe(text)
    if p is None:return None
    values,x,ds=p
    facts={f for f,v in zip(LEX,x) if v}
    results=set()
    for r in RULES:
        if r.n!=len(values) or not set(r.need.split())<=facts or facts.intersection((r.veto+" "+REQUIRED_VETO).split()):
            continue
        try:
            results.add(compute(formula(r.expr),regroup(values,ds,BINDING.get(r.key,"")),r.exact))
        except (ArithmeticError,ValueError,IndexError):
            continue
    return results.pop() if len(results)==1 else None
