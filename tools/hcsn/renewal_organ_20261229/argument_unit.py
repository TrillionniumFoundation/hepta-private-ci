"""Constructed regression cases only. Does not read dialogue data or execute service requests."""
from hashlib import sha256
import itertools
import json
from pathlib import Path
import argument_head as ah
import hia_q38 as h

YES=[
 (1,'Book a table at Pine Cafe in Seattle at 7 pm tonight for 3 people.',0,
  dict(restaurant_name='Pine Cafe',location='Seattle',time='7 pm',number_of_seats='3',date='tonight')),
 (1,'Please reserve a table at Red Oak in Honolulu at 18:30 for 2.',0,
  dict(restaurant_name='Red Oak',location='Honolulu',time='18:30',number_of_seats='2')),
 (2,'What is the weather like in New York for tomorrow?',1,dict(city='New York',date='tomorrow')),
 (2,'Weather for San Francisco next Saturday.',1,dict(city='San Francisco',date='next Saturday')),
 (2,'Tell me the weather in the city of San Diego on April 21st.',1,dict(city='San Diego',date='April 21st')),
 (2,'Will it be raining in Vancouver?',1,dict(city='Vancouver')),
 (2,"Boston's weather this weekend?",1,dict(city='Boston',date='this weekend')),
 (2,"What's the weather going to be like in Portland on Friday?",1,dict(city='Portland',date='Friday')),
 (3,'Play the song Paper Moon by Leo Brown in the Kitchen.',2,dict(track='Paper Moon',artist='Leo Brown',device='Kitchen')),
 (3,'Please play "Lanterns".',2,dict(track='Lanterns')),
 (5,'Find pop songs by Robin Wells.',3,dict(genre='pop',artist='Robin Wells')),
 (5,'I want some music by Jamie West from 2011.',3,dict(artist='Jamie West',year='2011')),
 (5,'Find horror movies online starring Taylor Day.',4,dict(genre='horror',starring='Taylor Day')),
 (5,'Find comedy films online.',4,dict(genre='comedy')),
 (5,'Recommend movies directed by Lee Green.',5,dict(directed_by='Lee Green')),
 (5,'Suggest films starring Rowan Shaw.',5,dict(cast='Rowan Shaw')),
 (6,'What are the showtimes for Glass Canyon in Austin tomorrow?',6,
  dict(movie_name='Glass Canyon',location='Austin',show_date='tomorrow')),
 (6,'When is the movie Glass Canyon playing in Boston on Sunday?',6,
  dict(movie_name='Glass Canyon',location='Boston',show_date='Sunday')),
]
NO=[
 (2,'Please check weather in Boston in London.'),
 (2,'Never mind the weather for London.'),
 (2,'What is the weather for Saturday in my city?'),
 (2,'Is it sunny in Paris or Berlin today?'),
 (2,'What is the weather in Boston on Friday and Saturday?'),
 (2,'Weather in Chicago Monday tomorrow.'),
 (2,'Please do not tell me the weather in Denver.'),
 (2,'If I wanted to know the weather in Oslo?'),
 (2,'Weather in Springfield, Illinois.'),
 (2,'Weather forecast for next week.'),
 (2,'Will it rain here tomorrow?'),
 (2,'Weather for Atlanta. Find a movie.'),
 (1,'Reserve a table at Pine Cafe in Seattle.'),
 (1,'Book a table in Seattle at 6 pm.'),
 (1,'Cancel the reservation at Pine Cafe in Seattle at 7 pm.'),
 (1,'Book a table at Pine Cafe in Seattle at 7 pm at 8 pm.'),
 (1,'Book a table at Pine Cafe in Seattle at 7 pm for 8.'),
 (1,'Book a table at the same restaurant at 7 pm.'),
 (1,'Please book a flight for Miami at 5 pm.'),
 (3,'Play that one.'),
 (3,'Play the song Lanterns in the Kitchen on the Patio.'),
 (3,'Do not play the song Lanterns.'),
 (3,'Play some music.'),
 (5,'Find movies.'),
 (5,'Find comedy movies.'),
 (5,'Find comedy horror movies online.'),
 (5,'Find some music.'),
 (5,'Find music by my favorite singer.'),
 (5,'Find online movies with Robin Wells.'),
 (5,'Find songs by Ron Lane and movies directed by Ava Oak.'),
 (6,'When is the movie Glass Canyon playing in Boston?'),
 (6,'Showtimes for Glass Canyon tomorrow?'),
 (6,'Showtimes for Glass Canyon in Denver and Miami on Monday.'),
 (6,'Buy tickets for the movie Glass Canyon in Boston tomorrow.'),
 (4,'Find horror movies online.'),
 (0,'Weather for Berlin.'),
 (True,'Book a table at Red Oak in Austin at 5 pm.'),
 (2,'Weather for Denver\nTomorrow.'),
 (2,None),
]


def require(v,name):
    if not v:
        raise ValueError(name)


def fixture(engine):
    for i,(k,s,r,d) in enumerate(YES):
        got=ah.propose(s,k,engine)
        require(got==dict(service=ah.ROUTES[r][0],method=ah.ROUTES[r][1],parameters=d),'positive %d'%i)
        require(all(v in s for v in got['parameters'].values()),'literal evidence')
    for i,(k,s) in enumerate(NO):
        require(ah.propose(s,k,engine) is None,'negative %d'%i)


def circuit(engine):
    probes=0
    for i,(service,method,cls,required) in enumerate(ah.ROUTES):
        slots=required or ('genre',)
        for bits in itertools.product((0,1),repeat=len(slots)):
            values={k:'x' for k,b in zip(slots,bits) if b}
            for k in range(7):
                got=ah._choose(k,{i:values},engine)
                require((got is not None)==(cls==k and all(bits)),'truth table')
                probes+=1
    require(ah._choose(5,{3:{'genre':'x'},4:{'genre':'x'}},engine) is None,'conflict')
    require(ah._choose(5,{},engine) is None,'empty')
    return probes+2


def run():
    out={}
    for engine in (h.CarryNative(),h.CarryAssembly()):
        fixture(engine)
        after=engine.calls
        n=circuit(engine)
        out[engine.backend]=dict(positive=len(YES),defer=len(NO),truth_and_conflict=n,
                                  lexical_hia_calls=after,circuit_hia_calls=engine.calls-after)
    out['code_sha256']=sha256(Path(ah.__file__).read_bytes()).hexdigest()
    out['unit_sha256']=sha256(Path(__file__).read_bytes()).hexdigest()
    out['weights_sha256']=sha256(json.dumps(ah.WEIGHTS,separators=(',',':')).encode()).hexdigest()
    return out


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True,indent=2))
