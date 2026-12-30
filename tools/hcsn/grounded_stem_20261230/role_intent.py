"""Direct ontology edits. No task labels or corpus statistics enter the editor."""
import json
import numpy as np
from . import intent_cell as c
from .scale_replay import require

# The first twelve previously unused drives observe these explicit relationships.
MORE={
    "stole*&card":("report_lost_card",11),
    "taken&card":("report_lost_card",10),
    "pin&change*":("pin_change",12),
    "pin&reset*":("pin_change",11),
    "exchange&rate*":("exchange_rate",11),
    "declin*&payment*":("card_declined",11),
    "declin*&card":("card_declined",11),
    "declin*&purchase*":("card_declined",11),
    "declin*&transfer*":("card_declined",-12),
    "declin*&cash":("card_declined",-12),
    "declin*&withdraw*":("card_declined",-12),
    "pin&block*":("pin_change",-12)
}
MUTATIONS=set("""improve_credit_score credit_limit_change redeem_rewards insurance_change
schedule_meeting share_location todo_list_update calendar_update reminder_update shopping_list_update
update_playlist pto_used pto_request_status schedule_maintenance change_user_name change_ai_name
change_language min_payment cancel_reservation accept_reservations cook_time oil_change_how
gas_type book_flight change_speed international_fees travel_notification change_accent""".split())
WEAK=set("""passcode|pin|currency|declin*|atm code|visa*|light|ac|heat&up|turn on|turn off|date|fat|sugar|fiber|facts|stars|review*|rating*|order|buy|phone call|transfer*|call|later|right|correct|no|yes|ok|okay|sure|absolutely|voice|stop|time|clock|location|map|route|text|message|play|fish|passenger|hot|meeting*|agenda|make|money|flight*|interest|charges|times|mean|change|purchase|send|income|insurance|write|gas|fuel|forecast|traffic|calendar|vacation|recipe*|directions|package|transaction*|delivery|hire|convert*|music|address|send|dial|next one|line at|expiration|transfer|history|weather|tire|watch|key|tax*|support|paid|ready""".split("|"))
PANELS=("original","coefficients","dedup","extra","edited","joint")


def construct():
    labels,events,w=c.load()
    require(not set(events)&set(MORE),"reused detector")
    old=np.zeros((len(events)+len(MORE),len(labels)),dtype=np.int64)
    old[:len(events)]=w
    coeff=old.copy()
    for i,j in zip(*np.nonzero(w)):
        feature,label=events[i],labels[j]
        v=int(w[i,j])
        if v<=0:
            continue
        if feature in WEAK:
            coeff[i,j]=3
        elif label in MUTATIONS and ("&" in feature or " " in feature):
            coeff[i,j]=min(12,v+4)
        elif "&" in feature:
            coeff[i,j]=min(11,v+2)
    # Short object cues must not outweigh an explicit change relationship.
    for f,label in (("limit&card","credit_limit"),("time off&have","pto_balance"),
                    ("vacation&have","pto_balance"),("pto&have","pto_balance")):
        coeff[events.index(f),labels.index(label)]=6
    extra=old.copy()
    for i,(label,val) in enumerate(MORE.values(),len(events)):
        extra[i,labels.index(label)]=val
    edited=coeff+(extra-old)
    return labels,events+list(MORE),dict(original=old,coefficients=coeff,dedup=old,extra=extra,edited=edited,joint=edited)


def represented(term):
    return frozenset(term.replace("&"," ").replace("*","").split())


class Reader:
    def __init__(self,events):
        self.features=events
        self.terms=[represented(v) for v in events]
        self.parts=[tuple(v.split("&")) for v in events]
        self.keys=set().union(*self.parts)
        self.prefix={p[:-1] for p in self.keys if p.endswith("*")}
        self.length=max(p.count(" ")+1 for p in self.keys)
        self.by_part={}
        for i,v in enumerate(self.parts):
            for k in v:
                self.by_part.setdefault(k,set()).add(i)
    def active(self,text):
        words=c.tokens(text)
        seen=set()
        for n in range(1,self.length+1):
            for i in range(len(words)-n+1):
                candidate=" ".join(words[i:i+n])
                if candidate in self.keys:
                    seen.add(candidate)
                # Only the last token can carry a wildcard.
                for cut in range(candidate.rfind(" ")+2,len(candidate)+1):
                    if candidate[:cut] in self.prefix:
                        seen.add(candidate[:cut]+"*")
        candidates=set().union(*(self.by_part[q] for q in seen))
        return sorted(i for i in candidates if all(x in seen for x in self.parts[i]))

    def separate(self,active,matrix):
        # Preserve negative and multi-target events intact. For one class, do not count the
        # same cue twice across overlapping predicates. Break ties without sentence labels.
        used=set()
        out=[]
        def priority(i):
            return -int(matrix[i].max()),-len(self.terms[i]),i
        for i in sorted(active,key=priority):
            row=matrix[i]
            if np.count_nonzero(row)==1 and row.max()>0:
                j=int(row.argmax())
                claimed={(j,x) for x in self.terms[i]}
                if claimed&used:
                    continue
                used.update(claimed)
            out.append(i)
        return sorted(out)


def physical(root,tables):
    d=c.Daughter(root,len(tables["original"]))
    old=tables["original"]
    blank=np.zeros_like(old)
    a,base=d.replace(blank,old)
    b,patch=d.replace(old,tables["joint"])
    act=d.audit()
    back,undo=d.replace(tables["joint"],old)
    again,replay=d.replace(old,tables["joint"])
    first=json.loads((c.HERE/"intent_readback.json").read_bytes())
    require(act==d.ref==d.audit()==first["ACT"] and
            c.fingerprint(a[:-len(MORE)])==first["installed"]["decoded"] and not a[-len(MORE):].any()
            and base["physical"]==undo["physical"] and patch==replay and np.array_equal(back,a)
            and np.array_equal(again,b),"rewritten or stale")
    return dict(template=d.origin,structure=d.modified,original=base,patched=patch,rollback=undo,
                replay=replay,ACT=act),a,again
