"""Common incremental error certificate for a switched 7 x 2-clock integer circuit."""
from fractions import Fraction as F
from pathlib import Path
import importlib.util,hashlib,json,struct,sys,tempfile
from ..cell_joint_hia_20261229.verify import Native,table,INIT,D,M,Q,need,digest

ROOT=Path(__file__).resolve().parent.parent
HASH='8daf68668902208e48ce5d1846c7b25dee0e2817674b1cca8021e0282488e246'
REFERENCE={
    "0.1B": "a9539aa8a03732a584b333989d43e6f0652d399bd72afb61faf1fa79674cd9f2",
    "0.5B": "49d4fca82915f28dc7a49366d39d98c9495fccce1f16273c994cf2691750a708",
    "1B": "4c14ec265ee75d564d57935a443b22856b0da75a3ade875782c84836c7b352fa"
}
# Entries are signed sixteenths. The two fixed modes share a common proof.
NET=(
 ((0,0,-3,0,0,2,0),(9,0,2,0,0,0,0),(4,6,0,0,0,0,3),(5,3,5,0,0,-3,0),
  (0,0,3,10,0,-5,0),(5,0,-6,4,0,0,0),(0,4,-5,0,0,7,0)),
 ((0,0,-5,0,0,1,0),(7,0,4,0,0,0,0),(6,8,0,0,0,0,2),(6,4,6,0,0,-4,0),
  (0,0,2,12,0,-6,0),(6,0,-7,6,0,0,0),(0,6,-6,0,0,7,0)))
N=14
SCHEDULE=7
DELAYS=3


def upstream(filename):
    need(digest(filename.read_bytes())==HASH,'checker identity')
    spec=importlib.util.spec_from_file_location('gain_bounds',filename)
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def coefficient(rows,clock):
    x=rows[clock*257:clock*257+257]
    # A valid convex interpolation can raise the interpolated row sum by one unit.
    a=max(max(row[0]+row[1]+1,row[3]) for row in x)
    slopes=[]
    for old,new in zip(x,x[1:]):
        h=[b-a for a,b in zip(old,new,strict=True)]
        for b in (0,1):
            for u in (0,1):
                slopes.extend([abs(h[0]*b+h[1]*u+h[2]),abs(h[3]*u+h[4])])
    return F(a,Q),F(max(slopes),M)


def modes(api,ab,net=NET,delta=0):
    modes=[]
    for graph in net:
        matrix=[]
        noise=[]
        for i,row in enumerate(graph):
            need(len(row)==7 and row[i]==0,'no self delay')
            links=[F(abs(w),16) for w in row]
            for c,(a,l) in enumerate(ab):
                r=[l*F(3,64)*links[j//2] for j in range(N)]
                r[2*i+c]+=a
                matrix.append(tuple(r))
                # Two independent coefficient-rounding errors + state rounding.
                # Perturbation delta is an optional bound in Q24 drive units.
                noise.append(4+l*(2*sum(links)+2+delta))
        modes.append(api.GainMode(tuple(matrix),tuple(noise)))
    return tuple(modes)


def certify(api,rows,delta=0):
    ab=[coefficient(rows,c) for c in (0,1)]
    family=modes(api,ab,delta=delta)
    q=max(sum(row) for m in family for row in m.gain)
    bound=api.GainBound([1]*N,family,q,max_delay=DELAYS,sweep_steps=SCHEDULE)
    # Same architecture with a coefficient of five exceeds this sufficient test.
    extreme=list(NET[0])
    extreme[0]=(0,80,0,0,0,0,0)
    try:
        api.GainBound([1]*N,modes(api,ab,(tuple(extreme),)),F(999999,1000000),
                      max_delay=DELAYS,sweep_steps=SCHEDULE)
    except ValueError:pass
    else:raise AssertionError('gain not refused')
    slope=[dict(old=str(a),drive=str(l),row_limit=str((1-a)*F(32,3)/l)) for a,l in ab]
    return bound,dict(slope=slope,q=str(q),noise=str(max(max(m.disturbance) for m in family)),
           nominal_q=float(q),radius=str(bound.steady_radius),radius_q30=float(bound.steady_radius),
           delay=DELAYS,sweep=SCHEDULE,feedback_limit_strict=float(min((1-a)*F(32,3)/l for a,l in ab)),
           modes=len(family),rows=14,excess_gain_refused=True,extra_drive=delta)


def project(s):
    x=3*(s[0]+s[4]-s[2]-s[6])
    return -((-x)//128) if x<0 else x//128


def diff(pair):
    left,right=pair
    return tuple(max(abs(a-b) for a,b in zip(x[k:k+4],y[k:k+4],strict=True))
                 for x,y in zip(left,right,strict=True) for k in (0,4))


def version(folder):
    bank=bytearray().join(struct.pack('<i',w<<16) for mode in NET for row in mode for w in row)
    changed=bytearray(bank)
    # A new excitation edge on one pre-existing 4/16 connection in mode 0.
    off=(2*7+0)*4
    old=struct.unpack_from('<i',bank,off)[0]
    need(old==(4<<16),'edge')
    struct.pack_into('<i',changed,off,old+1)
    restored=bytearray(changed)
    restored[off:off+4]=bank[off:off+4]
    need(restored==bank and sum(x!=y for x,y in zip(bank,changed))==1,'edit reversibility')
    values=[]
    for i,b in enumerate((bank,changed,restored)):
        path=folder/f'graph{i}.bin'
        with path.open('xb') as f:
            f.write(b)
        back=path.read_bytes()
        need(b==back and len(back)==392,'bank')
        values.append(struct.unpack('<98i',back))
    need(values[0]==values[2],'rollback')
    return values,dict(parent=digest(bank),child=digest(changed),restored=digest(restored),
                       byte_offset=off,old=old,new=old+1,scalars=98,scalar_type='i32_Q20')


def trace(api,kernel,bound,weights,sequence,edit):
    start=[kernel.event((1-2*(i%2))*D)[0] for i in range(7)]
    left=[INIT]*7
    right=left.copy() if edit else start
    history=[(left,right)]*(DELAYS+1)
    initial=[diff(p) for p in history]
    events=[]
    maximum=0
    changed=0
    peak_drive=0
    end_d=0
    hasher=hashlib.sha256()
    for t,ext in enumerate(sequence):
        active=t%7
        mode=(t//7+t//29)%2
        delays=[(3*t+2*j+1)%(DELAYS+1) if j!=active else 0 for j in range(7)]
        dm=tuple(tuple(delays[j//2] if i//2==active else 0 for j in range(N)) for i in range(N))
        pair=[]
        drives=[]
        output=[]
        for c in (0,1):
            old=history[-1][c]
            w=weights[1 if edit and c==1 else 0]
            total=sum(w[49*mode+7*active+j]*project(history[-1-delays[j]][c][j]) for j in range(7))
            shift=-((-total)//M) if total<0 else total//M
            d=min(D,max(-D,ext+shift))
            state,score=kernel.event(d,old[active])
            need(project(state)==score,'projection')
            new=list(old)
            new[active]=state
            pair.append(new)
            drives.append(d)
            output.append(score)
            hasher.update(struct.pack('<i8Ii',d,*state,score))
        delta=diff(pair)
        maximum=max(maximum,max(delta))
        peak_drive=max(peak_drive,abs(drives[0]-drives[1]))
        end_d=max(abs(project(a)-project(b)) for a,b in zip(*pair))
        changed+=int(output[0]!=output[1])
        history=(history+[pair])[-1-DELAYS:]
        events.append((mode,(2*active,2*active+1),dm,delta))
    result=api.check_trace(bound,initial,events)
    for k in ('final_envelope','peak_observed_to_bound_ratio'):
        result[k]=float(F(result[k]))
    result.update(peak_state=maximum,peak_drive=peak_drive,last_projection=end_d,
                  unequal_projections=changed,stream=digest(hasher.digest()))
    return result,initial,events


def negatives(api,bound,events,initial):
    # Work from a copy. Every rejection must occur in the upstream verifier.
    bad=[]
    event=events[0]
    for mode,active,delay,result in [(3,*event[1:]),(0,(0,0),*event[2:]),
       (0,event[1],[[DELAYS+1]*N]*N,event[3]),
       (0,event[1],event[2],(10**12,)+event[3][1:]),
       (0,event[1],event[2],event[3][:5]+(event[3][5]+1,)+event[3][6:])]:
        bad.append([(mode,active,delay,result)])
    bad.append([(0,(),event[2],initial[-1])]*7)
    errors=[]
    for sample in bad:
        try:api.check_trace(bound,initial,sample)
        except ValueError as e:errors.append(str(e))
    need(len(errors)==len(bad)==6,'negative controls')
    return errors


def main(gain_py,private):
    api=upstream(gain_py)
    source=(ROOT/'typed_renewal_20261229/hcsn_weights.rs').read_bytes()
    rows=table(source)
    asm=(ROOT/'cell_joint_hia_20261229/cell.hepta').read_bytes()
    with tempfile.TemporaryDirectory() as td:
        folder=Path(td)
        kernel=Native(source,asm,folder/'event.so')
        weights,edit=version(folder)
        output=dict(graph=edit,checker=HASH,table=digest(source),kernel=kernel.build,
            weight_semantics='two signed Q20 7x7 couplings, not the physical stem count',
            classification=False,production=False,models=REFERENCE,cases={})
        for scenario,delta in [('state',0),('edge',48)]:
            bound,cert=certify(api,rows,delta)
            data=dict(certificate=cert,streams=[])
            for tag,expected in REFERENCE.items():
                raw=(private/tag/'reference.bin').read_bytes()
                need(digest(raw)==expected and len(raw)==444*1440,'physical drive')
                for j in range(10):
                    sequence=[struct.unpack_from('<i',raw,t*444+40*j)[0] for t in range(1440)]
                    r,initial,events=trace(api,kernel,bound,weights,sequence,delta!=0)
                    if not data['streams']:
                        data['rejections']=negatives(api,bound,events,initial)
                    r.update(model=tag,lane=j)
                    data['streams'].append(r)
            total=data['streams']
            data['summary']=dict(transitions=sum(r['transitions'] for r in total),
               checks=sum(r['coordinate_updates'] for r in total),
               unequal_projections=sum(r['unequal_projections'] for r in total),
               largest_observed_ratio=max(r['peak_observed_to_bound_ratio'] for r in total),
               largest_peak=max(r['peak_state'] for r in total),
               largest_last=max(int(r['final_normalized_error']) for r in total),
               largest_end_projection=max(r['last_projection'] for r in total))
            output['cases'][scenario]=data
    print(json.dumps(output,sort_keys=True,indent=2,allow_nan=False))


if __name__=='__main__':
    main(*map(Path,sys.argv[1:]))
