"""Exhaustive comparison against dense logits and the decoded parent, single-threaded CPU."""
import os
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[name]='1'
from pathlib import Path
import tempfile,sys,json,math
import numpy as np
from collections import Counter
from kernel import E,D,Reader,Compiler,sha,wire,DEN,RANGE,CENTER,MARGIN,WEIGHTS,PAGE
from archive import read


def independent(reader,u,planes,whole):
    # Categorical dense integer product checks all native registers before inspecting released files.
    mat=np.full((8,8),RANGE[1],dtype=np.int64)
    np.fill_diagonal(mat,RANGE[0])
    h=np.asarray([[(int(i)^int(j)).bit_count() for i in range(128)] for j in range(128)])
    g=np.where(h==0,128,h==1).astype(np.int64)
    decoded=np.frombuffer(b''.join(p.raw[16:-4] for p in reader.pages),'<u4')
    w=decoded.reshape(planes.shape).astype('i8')-2**31
    assert np.array_equal((mat@w@g.T).transpose(0,2,3,1),whole)
    # Model with nominal RMS and no fixed-point rounding, all Hamming distances and tag leakage.
    b=np.full((8,8),u[1])
    np.fill_diagonal(b,u[0])
    effective=b@(planes.astype('f8')*4096)
    ideal=np.zeros((32,8,128,28),'f8')
    for k in range(6):
        gate=1/(1+np.exp((2*h-1)*math.log(128)+28*k))
        comp=(effective@gate.T).transpose(0,2,3,1)
        for t in range(32):
            for i in range(24):
                if (t^i).bit_count()==k:ideal[t]+=comp[i]
    scale=float(np.max(abs(planes.astype('f8'))))*4096
    norm=u[0]+7*u[1]
    quant_error=(135/129)*(8*2**-23*(scale+2**-21)+norm*2**-21)
    tail_bound=norm*scale*sum(math.comb(7,d)/(1+128**(2*d-1)) for d in range(2,8))
    off_bound=norm*scale*23*math.exp(-28)*128*(1+128**-2)**7
    bound=quant_error+tail_bound+off_bound
    miss=float(abs(whole/DEN-ideal[:24]).max())
    assert miss<bound and whole.size==688128
    assert np.max(abs(ideal[24:]))<24/23*off_bound
    return ideal,dict(integer_projections=whole.size,integer_errors=0,scaled_w_max=scale,
        rounding_bound=quant_error,far_gate_bound=tail_bound,cross_tag_bound=off_bound,
        total_ideal_bound=bound,measured_max_ideal_delta=miss,unassigned_ideal=float(abs(ideal[24:]).max()))


def fault_checks(reader):
    # Failed requests must clear the previous output, including addressed zero bits.
    request=wire(0,1,7)
    assert reader.invoke(request)==0
    saved=reader.output.raw
    assert any(saved)
    malformed=[wire(32,1,7),wire(255,1,7),wire(0,8,7),wire(0,255,7),wire(0,1,128),
               wire(0,1,255),request^1<<24,request&0xffffff]
    for invalid in malformed:
        assert reader.invoke(request)==0 and reader.invoke(invalid)==1 and not any(reader.output.raw)
    bad_fields=[(True,1,7),(1.,1,7),(0,-1,7),(0,1,256),('0',1,7),(None,1,7)]
    for bad in bad_fields:
        try:reader.read(*bad)
        except ValueError:continue
        raise AssertionError("accepted malformed address")
    swaps=0
    for i,j in [(0,1),(1,2),(2,0)]:
        reader.pages[i],reader.pages[j]=reader.pages[j],reader.pages[i]
        try:
            for tag in (i*8,j*8):
                assert reader.invoke(wire(tag,1,7))==1 and not any(reader.output.raw)
                swaps+=1
        finally:reader.pages[i],reader.pages[j]=reader.pages[j],reader.pages[i]
    assert reader.invoke(request)==0 and reader.output.raw==saved
    return dict(bad_host_fields=len(bad_fields),bad_native_requests=len(malformed),
                wrong_page_rejections=swaps,output_cleared=True)


def edit_check(machine,reader,planes,tags,bits,probes):
    old=planes[0,0,0,7].item()
    assert old>0 and planes[0,0,1,7]<0
    changed=planes.copy()
    changed[0,0,0,7]+=np.float32(.014)
    assert np.array_equal(planes>0,changed>0)
    revised=Reader(machine,changed,tags)
    spot=(0,1,7)
    assert reader.read(*spot) is not None and revised.read(*spot) is not None
    a0=np.frombuffer(reader.output,'<i8',28).copy()
    a1=np.frombuffer(revised.output,'<i8',28).copy()
    z0,z1=(a0-CENTER)/DEN,(a1-CENTER)/DEN
    f0,f1=probes['original'],probes['edited']
    assert z0[0]<-.9 and z1[0]>.9
    for left,right in (z0,f0),(z1,f1):
        assert np.array_equal(left>0,right>0) and np.min(abs(right))>=.9
    delta=Counter()
    for row,j in np.ndindex(8,128):
        answer=revised.read(0,row,j)
        if answer is None:delta['refused']+=1
        else:
            count=int(np.count_nonzero(np.frombuffer(answer,'u1')!=bits[0,row,j]))
            delta['different_accepted_bits']+=count
            delta['changed' if count else 'same']+=1
    # Exercise the actual zero-response boundary for the entire first page's first layer.
    neutral=planes.copy()
    neutral[0]=0
    removed=Reader(machine,neutral,tags)
    for row,j in np.ndindex(8,128):
        assert removed.invoke(wire(0,row,j))==2 and not any(removed.output.raw)
        assert removed.read(1,row,j)==bits[1,row,j].tobytes()
    assert reader.read(*spot)==bits[spot].tobytes()
    assert reader.initial==[sha(page.raw) for page in reader.pages]
    return dict(f32_old=old,f32_new=changed[0,0,0,7].item(),edited_weight=[0,0,0,7],
        affected_output=[0,1,7,0],dense_before=float(f0[0]),dense_after=float(f1[0]),
        native_before=float(z0[0]),native_after=float(z1[0]),sign_table_changes=0,
        layer0_q32=delta,layer0_zero_reject=1024,layer1_retained=1024,original_recovered=True)


def compare(work,bits,z,ideal,sequences):
    # The native sweep and independent matrix have already completed.
    release=json.loads((E/'confluence/DENSE.json').read_bytes())
    raw=(work/'confluence/logits.f32').read_bytes()
    table=(work/'confluence/decoded.u8').read_bytes()
    assert sha(raw)==release['score']=='ccd16c5ac9b147b0788a811577af96fb9452291b39696889349ffb11cc525c8d'
    assert sha(table)==release['decoded']==sha(bits.tobytes()) and bits.tobytes()==table
    dense=np.frombuffer(raw,'<f4').reshape((32,8,128,28))
    assert np.all(np.isfinite(dense)) and np.array_equal(dense[:24]>0,bits)
    assert np.max(abs(dense[24:]))<.9
    assert np.min(abs(dense[:24]))>=.9
    diff=abs(z-dense[:24])
    max_dev=float(diff.max())
    assert abs(z).min()-max_dev>=.9
    history={}
    ids,fresh=sequences
    original=dense[ids]
    basebits=bits[ids].astype(bool)
    for label,observed in fresh.items():
        if label in ('original','edited'):continue
        changed=(observed>0)!=basebits
        uncertain=abs(observed)<.9
        good=~np.any(uncertain,axis=1)
        history[label]=dict(addresses=len(original),bits=int(original.size),sign_differences=int(changed.sum()),
            below_threshold=int(uncertain.sum()),confident_different_bits=int((changed&~uncertain).sum()),
            accepted=int(good.sum()),different_accepted=int((good&changed.any(axis=1)).sum()),
            max_absolute_change=float(abs(observed-original).max()))
    assert history['fresh']['accepted']==24 and history['fresh']['sign_differences']==0
    assert history['repeated']['sign_differences']>0 and history['other_prefix']['sign_differences']>0
    return dict(dense_source=sha(raw),decision_differences=0,minimum_native=float(abs(z).min()),
        minimum_dense=float(abs(dense[:24]).min()),exhaustive_lower_bound=float(abs(z).min()-max_dev),
        max_error=max_dev,avg_abs_error=float(diff.mean()),errors_per_layer=diff.max(axis=(1,2,3)).tolist(),
        ideal_vs_dense_max=float(abs(ideal-dense).max()),unassigned_max=float(abs(dense[24:]).max()),
        counterexamples=history)


def run(work):
    cache=work/'confluence_hia'
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        root=Path(tmp)
        machine=Compiler(work/'deps',root)
        planes,tags,metadata,hist=read(work,root)
        reader=Reader(machine,planes,tags)
        bits,scores,denied=reader.sweep()
        assert denied==8192
        probes=fault_checks(reader)
        u=metadata['response']
        ideal,integer=independent(reader,u,planes,scores)
        edits=edit_check(machine,reader,planes,tags,bits,hist[1])
        direct=(planes.transpose(0,2,3,1)>0).astype('u1')
        packed=np.packbits(direct.reshape(-1),bitorder='little')
        assert np.array_equal(direct,bits) and np.array_equal(np.unpackbits(packed,bitorder='little'),bits.ravel())
        bound=1-8*u[1]/(u[0]+7*u[1])
        assert bound>0
        direct_report=dict(coefficient_sign_mismatches=0,pre_round_minimum_factor=bound,
                           packed_bytes=packed.nbytes,packed_sha=sha(packed.tobytes()))
        before_reference=dict(decoded=sha(bits.tobytes()),scores=sha(scores.astype('<i8').tobytes()),
            legal_addresses=24*1024,decoded_bits=int(bits.size),unassigned_rejected=denied,
            page_bytes=PAGE,pages=reader.initial,selected_products=int(bits.size*64),
            coefficient_count=int(planes.size),kernel=machine.identity,integer=integer,
            direct=direct_report,errors=probes,interventions=edits)
        comparison=compare(work,bits,scores/DEN,ideal,hist)
        footprint=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        assert footprint<200_000_000
        result=dict(physical=metadata,native=before_reference,comparison=comparison,
                    files_during_replay_bytes=footprint)
    return result


if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]).resolve()),indent=1,sort_keys=True))
