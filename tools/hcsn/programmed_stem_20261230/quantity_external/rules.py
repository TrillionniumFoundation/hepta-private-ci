"""Text eligibility and duplication controls. No answer field is consulted here."""
import hashlib
import json
import re
import sys
import unicodedata
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path

D=Path(__file__).resolve().parent
sys.path[:0]=[str(D),str(D.parent/"quantity_next"),str(D.parent)]
import canon
from quantity_symbolic.reader import category

PAIRS="""數数 學学 級级 項项 總总 計计 題题 設设 為为 這这 個个 兩两 寫写 式式 幾几 等等
題题 線线 轉转 質质 量量 體体 萬万 歲岁 價价 售售 剩剩 餘余 點点 聯联 續续 乘乘 點点
時时 分分 鐘钟 長长 國国 圓圆 徑径 距距 離离 華华 廣广 間间 範范 圍围 僅仅 對对 種种
來来 於于 組组 門门 圖图 個个 屬属 頂顶 變变 與与 係系 負负 當当 則则 記记
開开 實实 整整 極极 遞递 增增 減减 連连 異异 滿满 會会 場场 買买 賣卖 則则
東东 將将 應应 尋寻 導导 給给 甲甲 率率 內内 關关 據据 傳传 樣样 選选 擇择
對对 後后 進进 邊边 還还 兩两 假假 個个 強强 經经 維维 之之 專专 業业
學学 機机 會会 價价 順顺 們们 請请 問问 歸归 過过 帶带 歷历 眾众 存存
單单 結结 應应 說说 判判 斷断 證证 標标 試试 較较 寫写 訂订 塊块 讀读
誤误 費费 車车 運运 資资 廠厂 週周 縮缩 擴扩 張张 壓压 啟启 錯错 準准
規规 區区 訊讯 邏逻 輯辑 簡简 最最 顯显 變变 兩两 稱称 隻只 噸吨 練练
約约 絕绝 斜斜 統统 觀观 測测 勻匀 來来 階阶 輛辆 獨独 調调 臺台
條条 錢钱 參参 擲掷 產产 積积 類类 預预 產产 推推 寬宽 擁拥 內内 夠够
獲获 樹树 隨随 擺摆 億亿 購购 達达 髮发 用用 將将 輸输 錄录 較较
壹一 貳二 參参 肆四 伍五 陸陆 柒七 捌八 玖九 拾十
""".split()
assert all(len(x)==2 for x in PAIRS)
TABLE=str.maketrans({a:b for a,b in PAIRS if a!=b})
WORDS=(("等差級數","等差级数"),("等比級數","等比级数"),("等差數列","等差数列"),
       ("等比數列","等比数列"),("公比","公比"),("常數項","常数项"),("二項式","二项式"),
       ("交集","交集"),("函數","函数"),("機率","概率"),("公分","厘米"),("公尺","米"))


def convert(s):
    for a,b in WORDS:s=s.replace(a,b)
    return s.translate(TABLE)


def family(q):
    z=convert(q)
    if re.search(r"等差|等比|数列|级数|公差|公比",z):return "series"
    if re.search(r"展开式|二项式|多项式|系数",z):return "polynomial"
    if "集合" in z:return "set"
    if re.search(r"概率|随机|排列|组合|抽取|掷",z):return "stochastic"
    if re.search(r"圆|三角|体积|面积|直线|坐标|向量|距离|椭圆|多边形|抛物|长方形|矩形",z):return "geometry"
    if re.search(r"函数|斜率|图象|切线|导数",z):return "function"
    if re.search(r"[=<>]|方程|不等式",z):return "other_relation"
    return "other"


DROP=re.compile(r"如图|如上图|图中|附图|图形中|依图|右图|下图|左图|如表|表中|下表|"
                r"如右|如左|附表|以下|下列|上题|前题|上文|上述|承上|题组|哪一|哪个|何者|"
                r"选项|选择|正确的|错误的|约为|最接近|四舍五入|近似|估计|取至|保留.{0,5}位|"
                r"精确到|有效数字|有几项正确|证明|作图|画出|[①-⑳]|"
                r"高考|大学入学考试|高等学校招生|GAOKAO|https?://|<img|!\[|\\includegraphics",re.I)


def eligible(q):
    if type(q) is not str or not q.strip():return "missing"
    z=convert(canon.norm(q))
    if len(q)>1400 or len(re.findall(r"[一-龥]",z))<6:return "length"
    if not re.search(r"[0-9]",z) or z.count("?")>1:return "shape"
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffd]",q) or re.search(r"①|②|③|④",q):return "control_or_multipart"
    if DROP.search(z):return "dependent_or_non_numeric"
    if re.search(r"(?:^|\s)[(（](?:A|a|1)[)）].*[(（](?:B|b|2)[)）]",z):return "embedded"
    return None


def scalar(token):
    if type(token) is not str or not 1<=len(token)<=180:return None
    # No guessing for superscripts, mixed fractions or an attached percent.
    if re.search(r"[⁰¹²³⁴⁵⁶⁷⁸⁹¼½¾⅐-⅞%％]",token):return None
    return canon.extract(convert(token))


def numbers(options):
    if set(options)!=set("ABCD"):return None
    choices=[scalar(options[k]) for k in "ABCD"]
    if None in choices or len({v[1] for v in choices})!=1 or len({v[0] for v in choices})!=4:return None
    return [v[0] for v in choices]


def normalized(q):
    s=convert(canon.norm(q)).lower()
    s=re.sub(r"^\s*(?:\(\s*[0-9]+\s*分\s*\)|[0-9]+[、．]\s*)","",s)
    s=re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))","",s)
    s=re.sub(r"\\(?:left|right|math(?:bf|rm)|boldsymbol|qquad|quad|,|!| )","",s)
    s=re.sub(r"\\(?:d|t)?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}",r"(\1)/(\2)",s)
    s=s.replace(r"\cdot","*").replace(r"\times","*").replace("×","*").replace("÷","/")
    s=s.replace(r"\cap","∩").replace("集合的","集合").replace("前面","前")
    s=re.sub(r"(?<![a-z])(?:已知|试求|请求|请问|设有|求出|若|则|已知|试问)","",s)
    return s

TOKEN=r"[0-9]+(?:[.][0-9]+)?|[.][0-9]+"
HAN=r"[零〇一二两三四五六七八九十百千万亿]+"


def feature(text):
    s=normalized(text)
    nums=tuple(F(x) for x in re.findall(TOKEN,s) if len(x)<48)
    plain="".join(t for t in s if t.isalnum())
    masked=re.sub(TOKEN,"#",s)
    mask="".join(t for t in masked if t.isalnum() or t=="#")
    alpha=re.sub(HAN,"#",masked)
    names={}
    def rename(m):
        token=m[0]
        if len(token)>1:return token
        return chr(0x3B1+names.setdefault(token,len(names)))
    alpha=re.sub("[a-z]+",rename,alpha)
    abstract="".join(t for t in alpha if t.isalnum() or t in "#+*-=<>/∩^")
    return (plain,mask,abstract),nums if len(nums)>=4 and len(set(nums))>=3 else ()


def grams(z):return {z[i:i+3] for i in range(len(z)-2)}


class Registry:
    def __init__(self):
        self.exact=[set(),set(),set()]
        self.numbers=set()
        self.posts=defaultdict(list)
        self.sizes=[]
    def add(self,x):
        views,nums=x
        for i,z in enumerate(views):
            if not z:continue
            self.exact[i].add(z)
            g=grams(z)
            for k in g:self.posts[i,k].append(len(self.sizes))
            self.sizes.append(len(g))
        if nums:self.numbers.add(nums)
    def match(self,x):
        views,nums=x
        for i,z in enumerate(views):
            if z and z in self.exact[i]:return ["same","numeric_mask","renamed"][i]
        if nums and nums in self.numbers:return "ordered_numbers"
        for i,z in enumerate(views):
            g=grams(z)
            hit=Counter()
            for k in g:hit.update(self.posts.get((i,k),()))
            if any(5*n>=4*(len(g)+self.sizes[j]-n) for j,n in hit.items()):
                return ["near","near_mask","near_renamed"][i]
        return None


def smoke():
    assert numbers(dict(zip("ABCD",["1","0.50","-2",r"\frac{7}{4}"])))==["1","1/2","-2","7/4"]
    assert numbers(dict(zip("ABCD",["1","1.00","2","3"]))) is None
    assert numbers(dict(zip("ABCD",["1","2","3","4%"]))) is None
    prior=Registry()
    prior.add(feature("等差數列 a_1=19，公差為11，求第 7 項。"))
    assert prior.match(feature("等差数列 a_1=120，公差为10，求第 4 项。"))=="numeric_mask"
    assert prior.match(feature("等差数列 b_1=120，公差为10，求第 4 项。"))=="renamed"
    prior.add(feature("甲有17件，乙有18件，丙有19件，丁有20件。"))
    assert prior.match(feature("物体17米，行驶18分钟，停留19秒，继续行驶20米。"))=="ordered_numbers"
    assert eligible("依据下图计算第 20 项之和。")
    print("ok")

if __name__=="__main__":smoke()
