"""Updated minute register for English appointment and wake-up utterances."""
import re,unicodedata

SMALL=("zero one two three four five six seven eight nine ten eleven twelve thirteen "
       "fourteen fifteen sixteen seventeen eighteen nineteen").split()
TENS=("twenty","thirty","forty","fifty")
NUM={s:i for i,s in enumerate(SMALL)}
NUM.update({v:10*(2+i) for i,v in enumerate(TENS)})
NUM.update({v+" "+SMALL[d]:10*(2+i)+d for i,v in enumerate(TENS) for d in range(1,10)})
NUM["oh"]=0
WORD=r"\b(?:"+"|".join(sorted(NUM,key=len,reverse=True))+r")\b"
PLAIN=re.compile(r"\b([0-2]?[0-9])(?:(?:\s*:\s*|\s+)([0-5][0-9]))?\s*(o clock)?\s*(am|pm)?\b")
PAST=re.compile(r"\b(quarter|half|[1-5]?[0-9])(?: minutes?)? (past|after|to|before) ([0-2]?[0-9])\s*(am|pm)?\b")


def norm(s):
    s=unicodedata.normalize("NFKC",s).lower().replace("’","'")
    s=re.sub(r"\b([ap])\s*\.?\s*m\.?(?![a-z])",r"\1m ",s)
    s=re.sub(r"(?<=\d)([ap])\s*\.?\s*m\.?(?![a-z])",r" \1m ",s)
    s=re.sub(r"\bo[' ]?clock\b","o clock",s)
    s=s.replace("n't","nt").replace("'"," ")
    return " ".join(re.findall(r"[a-z0-9]+|:",s))


def expand(s):
    s=re.sub(r"\b(?:midnight|mid night)\b","12 am",s)
    s=re.sub(r"\b(?:noon|midday)\b","12 pm",s)
    s=re.sub(r"\b(?:oh|zero) ("+"|".join(SMALL[1:10])+r")\b",lambda m:f"0{NUM[m[1]]}",s)
    s=re.sub(WORD,lambda m:str(NUM[m[0]]),s)
    return " ".join(s.split())


def period(s):
    s=s.replace("i am ","i ")
    am=bool(re.search(r"\b(?:am|morning|daybreak|dawn|sunrise)\b",s))
    pm=bool(re.search(r"\b(?:pm|afternoon|evening|tonight|night|sunset)\b",s))
    return "" if pm==am else "pm" if pm else "am"


def candidates(text):
    """Return (minutes, unambiguous meridiem) per mention, in order, including corrections."""
    s=expand(norm(text))
    out=[]
    used=[]
    for pattern in (PAST,PLAIN):
        for m in pattern.finditer(s):
            if any(a<m.end() and m.start()<b for a,b in used):
                continue
            before=s[:m.start()].strip()
            after=s[m.end():].strip()
            adj=bool(re.search(r"\b(?:at|by|for|until|from|to|around|about|before|after|like|say|make it|is|be)$",before))
            explicit=bool(m[4])
            if pattern is PAST:
                h=int(m[3])
                d=15 if m[1]=="quarter" else 30 if m[1]=="half" else int(m[1])
                offset=d if m[2] in ("past","after") else -d
            else:
                h=int(m[1])
                offset=int(m[2] or "0")
                if re.match(r"^(?:minutes?|hours?|days?|weeks?|people|persons?|adults?|tickets?|guests?|dollars?|times?|alarms?|appointments?)\b",after):
                    continue
                if not (m[2] or m[3] or explicit or adj or not before or period(s)):
                    continue
                if m[2] is None and not explicit and re.search(
                   r"\b(?:january|february|march|april|may|june|july|august|september|october|november|december)$",before):
                    continue
            if not explicit and not m[2] and re.match(r"^(?:st|nd|rd|th)\b",after):
                continue
            if h>=24 or (explicit and h>12):
                continue
            period_hint=m[4] or period(s)
            if h<=12 and period_hint:
                h=(h%12)+(12 if period_hint=="pm" else 0)
            out.append((m.start(),(h*60+offset)%1440,bool(period_hint or h==0 or h>12)))
            used.append(m.span())
    return [(m,k) for _,m,k in sorted(out)]


def fmt(n):
    return f"{n//60:02d}:{n%60:02d}" if n is not None else None
