"""280-bit action frame. Raw text and pixels, original targets and feedback are not serialized."""
import zlib
import av_bind as b
import icon_program_exact as language

check=b.require
WIDTHS=(8,20)+(3,)*7+(24,3)+(9,)*14+(3,)*10+(16,)
assert sum(WIDTHS)==248


def frame(values):
    v=0
    for x,n in zip(values,WIDTHS,strict=True):
        check(type(x)==int and 0<=x<(1<<n),"numeric field")
        v=(v<<n)|x
    v=(v<<32)|zlib.crc32(v.to_bytes(31,'big'))
    return [(v>>(5*i))&31 for i in range(55,-1,-1)]


def unframe(digits):
    check(len(digits)==56 and all(type(x)==int and x in range(32) for x in digits),"encoding")
    v=sum(x<<(5*i) for i,x in enumerate(reversed(digits)))
    check(zlib.crc32((v>>32).to_bytes(31,'big'))==v&0xffffffff,"integrity")
    v>>=32
    values=[]
    for n in reversed(WIDTHS):
        values.append(v%2**n)
        v>>=n
    return values[::-1]


def encode(e,bank,w,generation,index,pcm,pixels,program):
    signal=b.tones.analyze(pcm,bank,e)
    check(signal['accepted'] and len(signal['events'])==3,"audio")
    xy_mark,points=b.vision.scan(e,pixels,True)
    check(xy_mark in range(1,8) and len(points)==7,"board")
    tape=language.propose(program,xy_mark,e)
    check(1<=len(tape)<=10 and all(k in (1,2,3) for k in tape),"pointer grammar")
    xy=[int(x) for k in range(1,8) for x in points[k]]
    mapping=[b.projection(e,w,k) for k in range(7)]
    check(sorted(mapping)==list(range(1,8)),"complete")
    return frame([163,generation]+mapping+[signal['packet_q24'],xy_mark]+xy+tape+[0]*(10-len(tape))+[index])


def read(e,digits,generation,index):
    v=unframe(digits)
    check(v[:2]==[163,generation] and v[-1]==index,"generation or ordering")
    mapping=v[2:9]
    check(sorted(mapping)==list(range(1,8)),"permutation")
    w=b.compile_rows(dict(enumerate(mapping)))
    seq=b.tones.unpack(v[9])
    check(len(seq)==3 and all(x in range(7) for x,d in seq),"symbols")
    check(1<=v[10]<=7,"highlight")
    points=list(zip(v[11:25:2],v[12:25:2]))
    check(len(set(points))==7,"duplicate location")
    tape=v[25:35]
    stop=tape.index(0) if 0 in tape else len(tape)
    check(stop>=1 and not any(tape[stop:]) and all(k in (1,2,3) for k in tape[:stop]),"pointers")
    select=tuple((k-1,k-1,b.h.S,0,0) for k in tape[:stop])+b.BLANK[stop:]
    x=tuple(z+1 for z,d in seq)+(0,)*29
    keys,res=e.step(x,select,b.ZERO)
    check(not any(res),"integer")
    icons=[b.projection(e,w,k-1) for k in keys[:stop]]
    return [(i,points[i-1]) for i in icons]


def dispatch(panel,plan,trial):
    # Cooperative application. No event is injected into a real desktop.
    from pixel_cycle_app import Key, QPoint
    if not plan:
        return []
    def ready(icon,point):
        widget=panel.childAt(QPoint(*point))
        return isinstance(widget,Key) and widget.parent() is panel and widget.semantics==icon
    if not all(ready(i,p) for i,p in plan):
        return []
    panel.trial=trial
    for i,p in plan:
        check(ready(i,p),"app changed")
        panel.act_xy("packet",p)
    return [row[0] for row in panel.log.execute(
        "SELECT output FROM clicks WHERE t=? AND role='packet' ORDER BY id",(trial,))]
