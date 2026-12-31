"""Handwritten bilingual proposal grammar. Alphanumeric offsets use original token boundaries."""
import unicodedata,re
from mass_partition import norm
from mass_fetch import need
# Variable-length span atoms. Each sequence is a candidate edge in an ordered lattice.
D='date';T='time';P='timeofday';R='general_frequency'
TAGS=(D,T,P,R)
H=r'(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|zero|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty(?: one| two| three)?|[0-9]{1,2})'
ORD=r'(?:(?:twenty|thirty) )?(?:first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|thirtieth|[0-9]{1,2}(?: st| nd| rd| th)?)'
MIN=r'(?:(?:oh|zero) (?:one|two|three|four|five|six|seven|eight|nine)|(?:twenty|thirty|forty|fifty)(?: (?:one|two|three|four|five|six|seven|eight|nine))?|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|[0-9]{2})'
AM=r'(?:a m|p m|am|pm)'
WD=r'(?:mon|tues|wednes|thurs|fri|satur|sun)day'
WEEK=r'(?:'+WD+r'|weekend|week|month|year)'
MO=r'(?:january|february|march|april|may|june|july|august|september|october|november|december)'
EN=[
 (D,13,r'(?:today|tomorrow|yesterday|'+WD+r')'),
 (D,22,r'(?:this|next|coming|last|the following) '+WEEK),
 (D,24,r'(?:the )?day after tomorrow'),
 (D,24,MO+r'(?: the)? '+ORD+r'(?: (?:twenty [a-z]+|[0-9]{4}))?'),
 (D,24,r'(?:the )?'+ORD+r' of '+MO),
 (D,15,r'the '+ORD),
 (D,18,r'(?:in )?'+H+r' (?:days?|weeks?|months?)(?: from now| later)?'),
 (R,32,r'(?:every|each)(?: other)? (?:'+WEEK+r'|day|weekday|morning|evening|night)'),
 (R,22,r'(?:daily|weekly|monthly|annually|yearly|weekdays|weekends|'+WD+r's)'),
 (P,9,r'(?:morning|noon|night|afternoon|evening|tonight|dawn|dusk)'),
 (T,15,r'(?:midnight|noon|midday)'),
 (T,24,H+r'(?: '+MIN+r'| o clock)? '+AM),
 (T,16,H+r'(?: '+MIN+r'| o clock| oclock| hundred hours)'),
 (T,19,r'(?:half|quarter|fifteen|ten|five) (?:past|to|after|till) '+H+r'(?: '+AM+r')?'),
 (T,-3,H)]
N=r'[0-9零〇一二三四五六七八九十两廿]+'
DAY=r'(?:[上下本这](?:个)?)?(?:星期|周|礼拜)[一二三四五六七日天末1-7]'
PER=r'(?:早上|早晨|清晨|上午|中午|下午|傍晚|晚上|夜里|夜间|凌晨|半夜)'
HOUR=N+r'(?:点|时)(?:(?:钟|半|一刻|三刻)|(?:'+N+r'分?))?'
ZH=[
 (D,13,r'(?:今天|明天|后天|大后天|昨天|今日|明日|本周末|周末|'+DAY+r')'),
 (D,12,r'(?:[上下](?:个)?月|[上下这本](?:个)?(?:星期|周)|明年|今年)'),
 (D,18,r'(?:'+N+r'年)?(?:'+N+r'月|[上下这](?:个)?月)?'+N+r'[号日]'),
 (D,18,N+r'(?:天|周|个月)(?:后|以后)'),
 (P,10,PER+r'|今晚|明晚|明早|今早'),
 (T,13,HOUR),
 (T,29,PER+HOUR),
 (T,11,r'(?<!小)正午|午夜'),
 (R,33,r'每(?:隔)?(?:一天|天|日|周末|月|年|工作日|个星期|早|晚|'+DAY+r'|'+PER+r'|周|星期)')]
EN=[(k,w,re.compile(r'(?<![a-z0-9])'+p+r'(?![a-z0-9])'))for k,w,p in EN]
ZH=[(k,w,re.compile(p))for k,w,p in ZH]
TOK=re.compile(r'[a-z]+|[0-9]+|[\u3400-\u9fff]|[^\W_]',re.UNICODE)
def split(text):
    words=TOK.findall(unicodedata.normalize('NFKC',text).casefold())
    need(''.join(words)==norm(text),'token projection')
    offsets=[0]
    for w in words:offsets.append(offsets[-1]+len(w))
    return words,offsets
def atoms(words):
    for bank,sep in ((EN,' '),(ZH,'')):
        s=sep.join(words)
        starts={};ends={};i=0
        for j,w in enumerate(words):
            starts[i]=j;i+=len(w);ends[i]=j+1;i+=len(sep)
        for k,score,p in bank:
            for m in p.finditer(s):
                if m.start()in starts and m.end()in ends:
                    yield starts[m.start()],ends[m.end()],k,score
