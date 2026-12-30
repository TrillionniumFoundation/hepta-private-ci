"""Compile the fixed turn_policy numeric controller to HIA Core v9. No string or I/O primitives."""
import hia_action as h

Q=8192
NONE=1440
MODES=("theta","single","recent","never")
INITIAL=(0,0,0,0,0,0,0,0,NONE)
OUT=23
SLOTS=16
BLOCK=64


class Code:
    def __init__(self):
        self.inputs=[]
        self.ops=[]
        self.consts={}
        self.z=self.k(0)
        self.one=self.k(1)

    def emit(self,kind,*args,**attrs):
        name="r"+str(len(self.ops))
        tag="bool" if kind.startswith(("bool.","compare.")) else "i64"
        self.ops.append(dict(op=kind,args=list(args),out=[h._typed(name,tag)],attrs=attrs))
        return name

    def k(self,x):
        if x not in self.consts:
            self.consts[x]=self.emit("const",value=x)
        return self.consts[x]

    def call(self,name,args,n):
        out=["r%d_%d"%(len(self.ops),i) for i in range(n)]
        self.ops.append(dict(op="call",args=args,attrs=dict(function=name),
                             out=[h._typed(k) for k in out]))
        return out

    def input(self,limit=None):
        name="x"+str(len(self.inputs))
        self.inputs.append(name)
        return name if limit is None else self.emit("call",name,function="check"+str(limit))

    def choose(self,b,x,y):
        return self.emit("select",b,x,y)

    def ge(self,x,y):
        return self.emit("compare.ge",x,y)

    def gt(self,x,y):
        return self.emit("compare.gt",x,y)

    def eq(self,x,y):
        return self.emit("compare.eq",x,y)

    def bit(self,test):
        return self.choose(test,self.one,self.z)

    def on(self,x):
        return self.gt(x,self.z)

    def neg(self,test):
        return self.eq(self.bit(test),self.z)

    def all(self,*tests):
        head,*tail=tests
        for t in tail:
            head=self.emit("bool.and",head,t)
        return head

    def any(self,*tests):
        head,*tail=tests
        for t in tail:
            head=self.emit("bool.or",head,t)
        return head

    def add(self,x,y):
        return self.emit("int.add.checked",x,y)

    def total(self,terms):
        out=self.z
        for t in terms:
            out=self.add(out,t)
        return out

    def fn(self,name,outs):
        return h._function(name,self.inputs,self.ops,outs)


def check(limit):
    c=Code()
    x=c.input()
    ok=c.all(c.ge(x,c.z),c.ge(c.k(limit),x))
    args=[h._typed(x)]
    term={"op":"branch","cond":ok,"then":dict(target="ok",args=[x]),"else":dict(target="bad",args=[])}
    blocks=[dict(id="entry",params=args,ops=c.ops,term=term),
            dict(id="ok",params=[h._typed("y")],ops=[],term=dict(op="ret",values=["y"])),
            dict(id="bad",params=[],ops=[],term=dict(op="trap",code="bounds"))]
    return dict(name="check"+str(limit),params=args,returns=["i64"],effects=["trap"],entry="entry",blocks=blocks)


def step():
    c=Code()
    old=[c.input(Q) for _ in range(3)]
    pulse=c.input(1)
    u=c.emit("int.mul.checked",pulse,c.k(Q))
    out=[]
    for a,x in zip((8,14,11),old,strict=True):
        total=c.total([c.emit("int.mul.checked",c.k(a),x),
                       c.emit("int.mul.checked",c.k(16-a),u),c.k(8)])
        out.append(c.emit("int.div.checked",total,c.k(16)))
    return c.fn("step",out)


def recall():
    c=Code()
    x,y,z=[c.input(Q) for _ in range(3)]
    mode,live=c.input(3),c.input(1)
    dual=c.bit(c.ge(c.add(x,y),c.k(1024)))
    single=c.bit(c.ge(z,c.k(512)))
    value=c.choose(c.eq(mode,c.k(2)),live,c.choose(c.eq(mode,c.one),single,dual))
    return c.fn("recall",[value])


def permits():
    c=Code()
    total=c.total([c.input(1) for _ in range(8)])
    return c.fn("permits",[c.bit(c.ge(total,c.k(8)))])


def boundary():
    c=Code()
    result=[]
    for _ in range(BLOCK):
        state=[c.input() for _ in range(3)]
        sticky=c.input()
        bits=[c.input() for _ in range(8)]
        for pulse in (c.z,c.one):
            result+=c.call("step",state+[pulse],3)
        for mode in range(4):
            result+=c.call("recall",state+[c.k(mode),sticky],1)
        result+=c.call("permits",bits,1)
    return c.fn("boundary",result)


def turn(keys,w):
    c=Code()
    K,F,A,O,NOT=c.k,c.choose,c.all,c.any,c.neg
    eq,on,bit=c.eq,c.on,c.bit
    z,one,two,three,none=c.z,c.one,K(2),K(3),K(NONE)
    old=[c.input(x) for x in (Q,Q,Q,1,1,1,1,3,NONE)]
    status=old[:3]
    pending,live,done,offered=map(on,old[3:7])
    target,bound=old[7:]
    mode,domain=c.input(3),c.input(1)
    user,question,firm,ambiguous,bonus,emphasis=[on(c.input(1)) for _ in range(6)]
    minute=c.input(NONE)
    hits=[c.input(1) for _ in w]
    score={name:c.total(c.emit("int.mul.checked",hits[i],K(row[j]))
                        for i,row in enumerate(w) if row[j]) for j,name in enumerate(keys)}
    v={k:on(x) for k,x in score.items()}
    cal,alarm=score["cal_anchor"],score["clock_anchor"]
    direct=c.ge(F(on(domain),cal,alarm),K(8))
    other=c.ge(F(on(domain),alarm,cal),K(8))
    attached=c.call("recall",status+[mode,old[4]],1)[0]
    yes=A(v["consent"],NOT(v["danger"]),NOT(v["unsure"]))
    no=O(v["danger"],v["no"])
    conflict=A(NOT(direct),O(other,A(v["service_switch"],NOT(pending))))
    active=A(O(direct,on(attached)),NOT(conflict))
    has=c.gt(none,minute)
    # Two candidates with minimum 3 and integral gap 1. The winner must strictly outrank its peer.
    add=c.add(F(v["create"],K(5),z),score["new_set"])
    get=c.add(score["ask_time"],F(bonus,K(10),z))
    get=c.add(get,F(A(on(get),NOT(v["new_set"])),K(6),z))
    get=c.add(get,F(A(on(get),emphasis),K(12),z))
    pref=F(A(c.ge(add,three),c.gt(add,get)),one,F(A(c.ge(get,three),c.gt(get,add)),two,z))
    def halfday(x):
        return F(c.ge(x,K(720)),c.emit("int.sub.checked",x,K(720)),x)
    def bind(previous):
        preserve=A(NOT(firm),c.gt(none,previous),eq(halfday(previous),halfday(minute)))
        return F(has,F(preserve,previous,minute),previous)

    # System proposal.
    offer=A(v["offer"],NOT(v["echo"]),NOT(A(has,v["copula"])))
    guess=F(A(eq(pref,z),has,v["confirm"]),one,pref)
    sys_target=F(A(direct,eq(target,z)),guess,target)
    sys_target=F(A(direct,v["new_set"],NOT(v["ask_time"])),one,sys_target)
    marks=O(v["echo"],v["copula"],v["confirm"])
    sys_done=O(done,A(v["done"],NOT(O(marks,question))))
    ask=O(marks,A(question,has,NOT(v["prompt"])))
    sys_pending=A(eq(sys_target,one),ask,NOT(ambiguous),NOT(sys_done),NOT(offer),
                  O(has,A(v["echo"],c.gt(none,bound))))
    sys_time=F(sys_pending,bind(bound),bound)
    sys_offered=A(offer,direct,NOT(sys_done))

    # User reply. Compute gate before writing done or the recurrent state.
    reply=F(pending,F(yes,one,F(no,two,z)),z)
    start=A(direct,NOT(pending),NOT(no))
    fresh=A(start,done,on(pref))
    previous=F(fresh,none,bound)
    usr_done=A(done,NOT(fresh),NOT(A(offered,yes)))
    proposed=F(on(pref),pref,F(O(has,eq(target,z)),one,target))
    intent=F(start,proposed,target)
    intent=F(A(offered,yes,NOT(O(eq(intent,one),eq(intent,two)))),one,intent)
    intent=F(A(offered,no,NOT(direct)),three,intent)
    intent=F(eq(intent,z),F(O(has,yes),one,three),intent)
    intent=F(A(usr_done,NOT(direct),no),three,intent)
    setting=eq(intent,one)
    usr_time=F(setting,bind(previous),none)
    corrected=A(c.gt(none,previous),c.gt(none,usr_time),NOT(eq(previous,usr_time)),has,NOT(usr_done))
    reply=F(A(pending,corrected),two,reply)
    evaluate=A(active,user)
    evidence=[setting,c.gt(none,usr_time),pending,eq(reply,one),NOT(corrected),NOT(ambiguous),
              NOT(usr_done),A(NOT(v["unsure"]),NOT(no))]
    bits=[bit(A(evaluate,b)) for b in evidence]
    allow=on(c.call("permits",bits,1)[0])
    commit=A(allow,NOT(eq(mode,three)))
    user_drive=A(user,setting,O(has,commit))
    pulse=bit(A(active,O(direct,user_drive,A(NOT(user),sys_pending))))
    step_out=c.call("step",status+[pulse],3)
    next_state=step_out+[bit(A(NOT(user),sys_pending)),one,
                         F(user,bit(O(usr_done,commit)),bit(sys_done)),bit(A(NOT(user),sys_offered)),
                         F(user,intent,sys_target),F(user,usr_time,sys_time)]
    next_state=[F(active,x,K(init)) for x,init in zip(next_state,INITIAL,strict=True)]
    out=next_state+[attached,F(evaluate,reply,z),bit(A(evaluate,corrected)),bit(commit)]+bits+[bit(active),pulse]
    if len(out)!=OUT:
        raise ValueError("arity")
    return c.fn("turn",out)


def stream(width):
    c=Code()
    state=[c.input() for _ in INITIAL]
    out=[]
    for _ in range(SLOTS):
        reset=c.on(c.input(1))
        state=[c.choose(reset,c.k(init),x) for x,init in zip(state,INITIAL,strict=True)]
        args=[c.input() for _ in range(9+width)]
        row=c.call("turn",state+args,OUT)
        out+=row
        state=row[:9]
    return c.fn("stream",out)


def graph(keys,weights,probes=False):
    base=[check(x) for x in (1,3,Q,NONE)]+[step(),recall(),permits()]
    extra=[boundary()] if probes else [turn(keys,weights),stream(len(weights))]
    return dict(schema=h.SCHEMA_V9,module="turn_boundary" if probes else "turn",
                exports=["step","recall","permits"]+[fn["name"] for fn in extra],functions=base+extra)
