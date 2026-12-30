"""Constructed examples and finite exact optimization checks. No corpora."""
from pathlib import Path
import json
import sys
if __package__ in (None, ''):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bilingual_slots import parse
from clock_spans import Sensor, extract
from clock_spans.sensor import Hit, decode, THRESHOLD


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def spans(task, text, fn=extract):
    out = fn(task, text)
    prev = 0
    for z in out:
        require(set(z) == {'start','end','slot','weight','value'}, 'unexpected response')
        a, b = z['start'], z['end']
        require(prev <= a < b <= len(text) and text[a:b] == z['value'], 'source offsets')
        require(z['slot'] in ('date','time') and THRESHOLD <= z['weight'] <= 16, 'invalid candidate')
        prev = b
    return [(z['slot'], z['value']) for z in out]


def generated():
    n = 0
    weekdays = 'Monday Tuesday Wednesday Thursday Friday Saturday Sunday'.split()
    numbers = 'one two three four five six seven eight nine ten eleven twelve'.split()
    for i, day in enumerate(weekdays):
        for j, hour in enumerate(numbers):
            for suffix in ('p. m.', 'A M', 'pm'):
                t = f'{hour} thirty {suffix}'
                text = f'⏳ {day} at  {t}!'
                require(spans('alarm_set',text) == [('date',day),('time',t)], 'English ASR composition')
                n += 1
            for week, point, separator in [('周','点',''),('星期','点',''),('週','點',' ')]:
                d = separator.join(week + '一二三四五六日'[i])
                t = separator.join('一 二 三 四 五 六 七 八 九 十 十一 十二'.split()[j] + point + '半')
                text = f'⏳ {d}{separator}{t}！'
                require(spans('calendar_query',text) == [('date',d),('time',t)], 'Chinese ASR composition')
                n += 1
    return n


def small_cases():
    examples = [
        ('11:49 to 12:18', [('time','11:49 to 12:18')]),
        ('on the 23rd of September', [('date','23rd of September')]),
        ('ON DECEMBER 16TH, 2031', [('date','DECEMBER 16TH, 2031')]),
        ('at quarter past eleven', [('time','quarter past eleven')]),
        ('FIFTY-TWO MINUTES', [('time','FIFTY-TWO MINUTES')]),
        ('本月十九日凌晨5:43', [('date','本月十九日'),('time','凌晨5:43')]),
        ('下 週 四 下 午 ３ 點 ０５ 分', [('date','週 四'),('time','下 午 ３ 點 ０５ 分')]),
        ('本周二十二点半', [('date','本周二'),('time','十二点半')]),
        ('一月二日九点至十一点', [('date','一月二日'),('time','九点至十一点')]),
        ('二零三一年二月十六号', [('date','二零三一年二月十六号')]),
        ('半小时', [('time','半小时')]),
        ('every Thursday and Sunday at 06:57', [('time','06:57')]),
        ('每周一、周三和周四下午四点半', [('time','下午四点半')]),
        ('“3 pm” / 《昨天》 / #C837', []),
        ('for three meetings', []),
        ('24:01', []),
        ('凌晨27点', []),
        ('noon', []),
    ]
    for text, expected in examples:
        require(spans('calendar_set',text) == expected, 'constructed check: ' + text)
    invalid = [(None, '04:00'),('weather_query','04:00'),('calendar_query', ''),
               ('alarm_query',' '),('alarm_set','00:00\n'),('alarm_set',None),
               ('alarm_set','🧭' * 1024 + '04:00')]
    for t, x in invalid:
        require(extract(t,x) == [], 'invalid input')
    return len(examples), len(invalid)


def edits():
    s = 'for eleven'
    old = parse('alarm_set',s)
    require(spans('calendar_set', s) == [], 'unanchored')
    require(spans('alarm_set', s) == [('time','eleven')], 'alarm support')
    local = Sensor({('bare_hour','alarm'):3})
    require(spans('alarm_set', s, local.extract) == [], 'edit failed')
    require(spans('alarm_set', s) == [('time','eleven')], 'shared default changed')
    require(old == parse('alarm_set',s) and old['executed'] is False
            and old['authority'] == 'DENY_ALL', 'draft path changed')
    for invalid in ({('bare_hour','date'):4}, {('weekday','alarm'):True},
                    {('fake','time'):5}, {('clock','time'):17}):
        try:
            Sensor(invalid)
        except ValueError:
            continue
        raise ValueError('unexpected edit accepted')
    return dict(local_edit=True, invalid_rejected=4, frozen_baseline_replayed=True)


def objective(hits):
    return sum(z.weight - THRESHOLD + 1 + z.right-z.left for z in hits), -len(hits)


def finite():
    total = 0
    for scheme in (0,1,2):
        universe = [Hit(i,j,'time',10+((3*i+j)*scheme)%7,'test')
                    for i in range(4) for j in range(i+1,5)]
        for m in range(1 << len(universe)):
            allowed = [v for i,v in enumerate(universe) if (m >> i) & 1]
            best = (0,0)
            for subset in range(1 << len(allowed)):
                selected = [v for i,v in enumerate(allowed) if (subset >> i) & 1]
                if all(a.right <= b.left for a,b in zip(selected, selected[1:])):
                    best = max(best, objective(selected))
            y = decode(4,allowed)
            require(all(z in allowed for z in y) and objective(y) == best
                    and all(a.right <= b.left for a,b in zip(y,y[1:])), 'decoding optimum')
            total += 1
    return total


def known_limits():
    # Deliberately invalid or incomplete semantics. Boundary detection can still fire.
    failures = {
        'invalid_leap_day':('2031-02-29', [('date','2031-02-29')]),
        'impossible_meridiem':('下午二十二点半', [('time','下午二十二点半')]),
        'unretained_modifier_en':('next Wednesday', [('date','Wednesday')]),
        'unretained_modifier_zh':('下周四', [('date','周四')]),
        'negation_still_has_time':('不要设凌晨三点', [('time','凌晨三点')]),
    }
    for key, (text, expected) in failures.items():
        require(spans('alarm_set',text) == expected, key)
    return sorted(failures)


if __name__ == '__main__':
    a, b = small_cases()
    print(json.dumps(dict(artificial_compositions=generated(), constructed=a, invalid_inputs=b,
                         edit=edits(), exhaustive_candidate_sets=finite(), limitations=known_limits()),
                     sort_keys=True, indent=1))
