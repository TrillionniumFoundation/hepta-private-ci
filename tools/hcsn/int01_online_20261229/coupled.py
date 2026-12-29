"""One Python process for the unmodified HIA interpreter and native image. No recorded replies."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import struct
import sys
import time

ROOT=Path(__file__).resolve().parent


def digest(raw):
    return sha256(raw).hexdigest()


def check(ok,where):
    if not ok:
        raise ValueError(where)


def load(root):
    config=json.loads((root/'identity.json').read_text())
    for path,pin in config['files'].items():
        check(digest((root/path).read_bytes())==pin,'source mismatch')
    sys.path[:0]=[str(root),str(root/'tools/hcsn/int01_hiaexec_20261229')]
    import scalar
    from bridge import Validation
    vm=Validation(root,root)
    check(vm.wrapper.sha256==config['adapter'] and vm.core.sha256==config['core'],'assembled program')
    check(vm.modules().items()<=config['modules'].items(),'interpreter initialization')
    check(scalar.LIBRARY==config['native'],'native image')
    return vm,config,scalar,scalar.load(root/'trace.so')


def interpret(vm,request):
    output=bytearray()
    for offset in range(0,320,40):
        src=request[offset:offset+40]
        r=vm.run(src)
        check(r['status']=='returned' and r['steps']==9877 and r['program_sha256']==vm.wrapper.sha256,
              'VM execution')
        resources=r['resources']
        check(resources['owners_created']==resources['owners_dropped']==resources['allocations']==resources['frees']==2
              and resources['loans_started']==resources['loans_ended']==3
              and not any(resources[k] for k in resources if k.startswith('live_')),'VM lifetime')
        values=r['values']
        check(len(values)==65 and values[0]==0 and bytes(values[1:41])==src,'VM response')
        output.extend(values[41:])
    check(len(output)==192,'VM batch')
    return bytes(output)


def run(root,source,sink):
    vm,config,scalar,fn=load(root)
    sink.write(bytes.fromhex(scalar.LIBRARY))
    sink.flush()
    first=sha256()
    transcript=sha256()
    seen={}
    positions=[]
    calls=0
    vm_ns=native_ns=0
    while True:
        request=source.read(320)
        if not request:
            break
        check(len(request)==320 and calls<1000000,'short message')
        new=request not in seen
        if new:
            check(len(seen)<60,'too many decisions')
            start=time.monotonic_ns()
            response=interpret(vm,request)
            vm_ns+=time.monotonic_ns()-start
        start=time.monotonic_ns()
        independent=b''.join(scalar.step(fn,request[i:i+40]) for i in range(0,320,40))
        native_ns+=time.monotonic_ns()-start
        if new:
            check(independent==response,'VM versus native')
            seen[request]=response
            first.update(request+response)
            positions.append(calls//8)
        else:
            check(independent==seen[request],'replay divergence')
            response=independent
        # The first response is the VM result. Replays re-evaluate native HIA.
        transcript.update(request+response)
        calls+=8
        check(sink.write(response)==192,'short output')
        sink.flush()
    check(positions and vm.modules()==config['modules'],'interpreter closure')
    report=dict(identity=digest((root/'identity.json').read_bytes()),driver=digest((root/'service.py').read_bytes()),
                native=scalar.LIBRARY,adapter=vm.wrapper.sha256,core=vm.core.sha256,
                new_batches=positions,decision_transcript=first.hexdigest(),transcript=transcript.hexdigest(),
                calls=calls,vm_calls=8*len(seen),steps=9877*8*len(seen),
                measured_vm_ns=vm_ns,measured_native_ns=native_ns)
    with (root/'online.json').open('x') as out:
        json.dump(report,out,sort_keys=True)
    sink.write(struct.pack('>Q',calls)+transcript.digest())
    sink.flush()


if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_AS,(256<<20,256<<20))
    run(ROOT,sys.stdin.buffer,sys.stdout.buffer)
