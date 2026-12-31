"""Append-only check of the two-layer physical edit. Rebuild both versions from disk."""
from check import D,E,Reader,Compiler,sha,read,wire,DEN,independent
from archive import frozen
from kernel import snapshot
from pathlib import Path
import numpy as np
import sys,json,tempfile


def scores(raw):
    return np.frombuffer(raw,'<f4').reshape(32,8,128,28)


def delta(original,revised,before,after,mask):
    errors=abs(revised-original)[mask]
    return dict(total=int(errors.size),changed=int(np.count_nonzero(errors)),
                flips=int(np.count_nonzero(before[mask]!=after[mask])),
                max=float(errors.max(initial=0)),minimum=float(errors.min()))


def version_ok(reader,expected):
    # Explicit independent manifest and active-page binding at snapshot ingress.
    return (len(reader.pages)==3 and all(sha(p.raw)==k for p,k in
                                          zip(reader.pages,expected,strict=True)))


def append(work):
    root=work/'confluence'
    receipt=frozen(root/'child')
    base=frozen(root/'parent')
    assert receipt['metadata']['parent']==base['manifest']
    roll=receipt['history']
    cache=work/'confluence_hia'
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        folder=Path(temp)
        machine=Compiler(work/'deps',folder)
        original,tags,meta,_=read(work,folder,history=False)
        current,also,profile,_=read(work,folder,history=False,variant='child')
        assert tags==also and meta['unused_out_sha']==profile['unused_out_sha']
        parent=Reader(machine,original,tags)
        child=Reader(machine,current,tags)
        prior=json.loads((D/'RESULTS.json').read_bytes())
        assert parent.initial==prior['native']['pages'] and prior['native']['kernel']==machine.identity
        assert prior['physical']['actual_plane_sha256']==meta['actual_plane_sha256']
        a,s0,bad0=parent.sweep()
        b,s1,bad1=child.sweep()
        assert bad0==bad1==8192
        assert np.array_equal(b,current.transpose(0,2,3,1)>0)
        assert sha(a.tobytes())==roll['parent']==roll['undo']
        assert sha(b.tobytes())==roll['joint']
        assert sha(s0.astype('<i8').tobytes())==prior['native']['scores']
        ideal,physical=independent(child,profile['response'],current,s1)
        touched=original.view('<u4')!=current.view('<u4')
        z0,z1=s0/DEN,s1/DEN
        assert int(touched.sum())==88
        assert np.array_equal(touched.any(axis=(1,2,3)),np.isin(np.arange(24),[19,21]))
        # Prove that all other payload tensors and the inactive rows of the two layers are identical.
        def digests(archive):
            table=json.loads((root/archive/'manifest.json').read_bytes())['tensors']
            return {spec['name']:spec['payload_sha256'] for spec in table}
        old,new=digests('parent'),digests('child')
        assert old.keys()==new.keys() and {k for k in old if old[k]!=new[k]}==set(receipt['patches'])
        restored=current.copy()
        restored[touched]=original[touched]
        assert restored.tobytes()==original.tobytes()
        undo=Reader(machine,restored,tags)
        assert undo.initial==parent.initial
        rb,rs,badundo=undo.sweep()
        assert np.array_equal(rb,a) and np.array_equal(rs,s0) and badundo==bad0
        edits=np.zeros_like(a,dtype=bool)
        for bank,key,outputs in roll['edits']:
            edits[bank,key//128,key%128,outputs]=True
        assert (a!=b).sum()==13 and np.array_equal(edits,a!=b)
        relation=np.zeros_like(edits)
        reach=np.zeros_like(edits)
        patches={}
        for i in (19,21):
            name=f'blocks.{i}.out.weight'
            patch=receipt['patches'][name]
            assert old[name]==patch['before'] and new[name]==patch['after']
            assert int(touched[i].sum())==patch['count']
            for plane,slot in np.argwhere(touched[i].any(axis=1)):
                relation[i,:,:,plane]=True
                for j in [slot]+[slot^1<<k for k in range(7)]:reach[i,:,j,plane]=True
            patches[str(i)]=dict(coefficient_changes=int(touched[i].sum()),bit_flips=int(edits[i].sum()),
                modified_planes=int(touched[i].any(axis=(1,2)).sum()),
                modified_plane_columns=int(touched[i].any(axis=1).sum()),
                q32_max_delta=float(abs(z1[i]-z0[i]).max()))
        assert not np.any(edits&~reach)
        assert np.all((s1==s0)[~reach])
        # Physical sibling rows combined in both orders before quantizing. No coefficients synthesized.
        siblings={}
        for i,key in ((19,'operation'),(21,'relation')):
            part=original.copy();part[i]=current[i]
            interim=Reader(machine,part,tags)
            sb,ss,n=interim.sweep()
            assert sha(sb.tobytes())==roll[key] and n==bad0
            assert np.array_equal(ss[i],s1[i])
            assert np.array_equal(ss[np.arange(24)!=i],s0[np.arange(24)!=i])
            peer=40-i
            part[peer]=current[peer]
            assert part.tobytes()==current.tobytes()
            siblings[key]=dict(raw=sha(sb.tobytes()),flips=int((sb!=a).sum()),joint=True)
        # A tag alone cannot prevent a stale page with the same slot numbers being supplied.
        assert [i for i in range(3) if parent.initial[i]!=child.initial[i]]==[2]
        assert version_ok(child,child.initial)
        trusted=tuple(child.initial)
        bound=snapshot(child,trusted)
        assert bound(28,0,0) is None and bound(19,8,0) is None and bound(19,0,-1) is None
        child.pages[2],parent.pages[2]=parent.pages[2],child.pages[2]
        try:
            assert not version_ok(child,child.initial)
            try:snapshot(child,trusted)
            except ValueError:pass
            else:raise AssertionError('wrong page accepted')
            stale=0
            for i,j,_ in roll['edits']:
                value=child.read(i,j//128,j%128)
                assert value==a[i,j//128,j%128].tobytes() and value!=b[i,j//128,j%128].tobytes()
                assert bound(i,j//128,j%128)==b[i,j//128,j%128].tobytes()
                stale+=1
        finally:
            child.pages[2],parent.pages[2]=parent.pages[2],child.pages[2]
        assert version_ok(child,child.initial) and version_ok(parent,parent.initial)
        # No released answer bytes are used before the full HIA readout and rollback.
        meta_raw=(E/'confluence/DESCENDANTS.json').read_bytes()
        assert sha(meta_raw)=='499b44681b9be47f8a33664ee6ed12bccf50bb11adfc88e458619d12cd3e92da'
        expected=json.loads(meta_raw)
        assert (root/'child.u8').read_bytes()==b.tobytes()
        assert (root/'decoded.u8').read_bytes()==a.tobytes()
        src0,src1=[(root/path).read_bytes() for path in ('logits.f32','child.f32')]
        assert sha(src1)==expected['score'] and sha(src0)==prior['comparison']['dense_source']
        y0,y1=scores(src0),scores(src1)
        assert np.array_equal(y1[:24]>0,b) and abs(y1[:24]).min()>=.9 and abs(y1[24:]).max()<.9
        regions={'edited':edits,'lateral':relation&~edits,'other':~relation,
                 'same_plane_beyond_hamming_one':relation&~reach,
                 'same_plane_inside_hamming_one_excluding_edits':reach&~edits}
        shifts={}
        for item,mask in regions.items():
            cpu=delta(y0[:24],y1[:24],a,b,mask)
            hia=delta(z0,z1,a,b,mask)
            if item in ('edited','lateral','other'):
                ref=expected[item]
                assert all(cpu[k]==ref[k] for k in ('max','flips','changed')) and cpu['total']==ref['n']
            shifts[item]=dict(dense=cpu,hia=hia)
        summary=dict(manifest=profile['manifest'],physical_plane_sha=profile['actual_plane_sha256'],
            tensors=profile['tensors'],decoded=sha(b.tobytes()),scores=sha(s1.astype('<i8').tobytes()),
            native_minimum=float(abs(z1).min()),dense_minimum=float(abs(y1[:24]).min()),
            dense_unassigned_maximum=float(abs(y1[24:]).max()),unassigned_rejected=bad1,
            legal_bits=int(b.size),bit_errors=0,coefficient_sign_disagreements=0,
            peak_difference=float(abs(y1[:24]-z1).max()),ideal_vs_dense=float(abs(y1-ideal).max()),
            pages=child.initial,integer=physical,edits=patches,siblings=siblings,shifts=shifts,
            wrong_version_denied_at_bind=True,private_copy_retained=stale,tail_rows_unchanged=True,stale_accepted_without_version_check=stale,
            rollback_changed_coefficients=int(touched.sum()),rollback_all_scores=True)
        total=sum(path.stat().st_size for path in folder.rglob('*') if path.is_file())
        assert total<200_000_000
    return summary


if __name__=='__main__':
    print(json.dumps(append(Path(sys.argv[1]).resolve()),sort_keys=True,indent=1))
