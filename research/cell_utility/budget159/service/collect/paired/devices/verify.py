"""Replay the distributed records. Count all JSON bytes, including redundant relays."""
from ctypes import CDLL,c_void_p,c_uint64,create_string_buffer
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from ..bench import IN,OUT
from .peer import CASES,STOPS,ALL,check,act,confirm,replay,advance

HERE=Path(__file__).resolve().parent


def native(folder):
    from hepta.hia_agent_contract import installation_manifest
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_native import build_program_machine
    from hia_online.rn64.ldl.check import EXPECTED
    check(sys.byteorder=="little" and installation_manifest()==EXPECTED)
    program=assemble_program((HERE/"five.hia").read_text())
    so=Path(folder)/"five.so"
    build_program_machine(program,so,linker="ld",foreign_buffer_exports=(("paired",28),))
    f=CDLL(str(so)).paired
    f.argtypes,f.restype=(c_void_p,c_uint64)*2,c_uint64
    def transition(abc,old):
        frame=IN.pack(*abc,old[0]+1,old[1]+1)
        out=create_string_buffer(b"12345678",8)
        status=f(frame,len(frame),out,8)
        if not 1<=sum(abc)<=267200:
            check(status==101 and out.raw==b"12345678")
            return None
        check(status==0)
        return [x-1 for x in OUT.unpack(out.raw)]
    return transition,program.sha256


def compact(x):
    return json.dumps(x,separators=(",",":")).encode()


def replay_all(transition=None):
    seed,future=[(HERE/(k+".txt")).read_text().strip() for k in ("source","future")]
    train=json.loads((HERE/"training.json").read_text())
    receipts=json.loads((HERE/"receipts.json").read_text())
    check(set(train)=={"waves","production","payment","synthetic"} and train["production"] is False
          and train["payment"] is False and train["synthetic"] is True)
    waves=train["waves"]+[receipts["receipts"]]
    sizes=receipts["sizes"]
    check(len(waves)==len(sizes)==6)
    hist=[]
    totals=[[0]*6 for _ in CASES]
    states=[[[0,0] for _ in range(6)] for _ in CASES]
    calls=0
    for t,packets in enumerate(waves):
        check(len(packets)==len(sizes[t])==5)
        for i,reply in enumerate(packets):
            if t==5:
                k=(i+1)%5
                args=[seed,[r[:k]+r[k+1:] for r in hist],k,future,i]
                response=confirm(*args)
                for j,(raw,serve,n,hits,base) in enumerate(response["decisions"]):
                    check(raw==waves[4][i]["choices"][j][k])
                    totals[j][3]+=n
                    totals[j][4]+=hits
                    totals[j][5]+=base
            else:
                args=[seed,hist,i]
                response=act(*args)
                check(response["state"]==states)
            check(compact(reply)==compact(response))
            check(sizes[t][i]==[len(compact(args)),1+len(compact(response))])
        if t>=4:
            continue
        hist.append([v["packet"] for v in packets])
        actual,_=replay(seed,hist)
        for j,total in enumerate(totals):
            rows=[v[3][j] for v in hist[-1]]
            if rows[0] is None:
                check(actual[j]==states[j])
                continue
            total[:3]=[5*STOPS[t],sum(r[3] for r in rows),sum(r[4] for r in rows)]
            for k,old in enumerate(states[j]):
                abc=[sum(r[c] for i,r in enumerate(rows) if i!=k) for c in range(3)]
                if transition is not None:
                    check(transition(abc,old)==actual[j][k])
                calls+=1
                if k<5:
                    partial=[r[:k]+r[k+1:] for r in hist]
                    check(replay(seed,partial,k)[0][j][0]==actual[j][k])
        states=actual
    traffic=[[sum(side) for side in zip(*wave,strict=True)] for wave in sizes]
    return dict(totals=totals,traffic=traffic,application_bytes=sum(map(sum,traffic)),
                choices=waves[4][0]["choices"],transitions=calls,
                controller_ms=receipts["controller_ms"])


def main():
    with TemporaryDirectory() as tmp:
        f,core=native(tmp)
        summary=replay_all(f)
        probes=0
        for n in (0,1,229035,229036,267199,267200,267201,2**32-1):
            for i in range(3):
                abc=[n*int(k==i) for k in range(3)]
                for x in (-1,0,1):
                    for y in (-1,0,1):
                        result=f(abc,[x,y])
                        check(result==(advance([abc],[x,y]) if 1<=n<=267200 else None))
                        probes+=1
        print(json.dumps(dict(**summary,core=core,probes=probes),sort_keys=True,indent=2))


if __name__=="__main__":
    main()
