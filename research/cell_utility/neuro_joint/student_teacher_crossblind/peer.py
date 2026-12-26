"""Three local processes each receive observations of one line user. No scoring, fixture or file input."""
import sys
from .cell import TERMS,check,sign,unpack

NAMES=("gpt","claude","o4","mix0","mix1","mix2","local0","local1","local2",
       "frozen0","frozen1","frozen2","untrained","untrained_local","first","certain","hand")
SURE=16
BIAS=32
NO_CLUE=4


def reading(byte):
    group,active=byte&7,(byte>>3)&7
    check(byte<64 and group.bit_count() in (1,2))
    if group&active and group&~active:
        return 0
    return (1 if group&active else -1)*(SURE if group.bit_count()==2 else 1)


def update(items):
    check(all(-9<=v<=9 or abs(v)==SURE for v in items))
    certain={v for v in items if abs(v)==SURE}
    check(len(certain)<=1)
    if certain:
        return certain.pop()
    total=sum(items)
    check(abs(total)<=9)
    return total


def process(cue,byte,shared,local,heads):
    prior=[h[cue] if cue!=NO_CLUE else 0 for h in heads]
    hand=0 if cue==NO_CLUE else (1 if TERMS[cue] in ("cancel","change") else -1)
    scores=[shared+v for v in prior]+[local+v for v in prior[3:]]+prior[3:]
    scores.extend([shared,local,0,shared if abs(shared)==SURE else 0,hand])
    check(len(scores)==len(NAMES))
    group,active=byte&7,(byte>>3)&7
    hint=reading(byte)
    if hint:
        return bytes([group]*len(scores)),hint
    # The pair is mixed and fully visible. All other cases have only one viable output.
    choices={0:group&-group,1:group&active,-1:group&~active}
    return bytes(choices[sign(x)] for x in scores),hint


def receive(n):
    raw=sys.stdin.buffer.read(n)
    check(len(raw)==n)
    return raw


def run():
    header=receive(10)
    check(header[:2]==b"TB")
    width=header[2]
    chunks=header[3]
    check(1<=width<=64 and 1<=chunks<=64)
    heads=[unpack(header[j:j+1]) for j in range(4,10)]
    for _ in range(chunks):
        # Each block independently starts three panels. No history is carried across panels.
        for _ in range(3):
            history=[0]*width
            for t in range(4):
                batch=receive(width*(2+int(t>0)))
                out=bytearray()
                for i in range(width):
                    j=i*(2+int(t>0))
                    shared=batch[j+2]-BIAS if t else 0
                    check(abs(shared)==SURE or abs(shared)<=3*t)
                    selected,hint=process(batch[j],batch[j+1],shared,history[i],heads)
                    out+=selected
                    if t<3:
                        history[i]=update((history[i],hint))
                        out.append(hint+BIAS)
                sys.stdout.buffer.write(out)
                sys.stdout.buffer.flush()
    check(not sys.stdin.buffer.read(1))


if __name__=="__main__":
    run()
