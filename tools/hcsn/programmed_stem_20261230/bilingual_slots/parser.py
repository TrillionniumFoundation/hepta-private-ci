"""A six-intent proposal parser. Dates and clocks never come from the host."""
from datetime import timedelta, time
import re
from .weights import Rules, TASKS
from . import temporal as tm

QUOTE = re.compile(r'"([^"\n]+)"|“([^”\n]+)”|「([^」\n]+)」|《([^》\n]+)》|(?<!\w)\'([^\'\n]+)\'(?!\w)')
IDENTIFIER = re.compile(r'(?:#|\bid\s*[:=]?\s*|编号\s*[:：]?\s*)([AC][1-9]\d{0,6})(?![a-z\d])',re.I)


def response(status,**kwargs):
    return dict(status=status,authority='DENY_ALL',executed=False,**kwargs)


def blank(text,a,b):
    return text[:a]+'\x00'*(b-a)+text[b:]


def valid_title(s):
    return bool(s and len(s.encode('utf8'))<=96 and all(c.isprintable() for c in s))


class Scan:
    def __init__(self,task,text,rules):
        self.obj,self.action = task.split('_')
        self.task,self.text,self.free,self.rules = task,text,text,rules
        self.review,self.veto = set(),set()
        self.spans,self.scores,self.slots = [],{},dict(object=self.obj,action=self.action)

    def emit(self,slot,m,kind,group=0):
        a,b = m.span(group)
        while a<b and self.text[a].isspace():
            a+=1
        while b>a and self.text[b-1].isspace():
            b-=1
        self.spans.append(dict(slot=slot,start=a,end=b,value=self.text[a:b],weight=self.rules.fields[kind]))
        self.free = blank(self.free,*m.span())
        return a,b

    def single(self,slot,value):
        if slot in self.slots and self.slots[slot]!=value:
            self.veto.add('conflicting_'+slot)
        else:
            self.slots[slot] = value

    def inspect_object(self):
        for m in QUOTE.finditer(self.free):
            title = m[m.lastindex].strip()
            if valid_title(title):
                self.single('title',title)
            else:
                self.review.add('invalid_title')
            self.emit('title',m,'quoted',m.lastindex)
        if re.search(r'["“”「」《》]',self.free):
            self.review.add('unbalanced_quote')
        for m in IDENTIFIER.finditer(self.free):
            key = m[1].upper()
            self.single('id',key)
            self.emit('id',m,'identifier',1)
            if key[0]!=self.obj[0].upper() or self.action=='set':
                self.veto.add('invalid_target_id')
        if re.search(r'#|\bid\b|编号',self.free,re.I):
            self.review.add('invalid_identifier')

    def read_zone(self,context,now):
        zones = []
        if context is not None:
            zones.append(tm.timezone_name(context))
        for m in re.finditer(r"(?<=\d\d:\d\d)(Z|[+-]\d\d:\d\d)(?![\w:])",self.free,re.I):
            if m[0][0] in '+-' and not re.search(r'\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d)?$',self.free[:m.start()],re.I):
                continue
            zones.append('UTC' if m[0].upper()=='Z' else tm.timezone_name('UTC'+m[0]))
            self.emit('timezone',m,'zone')
        for m in tm.ZONE.finditer(self.free):
            zones.append(tm.timezone_name(m[0]))
            self.emit('timezone',m,'zone')
        if tm.UNKNOWN_ZONE.search(self.free) or None in zones:
            self.review.add('unknown_timezone')
        zone_names = set(zones)-{None}
        if len(zone_names)>1:
            self.veto.add('conflicting_timezone')
        self.zone = None
        if len(zone_names)==1:
            self.slots['timezone'] = name = zone_names.pop()
            self.zone = tm.zone(name)
        self.now = None
        if now is not None:
            try:
                self.now = tm.instant(now)
            except (ValueError,OverflowError):
                self.review.add('invalid_reference')

    def read_date(self):
        self.day = None
        base = self.now.astimezone(self.zone).date() if self.now and self.zone else None
        self.context = None
        for kind,pattern in tm.DATE_PATTERNS:
            for m in re.finditer(pattern,self.free,re.I):
                self.emit('date',m,kind if kind in self.rules.fields else 'relative' if kind=='weekday' else 'word_date')
                if m[0].lower() in ('今早','明早','明晚','今晚','tonight'):
                    self.context = '上午' if m[0].endswith('早') else '晚上'
                if kind in ('relative','weekday') and not self.now:
                    self.review.add('reference_required')
                try:
                    value = tm.as_day(kind,m,base)
                except (ValueError,KeyError,OverflowError):
                    self.review.add('invalid_date')
                    continue
                if value:
                    self.single('date',value.isoformat())
                    self.day = value
        if tm.UNPARSED_DATE.search(self.free):
            self.review.add('incomplete_date')

    def read_intervals(self):
        if re.search(r'\d[.,]\d+\s*(?:hours?|minutes?|小时|分钟)|-\d+\s*(?:hours?|minutes?|小时|分钟)',self.free,re.I):
            self.review.add('invalid_interval')
        for m in tm.INTERVAL.finditer(self.free):
            before = self.free[:m.start()].rstrip()
            if before.endswith(('点','时','点钟',':','：')) or (m['unit']=='分' and not m['prefix'] and not m['suffix']):
                continue
            prefix = (m['prefix'] or '').lower()
            delay = bool(prefix=='in' or m['suffix'])
            key = 'delay_minutes' if delay else 'duration_minutes'
            self.emit(key,m,'delay' if delay else 'duration')
            if delay and prefix in ('for','lasting','duration','持续','时长','长达'):
                self.veto.add('conflicting_interval')
            try:
                n = tm.minutes(m)
                if not 1<=n<=(10080 if delay else 1440):
                    raise ValueError
                self.single(key,n)
            except (ValueError,KeyError):
                self.review.add('invalid_interval')

    def read_times(self):
        hits = []
        for m in re.finditer(r"(?<!\d)(\d{1,2}):(\d{2}):(\d{2})(?!\d)",self.free):
            a,b = self.emit('time',m,'clock')
            try:
                if m[3]!='00':
                    self.review.add('seconds_unsupported')
                hits.append((a,b,time(int(m[1]),int(m[2]))))
            except ValueError:
                self.review.add('invalid_time')
        for m in re.finditer(r'\b(noon|midnight)\b|正午|午夜',self.free,re.I):
            a,b = self.emit('time',m,'clock')
            hits.append((a,b,time(12 if m[0].lower() in ('noon','正午') else 0)))
        period = self.context
        for m in tm.CLOCK.finditer(self.free):
            before = self.free[:m.start()].rstrip()
            if not (m['zh'] or m['m'] or m['ampm'] or m['oc'] or m['part'] or
                    re.search(r'\b(?:at|from|to|or|and)$',before,re.I)):
                continue
            a,b = self.emit('time',m,'clock')
            try:
                hour,minute = tm.clock_parts(m,period)
                hits.append((a,b,time(hour,minute)))
                if m['part']:
                    period = m['part']
            except (ValueError,KeyError) as err:
                self.review.add('meridiem_required' if str(err)=='meridiem_required' else 'invalid_time')
        if re.search(r'\d[:：]\d|[点时]\d|(?<![a-z])[ap]\.?m\b',self.free,re.I):
            self.review.add('unparsed_clock')
        hits.sort()
        self.times = [t for _,_,t in hits]
        if hits:
            self.slots['time'] = self.times[0].isoformat(timespec='minutes')
        if len(hits)>1:
            connector = self.text[hits[0][1]:hits[1][0]].strip().lower()
            if (len(hits)!=2 or self.task!='calendar_set' or connector not in ('to','until','through','-','–','—','到','至')):
                self.veto.add('conflicting_time')
            else:
                self.slots['end_time'] = self.times[1].isoformat(timespec='minutes')

    def intent(self):
        self.scores = scores = self.rules.read(self.free)
        active = {k for k,v in scores.items() if v>=self.rules.threshold}
        for name,group in [('object',{'alarm','calendar'}),('action',{'query','set','remove'})]:
            target = self.slots[name]
            seen = active & group
            if seen-{target}:
                self.veto.add('conflicting_'+name)
            if target not in seen and not (name=='object' and 'id' in self.slots):
                self.review.add('missing_'+name+'_evidence')
        for reason in ('negation','alternative','other'):
            if reason in active:
                self.veto.add(reason)
        if 'bulk' in active and self.action!='query':
            self.veto.add('bulk_mutation')
        for constraint in ('repeat','uncertain'):
            if constraint in active:
                self.review.add('unsupported_'+constraint)

    def title(self):
        patterns = [r"(?i)\b(?:named|titled|called|labelled|labeled)\s+([^\x00,;.!?]+)",
                    r"(?:名叫|名为|标题为|名称为|叫做)([^\x00，。！？；]+)"]
        if self.obj=='calendar':
            patterns += [r"(?i)\b(?:schedule|book|create|add|cancel|remove|delete)\s+(?:(?:a|an|the|my)\s+)?"
                         r"([^,\x00.!?;]+?\s+(?:meeting|appointment|event))\b",
                         r"(?:安排|添加|创建|取消|删除|预约)(?:一个|一场)?([^\x00，。！？；]{1,24}?(?:会议|例会|活动|约会))"]
        for pattern in patterns:
            m = re.search(pattern,self.free)
            if not m:
                continue
            title = re.sub(r'\s+(?:at|on|from|for|in|to)$','',m[1].strip(),flags=re.I)
            if title.lower() in ('calendar event','calendar meeting','calendar appointment'):
                continue
            if valid_title(title):
                self.single('title',title)
                pos = m.start(1)+len(m[1])-len(m[1].lstrip())
                self.spans.append(dict(slot='title',start=pos,end=pos+len(title),value=title,
                                       weight=self.rules.fields['framed']))
            else:
                self.review.add('invalid_title')
            break

    def resolve(self):
        s = self.slots
        delay = s.get('delay_minutes')
        minutes = s.get('duration_minutes')
        explicit = any(x['slot'] in ('date','time') for x in self.spans)
        if (self.action=='set' or explicit or delay) and self.zone is None:
            self.review.add('timezone_required')
        if delay and explicit:
            self.veto.add('conflicting_time_basis')
        if delay and not self.now:
            self.review.add('reference_required')
        if self.action!='set':
            if delay or minutes:
                self.review.add('unsupported_interval_filter')
            if self.action=='remove' and not ('id' in s or 'title' in s or ('time' in s and 'date' in s)):
                self.review.add('precise_target_required')
        else:
            if not delay:
                if not self.day:
                    self.review.add('date_required')
                if not self.times:
                    self.review.add('time_required')
            if self.obj=='calendar':
                if not s.get('title'):
                    self.review.add('title_required')
                if not minutes and len(self.times)!=2:
                    self.review.add('duration_required')
            elif minutes:
                self.review.add('alarm_duration')
        if not self.zone:
            return
        try:
            start = None
            if delay and self.now:
                start = self.now+timedelta(minutes=delay)
                local = start.astimezone(self.zone)
                s['date'],s['time'] = local.date().isoformat(),local.time().isoformat()
            elif self.day and self.times:
                start = tm.localize(self.day,self.times[0],self.zone)
            if start:
                if not 1900<=start.year<=2099:
                    self.review.add('year_range')
                s['start_utc'] = tm.iso(start)
                if self.action=='set' and self.now and start<=self.now:
                    self.veto.add('not_future')
                if self.task=='calendar_set':
                    if len(self.times)==2 and self.day:
                        end = tm.localize(self.day,self.times[1],self.zone)
                        elapsed = int((end-start).total_seconds()//60)
                        if not 1<=elapsed<=1440 or (minutes and minutes!=elapsed):
                            self.veto.add('conflicting_duration')
                        else:
                            s['duration_minutes'] = elapsed
                            s['end_utc'] = tm.iso(end)
                    elif minutes:
                        s['end_utc'] = tm.iso(start+timedelta(minutes=minutes))
        except (ValueError,OverflowError) as err:
            self.review.add(str(err) if str(err) in ('dst_gap','dst_fold') else 'invalid_time')

    def run(self,now,timezone):
        self.inspect_object()
        self.read_zone(timezone,now)
        self.read_date()
        self.read_intervals()
        self.read_times()
        self.intent()
        self.title()
        self.resolve()
        for span in self.spans:
            if span['weight']<self.rules.threshold:
                self.review.add('weak_'+span['slot'])
        status = 'veto' if self.veto else 'review' if self.review else 'draft'
        return response(status,task=self.task,slots=self.slots,draft=dict(self.slots) if status=='draft' else None,
                        review=sorted(self.review),veto=sorted(self.veto),scores=self.scores,
                        spans=sorted(self.spans,key=lambda h:h['start']))


def refused(reason):
    return response('veto',task=None,slots={},draft=None,review=[],veto=[reason],scores={},spans=[])


class Parser:
    def __init__(self,edits=None,field_edits=None):
        self.rules = Rules(edits,field_edits)

    def parse(self,task,text,*,now=None,timezone=None):
        if type(task) is not str or task not in TASKS:
            return refused('unsupported_task')
        if type(text) is not str or not 1<=len(text)<=1024 or not text.strip() or any(not c.isprintable() for c in text):
            return refused('invalid_text')
        return Scan(task,text,self.rules).run(now,timezone)


DEFAULT = Parser()


def parse(task,text,*,now=None,timezone=None):
    return DEFAULT.parse(task,text,now=now,timezone=timezone)


def consume(cell_draft,text,*,now=None,timezone=None):
    if (type(cell_draft) is not dict or cell_draft.get('authority')!='DENY_ALL' or
            cell_draft.get('executed') is not False or set(cell_draft)-{'task','hia_calls','authority','executed'}):
        return refused('invalid_upstream')
    return parse(cell_draft.get('task'),text,now=now,timezone=timezone)
