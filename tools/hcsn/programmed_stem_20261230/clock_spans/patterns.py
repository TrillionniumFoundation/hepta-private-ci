"""Composable date and time boundary cues for written or transcribed speech."""
import re
from bilingual_slots.temporal import DAYS, MONTHS, EN_NUM

# Fold only one-code-point aliases. Surviving offsets are kept in the source string.
ZH_ALIAS = str.maketrans("號點鐘時週兩禮個後間過裡雙這", "号点钟时周两礼个后间过里双这")
ASCII = {c: c - 0xfee0 for c in range(0xff01, 0xff5f)}
ALIASES = {**ASCII, **ZH_ALIAS, **str.maketrans("’–—", "'--")}
HAN = re.compile(r'[\u3400-\u9fff]')


def fold(text):
    chars, source = [], []
    for i, c in enumerate(text.translate(ALIASES)):
        if c.isspace():
            continue
        # Join character-level Mandarin ASR without joining two English words.
        if chars and i > source[-1] + 1 and not (
                HAN.fullmatch(c) and (HAN.fullmatch(chars[-1]) or chars[-1].isdigit())
                or HAN.fullmatch(chars[-1]) and c.isdigit()):
            chars.append(' ')
            source.append(i - 1)
        chars.append(c.lower() if c.isascii() else c)
        source.append(i)
    return ''.join(chars), source


def alt(items):
    return '(?:' + '|'.join(sorted(set(items), key=lambda x: (-len(x), x))) + ')'


def english(rx):
    return re.compile(r"(?<![a-z0-9])(?:" + rx + r")(?![a-z0-9])")


def en_date(rx):
    return english(r"(?:" + rx + r")(?:'s)?")


ONE = alt(EN_NUM[1:10])
HOUR = alt(EN_NUM[1:13] + [r'(?:[01]?\d|2[0-3])'])
TENS = r'(?:twenty|thirty|forty|fifty)'
MIN = rf'(?:{TENS}(?:[- ]{ONE})?|{alt(EN_NUM[10:20])}|(?:oh|zero) {ONE}|[0-5]\d)'
COUNT = rf'(?:{MIN}|{ONE}|\d{{1,4}}|sixty|ninety|hundred)'
ORD_UNIT = 'first second third fourth fifth sixth seventh eighth ninth'.split()
ORD_SMALL = ORD_UNIT + 'tenth eleventh twelfth thirteenth fourteenth fifteenth sixteenth seventeenth eighteenth nineteenth'.split()
ORD = rf"(?:twenty[- ]{alt(ORD_UNIT)}|thirty[- ]first|{alt(ORD_SMALL+['twentieth','thirtieth'])}|(?:[12]\d|3[01]|0?[1-9])(?:st|nd|rd|th))"
CARD = rf"(?:twenty[- ]{ONE}|thirty[- ]one|thirty|{alt(EN_NUM[1:])}|[12]\d|3[01]|0?[1-9])"
DAY = rf'(?:{ORD}|{CARD})'
MTH = alt(MONTHS + [m[:3] + r'\.?' for m in MONTHS] + [r'sept\.?'])
DOW = alt(DAYS + [d[:3]+r'\.?' for d in DAYS] + [r'tues\.?',r'thurs\.?'])
YEAR = rf"(?:[12]\d{{3}}|(?:nineteen|twenty) {MIN})"
# Keep four-digit dates independent of locale-dependent month/day ordering.
DIGITAL_DATE = re.compile(r'(?<!\d)(?:[12]\d{3}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/](?:\d{4}|\d{2})|\d{1,2}/\d{1,2})(?!\d)')
DIGITAL_CLOCK = re.compile(r'(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?(?: ?[ap]\.? ?m\.?)?(?![a-z0-9])')
AMPM = r'[ap]\.? ?m\.?'
OC = r"o ?'? ?clock"
END = rf'(?:{OC}(?: ?{AMPM})?|{AMPM})'
HUNDRED = rf'(?:(?:one|two) thousand (?:{ONE} hundred)?|{HOUR} hundred)(?: (?:and )?{MIN})?'
SPOKEN = rf'(?:{HOUR} {MIN}(?: ?{END})?|{HOUR} {ONE} {AMPM}|{HUNDRED} {AMPM}|(?:quarter|half) (?:past|after|to) {HOUR}(?: ?{AMPM})?)'

CN = r'[一二三四五六七八九两]'
CN_NUM = rf'(?:{CN}?十{CN}?|{CN}|\d{{1,4}})'
ZH_HOUR = rf'(?:(?<!\d)(?:[01]?\d|2[0-3])|二十[一二三]?|十{CN}?|{CN}|零)'
ZH_MIN = rf'(?:[一二三四五]?十{CN}?|零?{CN}|[0-5]?\d)'
ZH_YEAR = r'(?:[一二〇零三四五六七八九]{4}|[12]\d{3})年'
ZH_MONTH = rf'(?:十[一二]?|{CN}|1[0-2]|0?[1-9])月'
ZH_DAY = rf'(?:三十一?|[一二]?十{CN}?|{CN}|[12]\d|3[01]|0?[1-9])[日号]'
WEEK = r'(?:周|星期|礼拜)'
ZH_DOW = rf'{WEEK}[一二三四五六日天1-7]'
ZH_PART = r'(?:凌晨|上午|中午|下午|晚上|夜里|夜间|晚间)'
ZH_CLOCK = rf'(?:{ZH_PART})?{ZH_HOUR}(?:点钟?|时)(?:半|[一三]刻|{ZH_MIN}分?)?'
ZH_DUR = rf'(?:半|{CN_NUM}(?:个?半|个)?)(?:小时|分钟|秒钟?)'
DUR = rf'(?:{COUNT}|an?|half an?|a quarter of an|{ONE} and a half) (?:seconds?|minutes?|mins?|hours?|hrs?)'

# Match shorter grammatical units even when a longer reading also exists.
ATOMS = (
    ('relative_day', en_date(r'todays?|tomorrows?|yesterdays?')),
    ('relative_day', re.compile(r'今天|明天|昨天|昨日|今日|明日|[前后]天|大[前后]天')),
    ('weekday', en_date(DOW + r's?')),
    ('weekday', re.compile(ZH_DOW)),
    ('month', en_date(MTH)),
    ('month', re.compile(ZH_MONTH)),
    ('day_number', re.compile(ZH_DAY)),
    ('ordinal', en_date(ORD)),
    ('calendar_unit', en_date(r'weekdays?|weekends?')),
    ('calendar_unit', re.compile(r'周末|工作日|双休日|平日')),
    ('numeric_date', DIGITAL_DATE),
    ('clock', DIGITAL_CLOCK),
    ('clock', english(rf"{HOUR} ?{END}|midnight")),
    ('clock', re.compile(rf'(?=({ZH_CLOCK}|午夜))')),
    ('bare_hour', english(HOUR)),
)
COMPOSITIONS = (
    ('relative_day', en_date(r'day (?:after tomorrow|before yesterday)')),
    ('calendar_unit', en_date(rf'(?:this|next|last|upcoming|coming|current|following) (?:days?|weeks?|weekends?|months?|years?)|(?:this|last) {DOW}')),
    ('weekday', re.compile(rf'(?:本|这)个?{ZH_DOW}')),
    ('calendar_unit', re.compile(rf'(?:本|这|下下?|上上?)个?(?:{WEEK}末?|月|季度)|[去今明后]年')),
    ('calendar_date', re.compile(rf'(?:{ZH_YEAR}|[去今明后]年)?{ZH_MONTH}(?:{ZH_DAY}|份)?|{ZH_YEAR}|(?:本|这|上|下)个?月{ZH_DAY}')),
    ('spoken_date', en_date(rf'(?:{MTH} (?:the )?{DAY}|{DAY} (?:of )?{MTH})(?:,? {YEAR})?')),
    ('spoken_date', en_date(rf'{DOW} (?:the )?{ORD}|{ORD} of (?:this|next|last) month|month of {MTH}')),
    ('period', en_date(rf'(?:(?:next|last|past|coming) )?{COUNT} (?:days?|weeks?|months?|years?)(?: (?:ago|from now|later))?')),
    ('period', re.compile(rf'(?:接下来|未来|过去|前|后)?{CN_NUM}(?:天|个月|年|个?星期|个?周)(?:以?[前后])?')),
    ('spoken_clock', english(SPOKEN)),
    ('spoken_clock', re.compile(rf'{ZH_PART}(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?')),
    ('duration', english(DUR)),
    ('duration', re.compile(ZH_DUR)),
    ('relative_time', english(rf'(?:before|after) {HOUR}(?: ?{END})?|{DUR} (?:later|ago|from now|in advance|before)|last {DUR}')),
    ('relative_time', re.compile(rf'(?=({ZH_CLOCK}[以之]?[前后]|过去的?{ZH_DUR}))')),
)
RANGE = re.compile(r' *(?:到|至|-|to|through|till|until) *')
DATE_CONTEXT = re.compile(r"(?:\b(?:in|on|for|of|by|the|this|next|last|until|from|to|before|after) |[在至到于前后])$")
TIME_CONTEXT = re.compile(r"(?:\b(?:at|around|by|before|after|from|to|until|till|between|and|past) |@ ?)$")
ALARM_CONTEXT = re.compile(r'\b(?:for|alarm|wake|up|set) $')
CLOCK_AFTER = re.compile(r" (?:alarm|o'clock|in the (?:morning|afternoon|evening))\b")
NEGATIVE_NUMBER = re.compile(r' (?:seconds?|minutes?|hours?|days?|weeks?|months?|years?|alarms?|appointments?|meetings?|events?|reminders?|people|times?)\b')
RECURRENT = re.compile(r'(?:\b(?:each|every|every other|(?:odd|even) numbered) |每个?|隔|每逢|每隔|[奇偶]数)$')
RECURRENT_LIST = re.compile(rf'\b(?:every|each) (?:other )?{DOW}(?:(?:,? (?:and )?){DOW})*\b|每个?{ZH_DOW}(?:[及和与、,]{ZH_DOW})*')
