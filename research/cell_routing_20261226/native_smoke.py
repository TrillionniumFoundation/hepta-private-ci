import sys
from native_entry import WordMachine
from native_reference import host, ring, WordFrame

machine = WordMachine(sys.argv[1])
order, edges, w = ring(0)
for r in [0,1,2,10,128]:
    f = WordFrame(8,8,w,edges*r,24,order[0])
    expected = host(f)
    result = machine(f)
    print(r,result[0],result==expected,flush=True)
    if result!=expected:
        if not result[0] and not expected[0]:
            a,b = map(f.parse,(result[1], expected[1]))
            print([(i,x,y) for i,(x,y) in enumerate(zip(a[0],b[0])) if x!=y][:3],a[1],b[1])
        raise SystemExit(1)
