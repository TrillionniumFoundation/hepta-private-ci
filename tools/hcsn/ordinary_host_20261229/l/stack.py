"""Give the debug Rust future room on the libtest thread, record only classified failures."""
from pathlib import Path
from hashlib import sha256
import update
import shm
from update import once,KEYS

def build(roots):
    s=shm.build(roots).decode()
    s=once(s,"env.update(GIT_CEILING_DIRECTORIES=tmp","env.update(RUST_MIN_STACK='67108864',RUST_BACKTRACE='0',GIT_CEILING_DIRECTORIES=tmp")
    s=once(s,"'driver','replay'", """'stack overflow','overflowed its stack','abort','fatal runtime','invalid','unknown',
                'parse','empty','no such','failed','fleet','worker','transport','module','protocol',
                'denied','unauthorized','not permitted','too long','cannot','already','exited',
                'could not','unsupported','socket','response','signature','eligibility','current',
                'timed out','io error','status','does not','provider','authority','contract',
                'driver','replay'""")
    s=once(s,"signals=[] if exact else",r"""rust_lines=[] if exact else [int(n) for n in re.findall(r'\.rs:(\d+):\d+',text)[:8]],
                    signals=[] if exact else""")
    compile(s,'stack','exec')
    return s.encode()

if __name__=='__main__':
    p=update.arguments()
    p.add_argument('--job',required=True,type=Path)
    a=p.parse_args()
    body=build({k:getattr(a,k) for k in KEYS})
    with a.job.open('xb') as f:f.write(body)
    print(len(body),sha256(body).hexdigest())
