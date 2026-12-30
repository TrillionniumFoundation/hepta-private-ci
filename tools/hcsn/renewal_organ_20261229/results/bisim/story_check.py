"""Synthetic, source-only conformance check. No corpus, annotations, or fitted models."""
from pathlib import Path
from collections import deque
import sys,json,ast,tempfile,os,hashlib
HERE=Path(__file__).resolve().parent
os.environ['TMPDIR']=tempfile.tempdir=str(HERE)
sys.path.insert(0,str(HERE))
import room_memory as mem
src=Path(sys.argv[1]).resolve()
elf=Path(sys.argv[2]).resolve()
sys.path.insert(0,str(src))
from story_cell import Cell,OWN,OB,LOC,ident,PIN
from story_weights import layout,encode,ROOMS,TOKENS
from eventfield_native import Engine,digest,require

def synthetic_pair():
    # Exercise the integer dictionary map on an exact synthetic identity codebook.
    # No lexical neural head or trained weights are loaded.
    tree=ast.parse((src/'story_organ.py').read_text())
    tree.body=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='PairCell']
    assert len(tree.body)==1
    d={'Cell':Cell,'require':require}
    exec(compile(tree,'story_organ.py','exec'),d)
    return d['PairCell'](W,engine,range(4096))

W=layout()
engine=Engine(elf)
host=Cell(W,engine)
pair=synthetic_pair()
M,J,X=map(ident,('mary','john','milk'))
assert [M,J,X]==[1,2,23]
def projection(events,separate=False,sync=False):
    """Test-only coordinate renaming or ownership extension. The original files and
    underlying HIA weights and transition kernel are never edited."""
    code=host.codes
    result=[]
    for op,d,x,g,k,t in events:
        if separate and op==code['follow']:
            assert (d,x)==(482,481);d,x=493,492
        if separate and op==code['past']:
            assert d==481;d=492
        result.append((op,d,x,g,k,t))
        if sync and op==code['give'] and d-OWN in OB:
            result.append((code['acquire'],d-OWN,x,0,0,t))
    return result
def run(story,question,separate=False,sync=False):
    seq,ids=host.encode(story,question)
    assert pair.encode(story,question)==(seq,ids)
    seq=projection(seq,separate,sync)
    state=engine.step(seq,host.field,True)
    view=list(state)
    if separate and question.lower().startswith('where was '):
        view[481*3:483*3]=view[492*3:494*3]
    answer=host.decode(question,view,ids)
    assert answer==pair.decode(question,view,ids)
    return answer,view,seq
def place(actor,room):
    return actor+" moved to the "+room+"."
def visit(actor,room):
    return 'Where was '+actor+' before the '+room+'?'

def alias_case(obj):
    # Four legal same-room gifts. Bill has zero-based node index six.
    a=[place('Brian','garden'),place('Brian','kitchen'),place('Brian','office'),
       place('Mary and John and Sandra and Daniel and Jeff and Fred and Bill and Julie','bedroom')]
    other='milk' if obj=='apple' else 'apple'
    for p,x,q in [('Mary','football','John'),('Sandra',other,'Daniel'),
                  ('Jeff','pajamas','Fred'),('Bill',obj,'Julie')]:
        a+=[p+' took the '+x+'.',p+' gave the '+x+' to '+q+'.']
    return a

def finite_model():
    actors=['Mary','John']
    rooms=['']+ROOMS[:3]
    possible=(0,*LOC[:3])
    question=visit('the milk',rooms[2])
    def transitions(state):
        a,b,x,owner,u,v=state
        for i,name in enumerate(actors):
            seat=i+1
            y=(a,b)[i];other=(b,a)[i]
            for z in range(4):
                if y==0 and z==0:continue
                phrase=place(name,rooms[z]) if z else name+' is no longer in the '+rooms[y]+'.'
                pair=[a,b];pair[i]=z
                yield 'move' if z else 'unknown',phrase,(*pair,z if owner==seat else x,owner)
            if y and not owner and x in (0,y):
                yield 'take',name+' took the milk.',(a,b,y,seat)
            if owner==seat and y:
                yield 'leave',name+' dropped the milk.',(a,b,y,0)
                if y==other:yield 'give',name+' gave the milk to '+actors[1-i]+'.',(a,b,y,2-i)
    source=(0,0,0,0,0,0)
    seen={source:[]};todo=deque([source])
    counts={};maxrows=0
    while todo:
        old=todo.popleft();path=seen[old]
        for kind,phrase,nxt in transitions(old):
            counts[kind]=counts.get(kind,0)+1
            a,b,x,o=nxt;u,v=mem.fixed(old[-2:],x,2)
            key=(*nxt,u,v)
            assert not o or x==(a,b)[o-1]
            script=path+[phrase]
            if key not in seen:
                seen[key]=script;todo.append(key)
            ans,y,events=run(script,question)
            maxrows=max(maxrows,len(events))
            projected=[y[3*k] for k in (M,J,X,OWN+X,481,482)]
            assert projected==[possible[a],possible[b],possible[x],o,possible[u],possible[v]]
            assert ans==rooms[v]
            assert host.decode('Where is the milk?',y,{})==rooms[x]
            for person,name in enumerate(actors,1):
                assert host.decode('What is '+name+' carrying?',y,{})==('milk' if o==person else 'nothing')
    return dict(states=len(seen),transitions=sum(counts.values()),actions=counts,
                max_prefix=max(map(len,seen.values())),largest_event_buffer=maxrows)

def gifts():
    rooms=['']+ROOMS
    fields={'same_known':0,'both_unknown':0,'one_unknown':0,'different_known':0}
    wrong=repair=followed=left=0
    for i,a in enumerate(rooms):
        for j,b in enumerate(rooms):
            story=([place('Mary',a)] if a else [])+([place('John',b)] if b else [])
            story.append('Mary took the milk.')
            query='Where is the milk?'
            t,st,_=run(story,query)
            assert t==a and st[3*(OWN+X)]==M
            story.append('Mary gave the milk to John.')
            t,st,_=run(story,query)
            corrected,sy,_=run(story,query,sync=True)
            assert t==a and st[3*(OWN+X)]==J
            assert corrected==b and sy[3*(OWN+X)]==J
            assert run(story,'What is Mary carrying?')[0]=='nothing'
            assert run(story,'What is John carrying?')[0]=='milk'
            fields[('same_known' if a else 'both_unknown') if i==j else
                   ('different_known' if a and b else 'one_unknown')]+=1
            wrong+=int(t!=b);repair+=int(corrected==b)
            assert run(story+[place('Mary','school')],query)[0]==a
            assert run(story+[place('John','school')],query)[0]=='school'
            followed+=1
            assert run(story+['John dropped the milk.',place('John','school')],query)[0]==b
            left+=1
    # Opposite labels for the delayed history of the same object.
    a=[place('Mary','garden'),place('John','kitchen'),'Mary took the milk.',
       'Mary gave the milk to John.',place('John','office')]
    q=visit('the milk','office')
    assert run(a,q)[0]=='garden' and run(a,q,sync=True)[0]=='kitchen'
    invalid=[place('Mary','garden'),place('John','kitchen'),
             'Mary took the milk.','John dropped the milk.']
    assert run(invalid,'Where is the milk?')[0]=='kitchen'
    assert run(invalid,'What is Mary carrying?')[0]=='nothing'
    return dict(states=fields,mismatch_with_immediate_receiver=wrong,
           receiver_sync_equal=repair,after_receiver_move=followed,after_leave_and_move=left,
           past_even_after_move=['garden','kitchen'],nonowner_drop_accepted=True)

def aliases():
    people='Mary John Sandra Daniel Jeff Fred Bill Julie'.split()
    objects=[TOKENS[k] for k in OB]
    witness=[]
    prefix=[place(' and '.join(people),'bedroom')]
    for i in range(0,8,2):
        giver,receiver=people[i:i+2]
        prefix+=[giver+' took the football.',giver+' gave the football to '+receiver+'.',
                 receiver+' dropped the football.']
    total=0
    for u,giver in enumerate(people):
        receiver=people[(u+1)%8]
        for j,obj in enumerate(objects):
            for current in ('kitchen','office'):
                story=[place('Brian','garden'),place('Brian','kitchen')]
                if current=='office':story.append(place('Brian','office'))
                story+=prefix+[giver+' took the '+obj+'.',giver+' gave the '+obj+' to '+receiver+'.']
                q=visit('Brian','kitchen')
                ans,y,stream=run(story,q)
                sep,sy,_=run(story,q,True)
                assert sep=='garden'
                assert run(story,'Who did '+giver+' give the '+obj+' to?')[0]==receiver
                addr=456+4*u+j
                assert any(t[0]==host.codes['pair'] and t[1]==addr and t[2]==ident(receiver.lower()) for t in stream)
                if ans!='garden':
                    witness.append(dict(u=u,j=j,addr=addr,current=current,actual=ans))
                total+=1
    assert [(r['addr'],r['current'])for r in witness]==[(481,'kitchen'),(482,'office')]
    for obj in ('apple','milk'):
        a=alias_case(obj)
        if obj=='milk':del a[2]
        q=visit('Brian','kitchen')
        assert run(a,q)[0]=='Julie' and run(a,q,True)[0]=='garden'
    return dict(cases=total,alias_failures=witness,after_relocation_failures=0,
                minimal_distinct_pair_examples=2)

def edge_cases():
    a=place('Mary','garden');b=place('Mary','kitchen');c=place('Mary','office')
    missing='Mary is no longer in the garden.'
    h=visit('Mary','kitchen')
    examples=[('initial',[b],h,''),('repeat',[a,b,b],h,'garden'),
        ('return',[a,b,c,b],h,'office'),('unknown',[a,missing,b],h,'garden'),
        ('away',[a,b,c],h,'garden'),('stale_negative',[a,'Mary is not in the kitchen.'],'Where is Mary?',''),
        ('choice',['Mary is either in the garden or the kitchen.'],'Where is Mary?','garden'),
        ('maybe',['Mary is either in the garden or the kitchen.'],'Is Mary in the kitchen?','maybe'),
        ('concurrent1',['Morning '+a,'Morning '+b],'Where is Mary?','kitchen'),
        ('concurrent2',['Morning '+b,'Morning '+a],'Where is Mary?','garden'),
        ('compound',['Mary moved to the kitchen and John moved to the garden.'],'Where is John?','kitchen'),
        ('multiroom',['Mary moved to the garden and then to the kitchen.'],h,'')]
    outcomes={}
    for tag,story,q,expected in examples:
        reply,_,_=run(story,q);assert reply==expected,(tag,reply)
        outcomes[tag]=reply
    _,state,_=run([a,b,b],h)
    # Same value never refreshes previous-value or last-change timestamp.
    assert state[3*M:3*M+3]==[ident('kitchen'),ident('garden'),2]
    assert state[3*482:3*482+3]==[ident('garden'),0,2]
    # Independent repositionings commute on positions, but not on the pronoun cache.
    s=[place('Mary','garden'),place('John','office')]
    assert run(s,'Where is Mary?')[0]==run(s[::-1],'Where is Mary?')[0]=='garden'
    later=['She moved to the kitchen.']
    assert run(s+later,'Where is Mary?')[0]=='garden'
    assert run(s[::-1]+later,'Where is Mary?')[0]=='kitchen'
    # A simultaneous gift and the receiver's departure have order-specific results.
    initial=[place('Mary and John','garden'),'Mary took the milk.']
    give='Mary gave the milk to John.';depart=place('John','office')
    query='Where is the milk?'
    assert run(initial+[give,depart],query)[0]=='office'
    assert run(initial+[depart,give],query)[0]=='garden'
    outcomes['gift_then_depart']='office';outcomes['depart_then_gift']='garden'
    return outcomes


def main():
    pins={"story_cell.py":"364e34b45c157390b7a4804b13453de42b9ccdd0c1c168f88ff7620d2025ec40","story_organ.py":"be88ebf2466a78fb6b29bfc73266119a226a2c69099e2ae07f434999a6da7269","story_weights.py":"81cb78131249a0fbd65a1c1a821272487dd004cca4455de3056b366f83a4ff52","story_self.py":"7e72f75038682656550838ea4456f361df742f402ac7c61c74ca95f6331be04b","eventfield_build.py":"451c9ad2fe18ba701ffc76d13b54c6793446eaeb69bc380bb816ba53ccdfef7b","eventfield_native.py":"8eb88a3b6b84d733a541a887ff248377e9dc1d5978801f34a1ad09b9cd93a61a","eventfield.hepta":"002d4eebfae516ae6e3bf41d257881b0455ce0c91ca3bc56d5299e783d808505"}
    assert all(digest((src/k).read_bytes())==v for k,v in pins.items())
    assert digest(encode(W))==PIN
    result=dict(scope='Synthetic derivations and generated input only',source=pins,elf=digest(elf.read_bytes()),
        weights=PIN,integer_codebook_identity=True,perceptual_head_loaded=False)
    result['edge_cases']=edge_cases()
    print('edges',result['edge_cases'],flush=True)
    result['aliases']=aliases()
    print('aliases',result['aliases'],flush=True)
    result['gifts']=gifts()
    print('gifts',result['gifts'],flush=True)
    result['finite']=finite_model()
    result['memory']=mem.verify()
    result['native_calls']=engine.calls
    result['event_rows']=engine.rows
    result['helpers']={p.name:digest(p.read_bytes()) for p in (Path(__file__),HERE/'room_memory.py')}
    print(json.dumps(result,sort_keys=True))
    (HERE/'story_evidence.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
