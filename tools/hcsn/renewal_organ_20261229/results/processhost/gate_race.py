"""Single-machine contention tests, including an explicit restore hazard."""
from gate_export import *
import tempfile,subprocess
def check():
    b=json.loads((P/'gate_reference.json').read_bytes())
    def expected(i):return str(i)+','+b['expected'][i%2]
    results={}
    with tempfile.TemporaryDirectory(dir=P)as td:
        home=Path(td)
        subprocess.run(['javac','--release','8','-d',td,'ProcessField.java','GateHost.java'],check=True)
        def call(op):
            return subprocess.Popen(['java','-XX:ActiveProcessorCount=1','-Xmx96m','-cp',td,'org.hepta.gate.GateHost',
                'process_gates.bin','paragraphs.txt',td,op],stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        def done(p):
            v,_=p.communicate(timeout=40);guard(p.returncode==0)
            return v.decode().strip()
        def race(op,i,mutate):
            items=[call(op)for k in range(3)]
            got=list(map(done,items));ok=got.count(expected(i));denied=got.count('REJECTED')
            guard(ok+denied==3 and ok==(1 if mutate else 3))
            results[op]=dict(matched=ok,rejected=denied)
        race('init',0,True)
        earlier=(home/'receipt').read_bytes()
        race('select',1,True)
        race('retain',1,False)
        race('undo',2,True)
        race('reopen',2,False)
        guard(done(call('select'))=='REJECTED')
        # Only the private synthetic experiment may exercise a file restore.
        # An old but intact receipt is not a monotonic hardware generation.
        (home/'receipt').write_bytes(earlier)
        old_reused=done(call('select'))==expected(1)
        guard(old_reused)
    return dict(parallel=3,outer_jvms=17,races=results,stale_rejected=True,old_copy_restore_accepted=old_reused,
                limitation='Intact manual restore of an older local state can replay selection')
if __name__=='__main__':print(json.dumps(check(),sort_keys=True,indent=1))
