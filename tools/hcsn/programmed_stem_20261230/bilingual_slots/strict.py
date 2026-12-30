"""Post-freeze diagnostic guard. It may only narrow a draft, never promote a refusal."""
import re
from .parser import parse,consume
from .sandbox import Sandbox

GENERIC = re.compile(
    r"(?:(?:a|an|the|my|our|some|this|your)\s+)?(?:calendar\s+)?(?:meeting|appointment|event)"
    r"|(?:一个|一场|我的|这个)?(?:日历)?(?:日程|会议|活动|约会|例会)",re.I)


def narrow(answer):
    slots = answer['draft']
    if slots is None or slots['object']!='calendar' or slots['action']!='set':
        return answer
    # An explicit user-supplied quote can intentionally be the title "An Event".
    explicit_quote = any(r['slot']=='title' and r['weight']==16 for r in answer['spans'])
    if not explicit_quote and GENERIC.fullmatch(slots.get('title','')):
        return dict(answer,status='review',draft=None,review=['title_required'])
    return answer


def strict_parse(task,text,*,now=None,timezone=None):
    return narrow(parse(task,text,now=now,timezone=timezone))


def strict_consume(cell_draft,text,*,now=None,timezone=None):
    return narrow(consume(cell_draft,text,now=now,timezone=timezone))


class StrictSandbox(Sandbox):
    def step(self,task,text,*,request,rev,now=None,timezone=None):
        parsed = strict_parse(task,text,now=now,timezone=timezone)
        if parsed['status']!='draft':
            error = self._check(request,rev)
            if error:
                return error
            return self.report(parsed['status'],review=parsed['review'],veto=parsed['veto'])
        return super().step(task,text,request=request,rev=rev,now=now,timezone=timezone)
