"""Fixed event-to-role edits for a fresh public dialogue source.

No dialogue, app, service identity, reference state or previous turn is read here.
Each row detects a pair of separate pieces of lexical evidence. The HIA value
Q activates a destination. With one or zero pieces there is no override.
"""
from hashlib import sha256
import json
import re
import sys
import numpy as np
import transfer_seal as ts
import hia_q38 as h
import slot_channel
from feedback_cells import canonical

# (lexical channel, independent channel, seven destination, home destination)
RULES=(
 ("restaurant|dinner|dining|cafe|lunch|breakfast|bistro|supper|eat|steakhouse|pizzeria|dine",
  "reserve|reservation|reservations|table|booking|book|seats|party of",1,None),
 ("weather|forecast|temperature|temperatures|humidity|precipitation|highs|lows",
  "in|for|today|tomorrow|like|the|what|check|know|going to|tell me|outside|tonight",2,63),
 ("rain|raining|snow|snowing|warm|cloudy|sunny|hot|cold|windy|foggy|umbrella",
  "will it|is it|in|outside|going to|today|tomorrow|tonight|weekend",2,63),
 ("play|listen|hear|turn on|start|put on|stream",
  "music|song|songs|album|artist|soundtrack|tune|track|band|record|speaker|playlist|radio",3,44),
 ("album|artist|song|songs|track|tracks|music",
  "find|looking for|search|recommend|suggest|look for|some information|look up|any good|list of",5,None),
 ("movie|movies|film|films|flick|comedy|action movies|cinema|horror|documentary|thriller",
  "find|see|search|looking|watch|recommend|what|look up|suggest|want|look for|in the mood",5,54),
 ("movie|movies|film|films|show|see|watch|tickets|cinema",
  "showtimes|showtime|show times|what time|when|theaters|theatres|playing at|times for|showings",6,None),
 ("ticket|tickets|cinema|theater|theatre|movie theater","showing|movie|movies|film|films",6,None),
 ("alarm|alarms","set|add|create|need|wake me|make|new|remind",None,2),
 ("alarm|alarms","have|check|which|any|list|do i|show|currently|what|when",None,0),
 ("event|events|concert|concerts|sports|musical|festival|festivals|game|games|show|shows",
  "find|where|near|attend|see|search|going on|any|look for|looking|go to|want|watch",None,52),
 ("attractions|sightseeing|places|visit|explore|things|sights|tourist|activities|tour",
  "do|see|to|visiting|looking|any|in|interesting|recommend|find|some|around",None,53),
 ("train|trains|bus|buses|rail|amtrak","from|to|when|schedule|time|find|leaves|go|going|ride|look",None,59),
 ("uber|lyft|taxi|cab|rideshare|ride|lift|car service|driver",
  "get|book|request|need|take|find|somewhere|me|call|order|want|hail",None,60),
 ("train|trains|bus|buses|rail|amtrak","pass|tickets|ticket|purchase|buy|book|reserve|seat",None,61))
PATTERNS=tuple(re.compile(r"\b(?:"+s+r")\b") for a,b,*_ in RULES for s in (a,b))
WEIGHTS=tuple((2*i,2*i+1,h.S//2,h.S//2,0) for i in range(len(RULES)))+((0,)*5,)*(20-len(RULES))
check=ts.check


def edit(engine,line,before,wide):
    s=slot_channel.tokens(line)
    x=tuple(h.Q*int(bool(p.search(s))) for p in PATTERNS)+(0,)*(32-len(PATTERNS))
    y,c=engine.step(x,WEIGHTS,(0,)*20)
    check(not any(c),"unexpected carry")
    matches=[r for i,r in enumerate(RULES) if y[i]==h.Q]
    narrow={r[2] for r in matches if r[2] is not None}
    large={r[3] for r in matches if r[3] is not None}
    # Screening time is more specific than title lookup. A ticket is more
    # specific than a departure time. An explicit wake-up request wins over a query.
    for bag,preferred,generic in ((narrow,6,5),(large,61,59),(large,2,0)):
        if preferred in bag:
            bag.discard(generic)
    if re.search(r"\b(?:cancel|don t|do not|not|never|unless|withdraw|stop)\b",s):
        narrow.clear()
        large.clear()
    return [(next(iter(bag)) if len(bag)==1 else prior,int(len(bag)==1))
            for bag,prior in ((narrow,before),(large,wide))]


def process(text,engine):
    baseline,_=ts.inference(text,engine,True)
    result=[]
    for i,s in enumerate(text):
        p,q=baseline['v2'][i],baseline['home'][i]
        a,b=edit(engine,s,p,q)
        result.append([int(p),int(baseline['v3'][i]),*a,int(q),int(baseline['adapted'][i]),
                       *b,slot_channel.field(s)])
    return result


def main():
    e=h.CarryNative()
    for packet in sys.stdin:
        lines=json.loads(packet)
        check(type(lines)==list and 0<len(lines)<=200 and all(type(s)==str for s in lines),"input")
        print(json.dumps([process(lines,e),e.calls],separators=(",",":")),flush=True)


if __name__=="__main__":
    main()
