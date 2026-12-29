"""Exercise real subprocess boundaries, negative checkpoint tests and HIA equivalence."""
from unified import *
from contexts import offsets
import subprocess


def fail(fn):
    try:fn()
    except (ValueError,FileExistsError):return 1
    raise AssertionError('accepted invalid state')


def test(size,tmp):
    base=tmp/'pre'
    def run(values,path,*,resume=None,native=False,edits=True):
        x=tmp/'events.json'
        x.write_text(json.dumps(values))
        cmd=[sys.executable,'-B',str(ROOT/'unified.py'),size,'--input',str(x),'--save',str(path)]
        if edits:cmd.extend(['--local','--ci','--opposition'])
        if native:cmd.append('--hia')
        if resume is not None:cmd+=['--resume',str(base),'--expected',resume]
        r=json.loads(subprocess.check_output(cmd))
        check(r['authority']=='DENY_ALL' and r['executed_actions']==0 and
              sha(path.read_bytes())==r['checkpoint_sha256'],'record')
        return r
    v=reader.cases()
    # Same final input, opposite requests, no reset of the underlying HCSN state.
    values=v[[1,81]].reshape(-1,32).tolist()
    h=run(values,tmp/'full',native=True)
    a=run(values[:3],base)
    b=run(values[3:],tmp/'reopened',resume=a['checkpoint_sha256'])
    p=run(values,tmp/'parent',edits=False)
    check(h['hia_routes']==8*17,'native dispatch')
    frames=h['frames']
    check(a['frames']+b['frames']==frames and
          (tmp/'full').read_bytes()==(tmp/'reopened').read_bytes(),'interrupted replay')
    seen=[]
    for i,(row,parent) in enumerate(zip(frames,p['frames'],strict=True)):
        check(row['binding'][3]==parent['binding'][3] and row['projection']['drive']==
              parent['projection']['drive'],'backbone drift')
        check(row['slot_q24']['ACT']==list(np.copysign(np.floor(np.abs(
              np.asarray(row['scores']['ACT'])*Q)+.5),row['scores']['ACT']).astype(int)),'act')
        check(row['projection']['prediction']==([0]*8 if i==0 else
              [2*u-Q for u in frames[i-1]['slot_q24']['PRED']]+frames[i-1]['slot_q24']['MEM']),'feedback')
        expect=offsets()[1 if i==3 else 81] if i in (3,7) else np.zeros(8)
        check(np.max(abs(expect-row['local_delta']))<2e-6,'local request')
        z=parent['scores']
        expected=np.array([z[name] for name in HEADS])
        expected[2,0]=.75*expected[2,0]+.225
        expected[5:]+=expect.reshape(2,4)
        expected[6,0]+=.0625*max(0,-values[i][0]*values[i][8])
        observed=np.array([row['scores'][name] for name in HEADS])
        seen.append(abs(observed-expected).max())
    check(max(seen)<3e-6 and frames[-1]['learn_bonus']>0,'composition')
    with ExitStack() as stack:
        k=Session(stack,size,ci=True,opposition=True,local=True)
        other=Session(stack,size,ci=False,opposition=True,local=True)
        body=base.read_bytes()
        failed=fail(lambda:k.reopen(base,'0'*64))+fail(lambda:other.reopen(base,sha(body)))
        failed+=fail(lambda:save(base,b'corrupt'))
        for z in [body[:-1],body+b'x',b'X'+body[1:],body[:40]+bytes(8)+body[48:],
                  body[:80]+struct.pack('<q',8*Q+1)+body[88:],
                  body[:HEADER.size]+struct.pack('<I',Q+1)+body[HEADER.size+4:],
                  body[:-4]+struct.pack('<f',float('nan'))]:
            bad=tmp/'bad'
            bad.write_bytes(z)
            failed+=fail(lambda:k.reopen(bad,sha(z)))
        k.reopen(base,sha(body))
        failed+=fail(lambda:k.reopen(base,sha(body)))
        check(k.pack()==body,'state changed')
        for bad in [[0]*31,[True]+[0]*31,[float('nan')]+[0]*31,[1]+[0]*31,
                    [1,0,0,0,1e-60]+[0]*27,[0]*16+[.1]+[0]*15,[0]*31+[-1]]:
            failed+=fail(lambda:k.advance(bad))
            check(k.pack()==body,'rejection changed state')
    return dict(size=size,events=len(frames),roles=17,negatives=failed,
                protected_states=8,pairs=h['hia']['pairs'],checkpoint=h['checkpoint_sha256'],
                bytes=h['checkpoint_bytes'],routes=h['hia_routes'],max_composition_error=float(max(seen)),
                identical_after_subprocess=True,full_and_split_hia_cpu_equal=True,
                actions=0,proposals=[r['proposal'] for r in frames])


if __name__=='__main__':
    out=[]
    for size in SIZES:
        with tempfile.TemporaryDirectory() as tmp:
            out.append(test(size,Path(tmp)))
            print(size,'ok',file=sys.stderr,flush=True)
    print(json.dumps(out,indent=2))
