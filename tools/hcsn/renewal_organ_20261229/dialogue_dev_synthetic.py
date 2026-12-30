"""Synthetic in-memory checks. This script has no corpus or prediction-directory inputs."""
from math import comb
import json
import dialogue_dev_score as m


def check(ok):
    if not ok:
        raise AssertionError("synthetic check")


def rejects(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("negative control accepted")


def turn(key,slots=None,text="synthetic",spans=None):
    service,intent=key.split(".")
    return dict(speaker="USER",utterance=text,frames=[dict(service=service,
        slots=spans or [],state=dict(active_intent=intent,slot_values=slots or {}))])


def row(old,new,code=0):
    guard=old if (old,new) in m.VETO else new
    return bytes([0,0,2,1,old,old,new,1,code,guard])


def test():
    tree,listing=m.metadata()
    mapping=m.contract()
    check(len(m.plan(listing))==20 and len(m.plan(listing,'test'))==34)
    check(len(mapping["mappings"])==30 and tree["sha"]==m.COMMIT)
    for k,v in mapping["mappings"].items():
        ref=m.reference(turn(k),mapping)
        check(ref['seven'][1]==v['primary7'] and ref['sixty_four'][1]==v['primary64'])
    weather=turn('Weather_1.GetWeather',{'date':['synthetic']},'Today!',[
        {'slot':'date','start':0,'exclusive_end':5}])
    restaurant=turn('Restaurants_2.ReserveRestaurant',{'number_of_seats':['3']})
    check(m.reference(restaurant,mapping)['field']==('party',3))
    check(m.reference(weather,mapping)['field']==('weather_relative',26))
    check(m.reference(turn('Weather_1.GetWeather',{'date':['today','tomorrow']}),mapping)
          ['field']==('other_date',None))
    mixed=dict(frames=restaurant['frames']+weather['frames'])
    check(m.reference(mixed,mapping)=={'scope':'multi'})
    check(m.reference(dict(frames=[]),mapping)=={'scope':'none'})
    a=turn('Music_1.LookupSong')
    check(m.reference(a,mapping)['sixty_four']==('near',None))
    users=list(m._users([dict(turns=[dict(speaker='SYSTEM'),a,weather]),dict(turns=[restaurant])],
                        'synthetic'))
    check([first for _,first,_ in users]==[True,False,True])
    entries=[(uid,first,t['utterance']) for uid,first,t in users]
    ordered=m.digest(''.join(s[0] for s in users).encode('ascii'))
    rows=b''.join([row(u,v) for u,v in m.VETO])
    raw=json.dumps({'001':dict(uids=ordered,rows=rows.hex())}).encode()
    decoded=m.predictions(raw,{'sha256':m.digest(raw)},['001'])
    check(len(m.align(entries,decoded['001']))==3)
    rejects(lambda:m.align(entries[::-1],decoded['001']))
    rejects(lambda:m.predictions(raw,{'sha256':'wrong'},['001']))
    rejects(lambda:m.predictions(raw,{'sha256':m.digest(raw)},['002']))
    rejects(lambda:m.parse_json(b'{"a":1,"a":2}'))
    rejects(lambda:m.verify_row(rows[:9]))
    rejects(lambda:m.verify_row(list(rows[:9])+[2]))
    rejects(lambda:m.verify_row([True,*rows[1:10]]))
    rejects(lambda:m.verify_row([0,0,1,0,1,1,1,0,0,1]))
    rejects(lambda:m.verify_row([0,0,1,1,1,1,2,1,0,1]))
    m.verify_row([0,0,6,1,3,3,2,1,0,2])
    for n in range(21):
        for w in range(n+1):
            expected=sum(comb(n,i) for i in range(w,n+1))
            r=m.binomial(w,n-w)
            check(r['p_one_sided']==expected/2**n and r['p_le_0_025']==(40*expected<=2**n))
    lookup={label:key for key,label in m.TARGET64.items()}
    samples=[]
    for a,b in m.VETO:
        for gold in (a,b,63):
            key=lookup[gold]
            samples.append((True,m.text_key(str(len(samples))),row(a,b),m.reference(turn(key),mapping)))
        samples.append((True,m.text_key('OUT '+str(a)),row(a,b),{'scope':'none'}))
    out=m.evaluate(samples,set())
    for v in out['first']['all']['sixty_four']['veto'].values():
        check(v==dict(total=4,mapped=3,unscorable=1,retained_correct=1,
                      forgone_correction=1,both_wrong=1,net=0))
    check(out['first']['all']['sixty_four']['main']['accepted_strong']==0)
    check(not out['gate']['passed'])
    # Six gains and zero losses yield p=1/64. The duplicate and the prior overlap are distinct cases.
    rw=m.reference(weather,mapping)
    positive=[(True,m.text_key('s '+str(i)),row(1,63,26),rw) for i in range(6)]
    positive.extend([(True,m.text_key('S   0!'),row(1,63,26),rw),
                     (True,m.text_key('Seen!'),row(63,2,26),rw),
                     (False,m.text_key('s 0'),row(1,63,26),rw)])
    out=m.evaluate(positive,{m.text_key('SEEN')})
    check([out['first'][name]['n'] for name in m.MODES]==[8,7,7,6])
    check(out['later']['fresh_dedup']['n']==1 and out['gate']['passed'])
    check(out['first']['fresh']['fields']['weather']['joint']['sixty_four']['correct']['protected']==7)
    check(out['first']['fresh']['seven']['main']['correct']['unprotected']==7)
    check(out['first']['fresh']['seven']['main']['correct']['protected']==7)
    json.dumps(out,allow_nan=False)
    print(json.dumps(dict(synthetic=True,dialogue_files_read=0,service_intents=30,
                          sign_test_vectors=231,all_checks_passed=True),sort_keys=True))


if __name__=='__main__':
    test()
