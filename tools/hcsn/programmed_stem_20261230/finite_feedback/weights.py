"""Six prewritten sparse assignment families. No observation file imports."""
from pathlib import Path
import json,sys
from copy import deepcopy
from hashlib import sha256
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from bilingual.lex import load,tokens
from hia_lineage.native import Native
GROUPS={
 'wake':(0,16,'wake up|wake me up|waking up|wakeup call|wake time|wake us up|wake him|wake her|wake them|get me out of bed|ring my phone|rise and shine|buzzer|snooze button|morning bell|get up at|make sure i am up|make sure i m up|time to wake|rouse me|need to be up|be awake by|be up by|out of bed by'),
 'organize':(1,16,'schedule|schedules|scheduling|planner|timetable|itinerary|agenda|diary|itineraries|alerts|reminding|remind me to|keep me posted|jot down|pencil me in|penciled in|on my plate|coming up today|going on tomorrow|upcoming events|scheduled events|scheduled for|my appointments|event to|event for|event at|events for|events today|events tomorrow|clear my day|my day look|my week look|day looking|any plans|booked up|am i booked|slot open|free time'),
 'convene':(1,16,'meet|meetup|meetups|meet up|meet with|meetings|conference|conferences|conference room|video call with|call scheduled|roundtable|lunch with|dinner with|check in with|talk with|sit down with|briefing|presentation with|appointment with|interview with|have time with|busy at|open time|set aside time|block out|availability for|available to meet|free to meet|free for lunch|open slots|first opening'),
 'sky':(2,16,'temp|temps|heat wave|heatwave|wind chill|windchill|partly cloudy|skies|sky clear|clear skies|sunny out|outside like|how s it outside|look like outside|like out today|look outside today|nice outside|hot out|cold out|warm out|outlook for tomorrow|high today|low today|high for today|highs|lows|showers|drizzling|drizzle|flurries|monsoon|raincoat|rainy day|rain boots|snowfall|sunblock|bundle up|chance of showers|need a coat|need a jacket|take an umbrella'),
 'home':(6,16,'set the temperature|set temperature|heat to|turn up the heat|turn down the heat|my room|my house|my home|in the house|in my apartment|water temperature|oven temperature|cooking|cook time|for my food|coffee|hot dog|hot chocolate|ice cream|degrees celsius to|converted to|convert|degrees fahrenheit to|fever|body temperature|hotspot|cold medicine|car alarm|alarm code|smoke detector|countdown|stopwatch|time zone|local time|what day is it|what is today s date|low balance|high score'),
 'commerce':(6,16,'oil change|car service|car repair|service my|tire|tires|maintenance|car wash|mechanic|garage|repair shop|my brakes|oil changed|new brakes|dentist near|concert|timetable for|departure|arrivals|boarding|airline|hotel|rent a car|car rental|make a reservation|table for|reservation for|place to eat|for two|order a|deliver|shipping|pay my|my bill|charge my|bank account|change my password|new card|customer service|book tickets|how do i get to|appointment at the bank|scheduled payment|appointment for my car')
}
OBJECT={'alarm':0,'calendar':1,'calendar_update':1,'meeting_schedule':1,'schedule_meeting':1,
        'reminder':1,'reminder_update':1,'weather':2}
def digest(x):
    return sha256(json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def fields():
    out={}
    for name,(channel,weight,terms) in GROUPS.items():
        table={}
        for item in terms.split('|'):
            address=' '.join(tokens(item))
            if not 1<=len(address.split())<=10 or address in table:
                raise ValueError('bad address')
            row=[0]*7
            row[channel]=weight
            table[address]=row
        out[name]=table
    return out
def compile_program(parent,parts,mask,native):
    if type(mask)!=int or not 0<=mask<64:
        raise ValueError('invalid selection')
    child=deepcopy(parent)
    table=child['lex']['en']
    for i,k in enumerate(GROUPS):
        if (1<<i)&mask:
            for address,row in parts[k].items():
                old=table.get(address,[0]*7)
                joined=[native.join(a,b) for a,b in zip(old,row,strict=True)]
                if joined!=list(map(max,old,row)):
                    raise ValueError('merger')
                table[address]=joined
    return child
def programs():
    native=Native()
    parent=load()
    parts=fields()
    children=[compile_program(parent,parts,m,native) for m in range(64)]
    receipt=dict(order=list(GROUPS),size=sum(map(len,parts.values())),parts=parts,objects=OBJECT,
                 generations=[digest(p) for p in children],joins=native.calls['join'])
    return children,receipt
if __name__=='__main__':
    print(json.dumps(programs()[1],sort_keys=True,indent=1))
