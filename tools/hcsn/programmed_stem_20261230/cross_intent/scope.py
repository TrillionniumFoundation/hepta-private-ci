"""A four-intent projection, plus explicit reject evidence. No code path to external actions."""
from pathlib import Path
import json,sys
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from intent.weights import TASKS,tokenize
from intent_field.field import load_cached,drive,features,state_scores,select,weights
from intent_control.transformer import transformer

# This is a crosswalk of task names, not a claim that the datasets have identical boundaries.
MAP={'restaurant_reservation':'BookRestaurant','play_music':'PlayMusic',
     'weather':'GetWeather','update_playlist':'AddToPlaylist'}
SELECTED=tuple(MAP.values())
# Positive or negative phrase evidence, written before accessing either test set.
GROUPS={
'BookRestaurant':(
    'table|restaurant|dinner|brunch|lunch|breakfast|eatery|steakhouse|cafe|diner|place to eat|eat out|people|party of|for two|for three|for four',
    'book|reserve|reservation|reservations|table for|seats for|make me a|set up|dine|seat us',
    'cancel|delete|change|flight|airline|hotel|already|confirm|confirmation|accept|accepts|takes|take reservations|status|what time|existing|when is|recommend|review|rating|reviews|how busy|availability'),
'PlayMusic':(
    'music|track|album|song|playlist|songs|radio|artist|rock|hip hop|classical|country|jazz|pop|rap|spotify|pandora|tunes|cd|listen to|play some|play me',
    'play|listen|hear|put on|turn on|start|queue|shuffle|stream|some music',
    'next|skip|previous|stop|pause|volume|quieter|louder|who|name of|what song|add|append|remove|delete|like this|currently|what is playing|what s playing'),
'GetWeather':(
    'weather|temperature|forecast|precipitation|conditions|rain|raining|rains|rainy|snow|snowing|snowy|cloudy|overcast|humidity|dew point|thunderstorm|sunny|windy|umbrella|sleet|storm|storms',
    'weather|temperature|forecast|precipitation|conditions|rain|raining|rains|rainy|snow|snowing|snowy|cloudy|overcast|humidity|dew point|thunderstorm|sunny|windy|umbrella|sleet|storm|storms',
    'thermostat|ac|house|inside|heater|oven|cooking|freezer|indoor|refrigerator|turn down|turn up|set the|set my|set temperature'),
'AddToPlaylist':(
    'playlist|playlists|play list|my list of songs|song list',
    'add|put|include|append|save|insert|move|place|stick',
    'remove|delete|clear|cancel|skip|stop|do not|don t')
}


def flags(whole,patterns):
    return any(' '+k+' ' in whole for k in patterns.split('|'))


def scope(query):
    whole=' '+' '.join(tokenize(query))+' '
    return {task:tuple(flags(whole,q) for q in patterns) for task,patterns in GROUPS.items()}


def decide(scores,gates,enabled):
    j=select(scores)
    if j<0 or TASKS[j] not in SELECTED:
        return None
    if enabled:
        obj,act,exclude=gates[TASKS[j]]
        if exclude or not (act and obj):
            return None
    return TASKS[j]


def predict(query):
    words=tokenize(query)
    if not words:
        return {k:[None,None] for k in ('hia48','flat','sum','transformer')},0,False
    x=drive(query,load_cached())
    h,calls=state_scores(x,load_cached(),'hia48')
    flat=state_scores(x,load_cached(),'flat')[0]
    cut,w=weights()
    gates=scope(query)
    scores={'hia48':h,'flat':flat,'sum':x.sum(0),'transformer':transformer(x)}
    out={}
    for k,v in scores.items():
        z=w[-1]@features(x,v,cut)
        out[k]=[decide(z,gates,b) for b in (False,True)]
    return out,calls,bool(x.any())


if __name__=='__main__':
    result=predict(sys.argv[1])[0]['hia48'][1]
    print(json.dumps(dict(draft_task=result,authority='DENY_ALL',executed=False),sort_keys=True))
