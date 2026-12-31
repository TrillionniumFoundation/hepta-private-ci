"""Wall timing with validation separated from prepacked ABI calls. No GPU."""
from pathlib import Path
from time import perf_counter_ns
import json
import sys
import tempfile
import ctypes as ct
import numpy as np

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from validate import load, Reader, Table, Attention, packet, outputs, cases


def benchmark(work):
    with tempfile.TemporaryDirectory(dir=D) as root:
        start = perf_counter_ns()
        e,t,bits,floating,_ = load(work,Path(root))
        setup = perf_counter_ns()-start
        base = next(seq for label,seq in cases() if label=='random')
        suite = []
        for size in (1,8,32,128,256,4096):
            events = (base*((size+len(base)-1)//len(base)))[:size]
            table = Table()
            target = [table.step(*ev) for ev in events]
            expected = np.array(target)
            # The same cold state and explicit first sequence are replayed for every timing.
            def hot(runtime):
                command = packet(runtime.cold,events)
                dst = ct.create_string_buffer(len(command)-16)
                def infer():
                    status = runtime.kernel.invoke(runtime.model,command,dst)
                    if status:
                        raise RuntimeError(status)
                    return dst
                return infer
            def batch(runtime):
                def infer():
                    runtime.reset()
                    return runtime.run(events,first=1)[:,0]
                return infer
            def singles(runtime):
                def infer():
                    runtime.reset()
                    return [runtime.run([ev],first=i+1)[0,0] for i,ev in enumerate(events)]
                return infer
            def loop(reader):
                def infer():
                    reader.reset()
                    return [reader.step(*ev) for ev in events]
                return infer
            orders = {'int_hot':hot(e),'direct_hot':hot(t),'int_batch':batch(e),
                      'direct_batch':batch(t),'int_single':singles(e),
                      'direct_single':singles(t),'table_numpy':loop(table),
                      'reader_numpy':loop(Reader(bits))}
            if size<=256:
                net = Attention()
                orders['attention_kv'] = lambda:net.stream(events)
                orders['attention_matrix'] = lambda:net.run(events)
            if size<=32:
                orders['scalar_hia'] = loop(Reader(bits,floating))
            names = list(orders)
            values = {name:[] for name in orders}
            for j in range(8):
                for name in names[j%len(names):]+names[:j%len(names)]:
                    count = max(1,128//size) if name.endswith('_hot') else 1
                    begin = perf_counter_ns()
                    for _ in range(count):
                        got = orders[name]()
                    elapsed = (perf_counter_ns()-begin)//count
                    if name.endswith('_hot'):
                        got = outputs(got.raw)[:,0]
                    assert np.array_equal(got,expected),name
                    if j:
                        values[name].append(elapsed)
            summary = {name:[min(z),int(np.median(z)),max(z)] for name,z in values.items()}
            suite.append(dict(n=size,wall_ns=summary))
        return dict(setup_ns=setup,repeats=7,measure='min_median_max',data=suite)


if __name__=='__main__':
    print(json.dumps(benchmark(Path(sys.argv[1]).resolve()),indent=1,sort_keys=True))
