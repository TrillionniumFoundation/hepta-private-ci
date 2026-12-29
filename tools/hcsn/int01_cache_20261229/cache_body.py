# Appended to the pinned HIA worker, inheriting its loader, guards, bounds and scalar ABI.
import json
import time

VECTOR=WIDTH*INPUT
BYTES=VECTOR+WIDTH*OUTPUT
CAP=30


class Cache:
    """One generation at a time. Only successful live decisions insert into the fixed arena."""
    __slots__=('capacity','count','cursor','epoch','arena','peak_count')
    def __init__(self,capacity):
        ensure(capacity in (0,CAP),'capacity')
        self.capacity=capacity
        self.count=self.cursor=self.epoch=self.peak_count=0
        self.arena=bytearray(BYTES*capacity)

    def begin(self,epoch):
        ensure(epoch==self.epoch+1 and epoch in (1,2),'epoch')
        for j in range(len(self.arena)):
            self.arena[j]=0
        self.epoch=epoch
        self.count=self.cursor=0

    def lookup(self,request):
        ensure(self.epoch and len(request)==VECTOR,'request domain')
        for pos in range(0,self.count*BYTES,BYTES):
            if self.arena.startswith(request,pos):
                return bytes(self.arena[pos+VECTOR:pos+BYTES])
        return None

    def record(self,request,response):
        ensure(self.epoch and len(request)==VECTOR and len(response)==WIDTH*OUTPUT,'record domain')
        if self.capacity:
            pos=BYTES*self.cursor
            self.arena[pos:pos+BYTES]=request+response
            self.cursor=(self.cursor+1)%self.capacity
            self.count=min(self.count+1,self.capacity)
            self.peak_count=max(self.peak_count,self.count)


def peak_memory():
    return next(int(line.split()[1])*1024 for line in Path('/proc/self/status').read_text().splitlines()
                if line.startswith('VmHWM:'))


def lane(fn,cache,tag,request):
    ensure(tag in (b'D',b'R') and cache.epoch>0 and len(request)==VECTOR,'frame')
    if tag==b'R' and cache.capacity:
        matched=cache.lookup(request)
        if matched is not None:
            return matched,True
    response=b''.join(step(fn,request[i:i+INPUT]) for i in range(0,VECTOR,INPUT))
    if tag==b'D':
        cache.record(request,response)
    return response,False


def serve(path,source,sink,capacity):
    fn=load(path)
    cache=Cache(capacity)
    initial=sys.getsizeof(cache)+sys.getsizeof(cache.arena)
    sink.write(bytes.fromhex(LIBRARY))
    sink.flush()
    transcript=sha256()
    n=hits=executed=0
    times=[0,0]
    counts=[0,0]
    epochs=[]
    while True:
        tag=source.read(1)
        if not tag:
            break
        if tag in (b'1',b'2'):
            cache.begin(int(tag))
            ensure(not any(cache.arena) and cache.count==cache.cursor==0,'erase')
            epochs.append(dict(generation=cache.epoch,offset=n))
            sink.write(tag)
            sink.flush()
            continue
        request=source.read(VECTOR)
        ensure(n<12_000,'bounded run')
        start=time.perf_counter_ns()
        response,hit=lane(fn,cache,tag,request)
        finish=time.perf_counter_ns()
        index=0 if tag==b'D' else 1
        times[index]+=finish-start
        counts[index]+=1
        transcript.update(request+response)
        n+=1
        hits+=int(hit)
        executed+=WIDTH*int(not hit)
        sink.write(bytes([int(hit)])+response)
        sink.flush()
    ensure(cache.epoch==2 and sys.getsizeof(cache)+sys.getsizeof(cache.arena)==initial,'bounded generations')
    report=dict(capacity=capacity,arena_bytes=len(cache.arena),shallow_bytes=initial,
                max_entries=cache.peak_count,peak_process_bytes=peak_memory(),epochs=epochs,
                batches=n,hits=hits,scalar_calls=executed,phase_counts=counts,phase_ns=times)
    sink.write(struct.pack('>Q',n*WIDTH)+transcript.digest())
    sink.write(json.dumps(report,separators=(',',':'),sort_keys=True).encode())
    sink.flush()


if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_AS,(128<<20,128<<20))
    serve(Path(sys.argv[0]).with_name('trace.so'),sys.stdin.buffer,sys.stdout.buffer,int(sys.argv[1]))
