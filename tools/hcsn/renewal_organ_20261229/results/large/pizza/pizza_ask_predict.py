"""No labelled item or simulated source code. Only isolated request/reply pipes."""
from pathlib import Path
import sys,json,hashlib,functools
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import pizza_panel_control as c
import pizza_ask as ask
PLAN='ec60c14c3e8190d77c6cef18056ed57d04448d6cecd85cc0c1c433126b98cad9'
def send(x):
    sys.stdout.write(json.dumps(x,separators=(',',':'))+'\n');sys.stdout.flush()
def receive():return json.loads(sys.stdin.readline())
def ask_once(request):
    send(['ask',request])
    return receive()
def run(deps):
    plan=c.read(ROOT/'pizza_ask_plan.json',PLAN)
    for name,oid in plan['source'].items():
        if c.sha((ROOT/name).read_bytes())!=oid:raise ValueError('pin')
    c.demand(ask.proof()==plan['proof'])
    W=c.s.weights();lex=c.s.lexicon()
    engine=c.h.Engine(deps)
    @functools.lru_cache(maxsize=8192)
    def apply(text,focus,code):
        # Function memoization on the actual numerical role and literal payload. No task IDs or world keys.
        orig=c.m.lex(text,lex)
        c.demand((focus,)not in lex)
        rows=[];count=0
        for e,p in orig:
            if p==(focus,):
                c.demand(e==0)
                e=c.s.route(c.np.asarray(c.a.bits(code),dtype='<f4'))
                count+=1
            rows.append((e,p))
        c.demand(count==1)
        top=c.h.batch(engine,[rows],W)[0]
        c.demand(top==c.s.streams([rows],lambda ids:W[ids])[0])
        v=c.read_signal(dict(text=text,focus=focus),c.trace(rows,W),top)
        c.demand(v==[c.NAMES[code],focus.upper()])
        c.demand(c.m.lex(text,lex)==orig)
        return code
    total=0
    while True:
        event=receive()
        if event is None:break
        policy,item=event
        result,stats=ask.run(item,ask_once,policy)
        if result:
            result=apply(item['text'],item['focus'],result)
        send(['finish',[result,stats]])
        total+=1
    send(dict(plan=PLAN,logic=c.sha(Path(__file__).read_bytes()),calls=total,control=c.sha(W.tobytes()),
              applied=apply.cache_info()._asdict(),hia=engine.details()))
if __name__=='__main__':run(sys.argv[1])
