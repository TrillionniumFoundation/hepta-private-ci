"""Check independent slice enumeration, binary boundaries and whole table capacity."""
import random
import sys

from suffix_native import CAP,SPACE,NativeSuffix
from suffix_inputs import check,body,sha
from suffix_merge import direct
from suffix_train import pack,unpack


def run(kernel):
    rng = random.Random(529)
    tests = [[b"\0"],[b"\x1c"],[bytes(range(29))],
             [b"\0"*(CAP-1)],[b"\x1c"]*(CAP//2),[b"\0\0\0\0\0\0\0"]*3]
    for n in (1,2,3,6,7,8,31,32,33,127,128,129,512):
        tests.append([bytes(rng.randrange(29) for _ in range(rng.randrange(1,54))) for _ in range(n)])
    results = []
    rejects = 0
    for rows in tests:
        blob = b"".join(x+b"\x1d" for x in rows)
        counts = direct(rows)
        wanted = pack(counts)
        limit = 11+9*len(counts)
        code,raw,_ = kernel.train(blob,limit)
        check(code==0 and raw==wanted and unpack(raw)==counts,"mismatch")
        results.append([len(blob),len(counts),sha(raw)])
        check(kernel.train(blob,limit-1)[0]==1,"tight room")
        rejects += 1
    for item,expected in [(b"",1),(b"\x1d",1),(b"\0"*CAP+b"\x1d",1),(b"\0\0",2),
                          (b"\x1d\x1d",2),(b"\0\x1d\x1d",2),(b"\x1d\0\x1d",2),
                          (b"\x1e\x1d",2),(b"\xff\x1d",2),(b"\0\x1d\x80\x1d",2)]:
        check(kernel.train(item)[0]==expected,"input")
        rejects += 1
    for budget in (0,1,SPACE-1):
        check(kernel.train(b"\0\x1d",space=budget)[0]==1,"workspace")
        rejects += 1
    blob = bytes(rng.randrange(29) for _ in range(CAP-1))+b"\x1d"
    check(kernel.train(blob)[0]==3,"overfull or probing")
    rejects += 1
    check(kernel.train(b"\0\x1d")[1]==pack(direct([b"\0"])),"state isolation")
    return dict(cases=len(results),checks=sha(body(results)),rejected=rejects,
                after_rejection=True,image=kernel.image)


if __name__=="__main__":
    sys.stdout.buffer.write(body(run(NativeSuffix(sys.argv[1]))))
