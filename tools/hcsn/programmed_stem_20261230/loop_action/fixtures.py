"""Deterministic, synthetic, compositional probes. No imports from a model or corpus."""
from dataclasses import dataclass
from datetime import date, timedelta
import re

DAYS = 'Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split()
MONTHS = 'January February March April May June July August September October November December'.split()
DIGITS = '一二三四五六日'
TASK = 'calendar_set'


@dataclass(frozen=True)
class Case:
    family: str
    lang: str
    task: str
    text: str
    # Python code-point coordinates, not packed.
    reference: tuple
    pair: str = ''


def date_field(x):
    return 'date',x


def time_field(x):
    return 'time',x


def make(family,lang,parts,pair='',task=TASK):
    text,labels = '',[]
    for item in parts:
        if type(item) is tuple:
            slot,x = item
            labels.append((slot,len(text),len(text)+len(x)))
        else:
            x = item
        text += x
    if not 0 < len(text) <= 1024 or not text.isprintable():
        raise ValueError('invalid synthetic input')
    return Case(family,lang,task,text,tuple(labels),pair)


def clock(i):
    return '%02d:%02d' % (5+i%6,(17*i+9)%60), '%02d:%02d' % (15+i%7,(23*i+31)%60)


def links(lang,i,connected):
    a,b = clock(i)
    if lang == 'en':
        if connected:
            return ['between ',time_field(a+' and '+b)]
        return ['both at ',time_field(a),' and ',time_field(b)]
    if connected:
        return ['介于', time_field(a+'和'+b),'之间']
    return ['分别',time_field(a),'和',time_field(b),'提醒']


def anchors(lang,i):
    day = date(2033,1,5)+timedelta(days=(i*41+9)%1000)
    if i%2 == 0:
        if lang == 'en':
            a = f'{MONTHS[day.month-1]} {day.day}, {day.year}'
            b = DAYS[day.weekday()]
            return b+', '+a if i%4 else a+' '+b
        a = f'{day.year}年{day.month}月{day.day}日'
        b = '星期'+DIGITS[day.weekday()]
        return b+'，'+a if i%4 else a+b
    k = (i//2)%5
    if lang == 'en':
        which = ('first','second','third','fourth','last')[k]
        return f"{which} {DAYS[day.weekday()]} of {MONTHS[day.month-1]}"
    which = ('第一','第二','第三','第四','最后一')[k]
    return f'{day.month}月{which}个星期'+DIGITS[day.weekday()]


def clause(lang,i):
    cue,mp,tail = ('On ', ', reserve ', '; ') if lang=='en' else ('在','，安排','；')
    return [cue,date_field(anchors(lang,i)),mp,*links(lang,i,bool(i%3)),tail]


def all_cases():
    for lang in ('en','zh'):
        for i in range(24):
            for connected in (True,False):
                yield make('context_pairs',lang,links(lang,i,connected),lang+str(i))
        for i in range(24):
            title = 'Calendar log for ' if lang=='en' else '查询行程簿'
            kind = 'month_position' if i%2 else 'same_day'
            yield make(kind,lang,[title,date_field(anchors(lang,i))],task='calendar_query')
            yield make('mixed',lang,clause(lang,i))
        for cap in (128,256,512,1024):
            for seed in (3,22):
                fields = []
                for i in range(seed,seed+100):
                    test = fields+clause(lang,i)
                    length = sum(len(x[1]) if isinstance(x,tuple) else len(x) for x in test)
                    if length>cap:
                        break
                    fields = test
                # Keep every complete clause intact. Neutral padding tests the highest address.
                raw = make('long',lang,fields)
                yield make('long',lang,fields+['·'*(cap-len(raw.text))])
        for i in range(10):
            if lang=='en':
                when = 'penultimate '+DAYS[i%7]+' of '+MONTHS[i%12]
                clockword = ('ten past four','five to seven','twenty past one')[i%3]
                yield make('outside',lang,['On the ',date_field(when),' at ',time_field(clockword)])
            else:
                when = f'{i+1}月倒数第二个工作日'
                clockword = ('差十分五点','差五分七点','两点过一刻')[i%3]
                yield make('outside',lang,[date_field(when),'的',time_field(clockword)])
        for i in range(6):
            a,b = clock(42+i)
            if lang=='en':
                cue,conn = 'from ',' to '
            else:
                cue,conn = '从','到'
            name = lang+str(i)
            # Same request, two annotation policies which the task and text do not identify.
            yield make('hidden_policy',lang,[cue,time_field(a+conn+b)],name)
            yield make('hidden_policy',lang,[cue,time_field(a),conn,time_field(b)],name)
    for k,d in enumerate(DIGITS):
        yield make('tie_control','zh',['请加一个',date_field('周'+d),'的提醒'])
        if k < 6:
            yield make('tie_control','zh',['持续',date_field('一个周'),time_field(d+'点'),'提醒'])
