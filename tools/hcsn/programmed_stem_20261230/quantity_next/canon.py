"""Preregistered numeric grammar and out-of-sample filter. No I/O beyond protocol metadata."""
from decimal import Decimal
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import re
import unicodedata

POLICY=json.loads((Path(__file__).resolve().parent/"PROTOCOL.json").read_bytes())
LIMIT=POLICY["eligibility"]
UNIT_EN=(
    r"(?:dollars?|cents?|pennies|dimes?|nickels?|quarters?|euros?|"
    r"miles?|m|cm|mm|km|met(?:er|re)s?|kilomet(?:er|re)s?|centimet(?:er|re)s?|"
    r"millimet(?:er|re)s?|yds?|yards?|inches|inch|feet|foot|ft|"
    r"seconds?|minutes?|hours?|hrs?|days?|weeks?|years?|months?|"
    r"pounds?|lbs?|ounces?|oz|grams?|kilograms?|kg|g|ton[s]?|"
    r"gallons?|lit(?:er|re)s?|millilit(?:er|re)s?|l|ml|cups?|pints?|quarts?|"
    r"degrees?|mph|km/h|m/s|units?|people|persons?|students?|adults?|children|"
    r"books?|tickets?|items?|pieces?|points?|pages?|boxes|bags?|cars?|seats?)"
)
UNIT_ZH=r"(?:元|角|人|个|件|次|天|年|月|秒|小时|分钟|岁|页|米|千米|厘米|公斤|千克|分|度|种|辆|本|名|吨)"
NUMBER=r"(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+(?:\.[0-9]+)?|[0-9]+\s*/\s*[0-9]+)"
RAW=re.compile(r"(?P<currency>[$£¥€])?\s*(?P<sign>[+-]?)(?P<num>"+NUMBER+
               r")\s*(?P<unit>"+UNIT_EN+"|"+UNIT_ZH+r")?",re.I)


def norm(s):
    return " ".join(unicodedata.normalize("NFKC",s).replace("−","-").replace("⁄","/").split())


def extract(token):
    # The field is a complete supplied answer node, never the last number in a derivation.
    s=norm(token).strip()
    if len(s)>180:return None
    s=s.removesuffix("。").removesuffix(".").strip()
    for _ in range(3):
        if s.startswith("$") and s.endswith("$") and len(s)>2:
            s=s[1:-1].strip()
        if (s.startswith(r"\(") and s.endswith(r"\)")) or (s.startswith(r"\[") and s.endswith(r"\]")):
            s=s[2:-2].strip()
        s=re.sub(r"^\\boxed\{(.*)\}$",r"\1",s)
        s=re.sub(r"\\(?:text|mathrm|mbox)\{([^{}]+)\}",r" \1",s)
    s=re.sub(r"\\(?:d|t)?frac\s*\{([0-9]+)\}\s*\{([0-9]+)\}",r"\1/\2",s)
    s=s.replace(r"\$","$").replace(r"\,"," ").replace(r"\!","").replace(r"\ "," ")
    s=re.sub(r"^([+-])\s+(?=[0-9])",r"\1",s.strip())
    m=RAW.fullmatch(s)
    if not m or (m["unit"] and m["currency"]):return None
    body=m["num"].replace(",","").replace(" ","")
    sign=-1 if m["sign"]=="-" else 1
    try:
        # Independent Decimal ratio and direct integer parsing must coincide.
        if "/" in body:
            u,v=body.split("/")
            z=F(int(u),int(v))
        else:
            z=F(Decimal(body))
        if z!=F(body):return None
    except (ValueError,ZeroDivisionError):
        return None
    z*=sign
    if abs(z)>LIMIT["maximum_reference_absolute"] or z.denominator>LIMIT["maximum_reference_denominator"]:
        return None
    return str(z),(m["currency"] or (m["unit"] or "").casefold())


def choose(options,letter):
    if set(options)!={"A","B","C","D"}:return None
    values={k:extract(s) for k,s in options.items()}
    if None in values.values() or len({x[1] for x in values.values()})!=1 or len({x[0] for x in values.values()})!=4:
        return None
    return values[letter] if letter in values else None


def accept(text,lang):
    z=norm(text).casefold()
    if (len(z)>LIMIT["maximum_codepoints"] or z.count("?")>LIMIT["maximum_question_marks"]
            or len(re.findall(r"[0-9]+",z))<LIMIT["minimum_visible_ascii_numerals"]):
        return "shape"
    if lang=="en":
        if len(re.findall("[a-z]+",z))<LIMIT["minimum_words_en"]:
            return "short"
        if not re.search(r"\?|\b(?:find|determine|calculate|compute|how many|how much|what)\b",z):
            return "missing_query"
        if re.search(r"\b(?:"+POLICY["forbidden_en"]+r")\b",z):
            return "excluded_form"
    elif lang=="zh":
        if len(re.findall(r"[\u4e00-\u9fff]",z))<LIMIT["minimum_han_zh"]:
            return "short"
        if re.search(POLICY["forbidden_zh"],z):
            return "excluded_form"
    else:
        raise ValueError("language")
    return None


def everyday(text,lang):
    z=norm(text).casefold()
    words=POLICY["contextual_terms_"+lang].split()
    if lang=="zh":return any(w in z for w in words)
    return any(re.search(r"\b"+re.escape(w)+r"s?\b",z) for w in words)


def tie(text,order=False):
    prefix=POLICY["selection"]["ordering_prefix" if order else "selection_prefix"]
    return hashlib.sha256((prefix+"\0"+text).encode("utf8")).hexdigest()


if __name__=="__main__":
    if not __debug__:raise ValueError
    assert extract(r"\(\frac{14}{20}\)")[0]=="7/10"
    assert extract("−7.5元")==("-15/2","元")
    assert extract(r"\$1,270.50")==("2541/2","$")
    assert extract(r"\boxed{24}")==("24","")
    for s in ("12 1/3","7:2","32.1%","7/0","3…","$12 USD","2x=4","≈30","a","1,2","(3,4)"):
        assert extract(s) is None
    assert choose(dict(A="1",B="2",C="3",D="4"),"B")==("2","")
    assert choose(dict(A="1",B="1.0",C="3",D="4"),"C") is None
    assert choose(dict(A="1",B="2米",C="3",D="4"),"C") is None
    print("synthetic policy checks passed")
