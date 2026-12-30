"""Direct English command routing weights. No corpus, fitting or optimizer.
The 7 destinations are intents. This classifier cannot authorize an action.
"""
from hashlib import sha1,sha256
from pathlib import Path
import argparse
import json
import os
import re
import numpy as np
import forge
import batched
from hia_q38 import CarryNative, Q, S

BASE=Path(__file__).resolve().parent
PRESET='0.1B'
SRC='monologg/JointBERT@00324f60dda4a491b2913bc3065ae93966caea3f:data/snips/test'
GIT={'seq.in':'2ab04b8803900b6d9f8a92fd3ebb8a5803d2a78d',
     'label':'b86c4e060ff09fc8a44441a7895194bef577b415'}
NAMES=('AddToPlaylist','BookRestaurant','GetWeather','PlayMusic',
       'RateBook','SearchCreativeWork','SearchScreeningEvent')
# Spaces separate independent features. Underscore joins an ordered phrase.
# First fourteen input channels are unigram / phrase accumulators. Other
# channels remain available to different cells and cannot vote here.
ROWS=(
    ((21,'add adding include insert append'),(8,'put place save'),
     (3,'playlist playlists'),(1,'my'),
     (12,'to_my to_the_playlist into_my on_my_playlist in_my_playlist')),
    ((21,'restaurant restaurants reservation reservations reserve table dine dinner lunch brunch breakfast seating eat cuisine'),
     (9,'cafe bistro pub steakhouse diner pizzeria brasserie gastropub food sushi bar cafeteria taverna trattoria bakery'),
     (6,'book booking dining'),(3,'people persons party person seats'),
     (13,'book_a_table book_me_a_table book_for table_for reservation_for spot_for party_of for_two eat_at for_dinner seats_for')),
    ((24,'weather forecast temperature temperatures rain rains rainy raining cloudy wind windy sunny sunshine snow snowy snowing storm warm hot cold freezing humid humidity foggy chilly degrees hail thunderstorm sleet blizzard overcast'),
     (9,'outside umbrella jacket sweater colder warmer heat cool thunderstorms skies clouds clear precipitation'),
     (3,'tomorrow today weekend week day morning tonight afternoon'),
     (8,'will_it is_it going_to_be like_in need_an_umbrella right_now_in')),
    ((14,'play listen hear shuffle listening streaming stream'),
     (9,'spotify pandora itunes music rock jazz pop rap classical blues techno reggae metal edm folk hiphop'),
     (5,'playlist track artist songs band genre'),
     (3,'song album soundtrack radio'),
     (11,'put_on turn_on listen_to start_playing some_music hip_hop music_by')),
    ((21,'rate rating rated stars star points score ratings give'),
     (7,'review mark rank'),
     (4,'book books novel novels series textbook chronicle saga volume'),
     (14,'out_of this_book my_rating this_novel for_this_book')),
    ((8,'search find locate look pull show see get want'),
     (9,'painting artwork poster photograph picture drawing sculpture poem saga novel game tv trailer'),
     (4,'movie film album song television show book video track soundtrack'),
     (6,'look_for search_for find_me show_me get_me look_up information_about')),
    ((21,'screenings screening showtimes showtime cinema cinemas theater theaters theatre theatres playing showing showings screened airs matinee schedules'),
     (8,'tickets timings times nearest nearby closest schedule'),
     (4,'movies films movie film animated tonight'),
     (13,'where_can_i_watch what_time movie_times is_playing is_showing when_is what_movies what_films which_movies which_films can_i_see in_theaters on_screen'))
)
WEAK=('add','restaurant','weather','play','rate','find','cinema')
# A small tie convention favors generic content retrieval over side-effectful tasks.
PRIORITY=np.array([5,6,2,3,1,4,0])
Z=(0,)*20
HALF=tuple((i,i+14,S//2,S//2,0) for i in range(14))+((0,)*5,)*6
SUM=tuple((i,i+7,S//2,S//2,0) for i in range(7))+((0,)*5,)*13


def sha(x):
    return sha256(x).hexdigest()


def fixture(path):
    data=path.read_bytes()
    if sha1(b'blob %d\0'%len(data)+data).hexdigest()!=GIT[path.name]:
        raise ValueError('unexpected test data')
    return data.decode('utf8').splitlines()


def lexicon():
    items={}
    for i,groups in enumerate(ROWS):
        for strength,words in groups:
            for word in words.split():
                key=tuple(word.split('_'))
                row=items.setdefault(key,np.zeros(14,dtype='u1'))
                col=i+7*(len(key)>1)
                row[col]=max(int(row[col]),strength)
    keys=sorted(items)
    return keys,np.stack([items[k] for k in keys])


def encode(lines,keys,w):
    positions={k:j for j,k in enumerate(keys)}
    maximum=max(map(len,keys))
    counts=np.zeros((len(lines),2,len(keys)),dtype='<i4')
    weak=np.zeros((len(lines),7),dtype='<i4')
    for i,line in enumerate(lines):
        tokens=re.findall(r"[a-z0-9]+",line.casefold())
        weak[i]=[int(word in tokens) for word in WEAK]
        for start in range(len(tokens)):
            for end in range(start+1,min(start+maximum,len(tokens))+1):
                j=positions.get(tuple(tokens[start:end]))
                if j is not None:
                    counts[i,int(2*start>=len(tokens)),j]=1
    x=np.zeros((len(lines),2,32),dtype='<f4')
    x[:,:,:14]=np.minimum(counts@w.astype('i4'),31)/32.
    return x,weak


def argmax(scores):
    return PRIORITY[scores[:,PRIORITY].argmax(1)]


def dense(root,x,decoder):
    folder=root/PRESET
    manifest=folder/'manifest.json'
    m=json.loads(manifest.read_text())
    if m['source']!=forge.pin() or forge.sha(manifest)!=forge.sha(BASE/'weights'/f'{PRESET}.json'):
        raise ValueError('unverified parent')
    cfg=forge.program.config_for(PRESET)
    used=set()
    def read(n):
        p=folder/(n+'.npy')
        if forge.sha(p)!=m['tensors'][n]['sha256']:
            raise ValueError(n)
        used.add(n)
        return np.load(p,allow_pickle=False)
    u=read('input_projection.weight')
    if not np.array_equal(decoder,64./cfg.width*u.T[:14]):
        raise ValueError('decoder')
    z=batched.linear(x,u,read('input_projection.bias'))
    for i in range(cfg.layers):
        w={site+'.'+t:read(f'blocks.{i}.{site}.{t}') for site in ('drive','time','gate','out')
           for t in ('weight','bias')}
        z=batched.layer(z,w,cfg)
    if used!=set(m['tensors'])-{'ink.weight'}:
        raise ValueError('incomplete execution')
    return (z.reshape(-1,cfg.width)@decoder.T).reshape(-1,2,14)


def hia(decoded):
    engine=CarryNative()
    # Declared channel alphabet is the integer lattice 0..31 divided by 32.
    if not np.isfinite(decoded).all():
        raise ValueError('nonfinite')
    raw=np.rint(decoded.astype('f8')*32)
    if raw.min()<0 or raw.max()>31:
        raise ValueError('domain')
    trace=[]
    for row in (raw.astype('i8')*(Q//32)).reshape(-1,28).tolist():
        u,r=engine.step(row+[0]*4,HALF,Z)
        v,t=engine.step(u+(0,)*12,SUM,Z)
        if any(r) or any(t):
            raise ValueError('expected exact arithmetic')
        trace.append(v[:7])
    ref=raw.astype('i8').reshape(-1,2,2,7).sum(axis=(1,2))
    if not np.array_equal(np.array(trace),ref*(Q//128)):
        raise ValueError('sum mismatch')
    return np.asarray(trace)//(Q//128),engine.calls


def run(root,source,out):
    out.mkdir(exist_ok=False,parents=True)
    keys,w=lexicon()
    m=BASE/'weights'/f'{PRESET}.json'
    d=1024
    basis=forge.Body(PRESET).basis
    decoder=np.asarray((8./np.sqrt(d))*basis[:,:14].T,dtype='<f4')
    target=out/'intent.npz'
    np.savez(target,tokens=np.array([' '.join(k) for k in keys]),weights=w,
             decoder=decoder,parent=np.array(forge.sha(m)),priority=PRIORITY,
             half=np.array(HALF,dtype='<i8'),combine=np.array(SUM,dtype='<i8'))
    with np.load(target,allow_pickle=False) as z:
        keys=[tuple(s.split()) for s in z['tokens']]
        w=z['weights']
        decoder=z['decoder']
        if not all(np.array_equal(z[k],v) for k,v in [('priority',PRIORITY),('half',HALF),('combine',SUM)]):
            raise ValueError('channel rules')
    # Files are written before opening the evaluation utterances.
    commands=fixture(source/'seq.in')
    x,weak=encode(commands,keys,w)
    latent=dense(root,x,decoder)
    error=float(np.max(abs(latent-x[:,:,:14])))
    scores,calls=hia(latent)
    base=(x[:,:,:14]*32).reshape(-1,2,2,7)
    if error>=1/64 or not np.array_equal(scores,base.sum(axis=(1,2))):
        raise ArithmeticError('symbol recovery')
    arms=dict(one_keyword=argmax(weak),unigram=argmax(base[:,:,0].sum(axis=1)),
              initial_event=argmax(base[:,0].sum(axis=1)),final_event=argmax(base[:,1].sum(axis=1)),
              direct=argmax(base.sum(axis=(1,2))),native=argmax(scores))
    confidence=np.diff(np.sort(scores,axis=1)[:,-2:],axis=1).ravel()
    accept=(confidence>=3)&(scores.max(axis=1)>=10)
    blind=out/'blind.json'
    with blind.open('x') as f:
        json.dump(dict(predictions={k:v.tolist() for k,v in arms.items()},
                       accept=np.where(accept)[0].tolist()),f,separators=(',',':'))
        f.flush()
        os.fsync(f.fileno())
    # Only the evaluator reads gold intents.
    y=np.array([NAMES.index(s) for s in fixture(source/'label')])
    if len(y)!=len(commands):
        raise ValueError('row count')
    def summary(a):
        matrix=np.zeros((7,7),dtype='i8')
        np.add.at(matrix,(y,a),1)
        f1=2*matrix.diagonal()/np.maximum(1,matrix.sum(0)+matrix.sum(1))
        return dict(correct=int((y==a).sum()),macro_f1=float(np.mean(f1)),confusion=matrix.tolist(),
                    changed_vs_native=int((a!=arms['native']).sum()))
    outdata=dict(source=SRC,git=GIT,script=forge.sha(Path(__file__)),parent=forge.sha(m),
        lexicon=len(keys),nonzero=int(np.count_nonzero(w)),weights_sha256=sha(w.tobytes()),
        decoder_shape=list(decoder.shape),decoder_sha256=sha(decoder.tobytes()),
        field_sha256=forge.sha(target),sealed_sha256=forge.sha(blind),max_error=error,
        channel_half_gap=1/64,native_calls=calls,observations=len(commands),labels=NAMES,
        unique_text=len(set(commands)),empty_scores=int((scores.max(1)==0).sum()),
        arms={k:summary(a) for k,a in arms.items()},
        selective=dict(accepted=int(accept.sum()),wrong=int((accept&(y!=arms['native'])).sum())),
        action_authority=False)
    (out/'report.json').write_text(json.dumps(outdata,indent=2)+'\n')
    print({k:v['correct'] for k,v in outdata['arms'].items()},outdata['selective'])


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('root','source','out'):
        p.add_argument(k,type=Path)
    run(**vars(p.parse_args()))
