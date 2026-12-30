"""Offline typed readout edits. Derivation uses only two versioned schemas and a
specified local calendar convention. Does not insert a missing argument. No I/O.
"""
from datetime import date, timedelta
import re
import hia_q38 as h

# Each row block names an input interface, an output interface, and the ONE
# source slot allowed to project to each target slot. Same-name elsewhere is
# irrelevant. An absent projection invalidates the entire call.
OLD=(
 ("Restaurants_2","ReserveRestaurant","restaurant_name location time number_of_seats date",3),
 ("Weather_1","GetWeather","city date",1),
 ("Music_3","PlayMedia","track artist device album",1),
 ("Music_3","LookupMusic","artist album genre year",0),
 ("Media_3","FindMovies","genre starring",1),
 ("Movies_3","FindMovies","genre cast directed_by",0),
 ("Movies_1","GetTimesForMovie","movie_name location show_date theater_name show_type",3))
NEW=(OLD[0],OLD[1],
 ("Music_1","PlaySong","song_name artist playback_device",1),
 ("Music_1","LookupSong","artist album genre year",0),
 ("Media_2","FindMovies","genre actors director",1),
 ("Movies_2","FindMovies","genre starring director",0),
 None)
# Each mapping is a human-authored semantic judgement. No latent labels used.
ALIGN=((0,1,2,3,4),(0,1),(0,1,2),(0,1,2,3),(0,1,None),(0,1,2),())
DEVICES=(("Living room","Kitchen","Patio"),("TV","Kitchen speaker","Bedroom speaker"))
ANCHOR=date(2019,3,1)  # published slot default, hypothesis for relative dates
DAYS=("monday","tuesday","wednesday","thursday","friday","saturday","sunday")
MONTHS=("january","february","march","april","may","june","july","august","september",
        "october","november","december")
ZERO=(0,)*5


def projection(j,version):
    if version not in (0,1) or not 0<=j<len(OLD):
        raise ValueError("out of scope")
    slots=ALIGN[j] if version else tuple(range(len(OLD[j][2].split())))
    # Rows 0-6 select one route, 7-11 select a pointer. 0 means absence.
    return tuple((i,i,h.S,0,0) if i==j and slots else ZERO for i in range(7))+tuple(
        (7+s,7+s,h.S,0,0) if s is not None else ZERO for s in slots)+(ZERO,)*(13-len(slots))


def clock(raw):
    m=re.fullmatch(r"([0-9]{1,2})(?::([0-9]{2}))?\s*(am|pm)?",raw.casefold())
    if not m or not (m[2] or m[3]):
        return
    a,b=int(m[1]),int(m[2] or "0")
    if b>=60 or (not m[3] and a>=24) or (m[3] and not 1<=a<=12):
        return
    if m[3]:
        a=a%12+12*(m[3]=="pm")
    return f"{a:02d}:{b:02d}"


def day(raw,anchor):
    if type(anchor)!=date:
        raise TypeError("explicit host calendar")
    s=" ".join(raw.casefold().split())
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",s):
            return date.fromisoformat(s).isoformat()
        rel={"today":0,"tonight":0,"tomorrow":1,"day after tomorrow":2,"the day after tomorrow":2}
        if s in rel:
            return (anchor+timedelta(days=rel[s])).isoformat()
        m=re.fullmatch(r"(?:(this|next|coming) )?([a-z]+)",s)
        if m and m[2] in DAYS:
            delta=(DAYS.index(m[2])-anchor.weekday())%7
            if m[1] in ("next","coming") and delta==0:
                delta=7
            return (anchor+timedelta(days=delta)).isoformat()
        s=re.sub(r"(?<=\d)(st|nd|rd|th)\b","",s).replace(",","")
        s=re.sub(r"\b(?:the|of) ","",s)
        parts=s.split()
        if len(parts) in (2,3):
            a,b=parts[:2]
            month,num=(a,b) if a in MONTHS else (b,a)
            if month in MONTHS and num.isdecimal() and (len(parts)==2 or re.fullmatch(r"20\d\d",parts[2])):
                return date(int(parts[2]) if len(parts)==3 else anchor.year,
                            MONTHS.index(month)+1,int(num)).isoformat()
    except (ValueError,OverflowError):
        return


def apply(obj,engine,version,normalize,anchor=ANCHOR):
    if obj is None:
        return
    route=(obj["service"],obj["method"])
    if route not in [r[:2] for r in OLD] or set(obj)!={"service","method","parameters"}:
        return
    j=[r[:2] for r in OLD].index(route)
    old=OLD[j][2].split()
    fields=obj["parameters"]
    if not isinstance(fields,dict) or set(fields)-set(old) or any(
            type(v)!=str or not v for v in fields.values()) or set(old[:OLD[j][3]])-set(fields):
        return
    x=tuple(h.Q*int(k==j) for k in range(7))+tuple((i+1) if k in fields else 0 for i,k in enumerate(old))
    y,c=engine.step(x+(0,)*(32-len(x)),projection(j,version),(0,)*20)
    if any(c):
        raise ArithmeticError("integer projection")
    target=(NEW if version else OLD)[j]
    if target is None or sum(y[:7])!=h.Q or y[j]!=h.Q:
        return
    keys=target[2].split()
    pointers=[i-1 for i in y[7:] if i]
    if (any(y[7+len(keys):]) or sorted(pointers)!=[i for i,k in enumerate(old) if k in fields]):
        return  # collision, unexpected extra pointer, silently lost field
    out={}
    for k,i in zip(keys,y[7:]):
        if i:
            v=fields[old[i-1]]
            if normalize:
                if k in ("date","show_date"):
                    v=day(v,anchor)
                elif k=="time":
                    v=clock(v)
                elif k in ("device","playback_device"):
                    v=next((a for a in DEVICES[version] if a.casefold()==v.casefold()),None)
            if not v:
                return
            # Device names are not compatible just because fields correspond.
            if version and k=="playback_device" and v not in DEVICES[version]:
                return
            out[k]=v
    if set(keys[:target[3]])<=set(out):
        return dict(service=target[0],method=target[1],parameters=out)
