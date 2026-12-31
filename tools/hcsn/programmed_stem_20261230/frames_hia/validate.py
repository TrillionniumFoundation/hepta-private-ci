"""Verify every bit, including unused addresses, and exercise the merged native dispatch."""
from physical import F,H,ROOT,Native,Q22,FRAME,OUT,BASE,SHAPE,DEN,sha,message,KINDS
import ctypes as C
from collections import Counter
import sys,base64,json,zlib
import numpy as np
from archive import archive,sources,bank
import controller
import semantic,refined,composition,head

STAGES=('parent','first','revised','final')
RULES=(lambda i,j:head.rule(i,j,'guard'),semantic.rule,refined.rule2,composition.finalrule)


def validate(reader,image,w,rule):
    hi,lo=Q22
    W=np.frombuffer(reader.payload,'<u4').reshape(SHAPE).astype(np.int64)-2**31
    B=np.full((11,11),lo,dtype=np.int64)
    np.fill_diagonal(B,hi)
    M=np.where(bank.HAM==0,128,bank.HAM==1).astype(np.int64)
    measured=reader.project()
    assert np.array_equal(B@W@M.T,measured)
    z=(measured/DEN).transpose(1,2,0)
    b,g,s=bank.physical(bank.compile_layout(2560,38,11),2560,*bank.events(11))
    mix=np.repeat(b,128,axis=0)*np.tile(g,(11,1))
    raw=(((mix@w.reshape(23,-1).T)*(s*4096)).reshape(11,128,23))
    assert raw.dtype==np.float32 and np.isfinite(raw).all()
    # Recompute the frozen five-column F32 reference with its original reduction shape.
    original,meta=controller.run(w[:5])
    if image is not None:assert image['read']==meta['read']
    labels=controller.labels(rule)
    assert np.array_equal(original,labels)
    mask=np.zeros_like(z,dtype=bool)
    mask[:,:,:5]=True
    mask[:10,:20,5:15]=True
    mask[:10,:100,15:]=True
    def sign(v):return np.where(abs(v)>=.9,np.sign(v),0)
    live=sign(z)
    assert np.array_equal(live,sign(raw))
    assert np.all(live[mask]!=0)
    assert not np.any(live[~mask])
    bits=live>0
    assert np.all(bits[:,:,:5].sum(2)==1)
    guess=bits[:,:,:5].argmax(2).astype('u1')
    assert np.array_equal(guess,labels)
    # Independently verify signed BCD truth on all 200 + 200 + 1000 digit cells.
    n=0
    for op,beg,size,states in [(0,5,5,2),(1,10,5,2),(2,15,8,10)]:
        for x,y,c in np.ndindex(10,10,states):
            word=sum(int(bits[x,y+10*c,beg+k])<<k for k in range(size))
            if op==0:high,low=divmod(x+y+c,10)
            elif op==1:high,low=int(x-y-c<0),(x-y-c)%10
            else:high,low=divmod(x*y+c,10)
            assert word==16*high+low
            n+=1
    # Check actual native routing, not only sign rankings.
    spots={}
    for row,col in np.ndindex(11,128):
        op,value,status=reader.forward(row,col,'8','2')
        assert op==KINDS[guess[row,col]]
        assert value==(None,'10','6','16','4')[guess[row,col]]
        assert status==('stop' if op=='stop' else 'ok')
        spots.setdefault(op,(row,col))
    assert set(spots)==set(KINDS)
    small='0.'+'0'*62+'1'
    broad='9'*64
    probes=[('add','9.993','0.007','10','ok'),('diff','0.1','12','11.9','ok'),
            ('mul','0.4','0.25','0.1','ok'),('mul',small,broad,'9.'+'9'*63,'ok'),
            ('mul',small,small,None,'capacity'),('add',broad,small,None,'capacity'),
            ('div','4','9','2.25','ok'),('div','7','8',None,'remainder'),
            ('div','0','4',None,'zero'),('div','1',small,'1'+'0'*63,'ok'),
            ('div',small,broad,None,'capacity')]
    for kind,x,y,ans,reason in probes:
        assert reader.forward(*spots[kind],x,y)==(kind,ans,reason),(kind,reason)
    # Reuse the actual frame to test malformed requests below the public formatter.
    packet,_=message(0,0,'2','3')
    invalid=[(0,0),(8,11),(11,128),(9,0),(10,128),(12,10),(13,1),(267,255),(521,1)]
    for index,q in invalid:
        changed=bytearray(packet);changed[index]=q
        C.memmove(reader.src,bytes(changed),BASE)
        assert reader.machine.lib.story(reader.src,FRAME,reader.dst,OUT)==1
    info=dict(f32=sha(w.tobytes()),q32=sha(reader.payload),q32_scores=sha(measured.astype('<i8').tobytes()),
        float_read=meta["read"],service=sha(guess.tobytes()),semantic_slots=1408,semantic_bits=7040,
        digit_cells=n,digit_bits=10000,unused_bits=int((~mask).sum()),native_scalar_checks=measured.size,
        active_min=float(abs(z[mask]).min()),sem_min=float(abs(z[:,:,:5]).min()),
        inactive_max=float(abs(z[~mask]).max()),maximum_f32_delta=float(abs(z-raw).max()),
        decision_mismatch=0,edge_cases=len(probes),invalid_rejected=len(invalid),
        actions=Counter(KINDS[idx] for idx in guess.flatten()))
    reader.reset()
    return guess,info


def bind(paths,tmp):
    images=json.loads((F/'IMAGES.json').read_bytes())
    prog,store=sources(paths/'base',tmp)
    receipt,physical=archive(prog,store,paths/'tiers','10')
    assert receipt['physical_plane_sha']=='de90d0f5a7edd5b366a5abcec19084e83d7270b4a184617316d6a45301502e28'
    assert tuple(receipt['Q22'])==Q22
    machine=Native(paths/'deps',tmp)
    readers={};ids={};reports={}
    prev=None
    for name,rule in zip(STAGES,RULES,strict=True):
        w=physical.copy()
        image=images.get(name)
        if image is not None:
            buf=zlib.decompress(base64.b64decode(image['data'],validate=True))
            assert sha(buf)==image['weight']
            w[:5]=np.frombuffer(buf,'<f4').reshape((5,11,128))
        assert np.isfinite(w).all() and np.max(abs(w))<.5
        readers[name]=machine.attach(w)
        ids[name],reports[name]=validate(readers[name],image,w,rule)
        if prev is not None:
            last_name,old=prev
            delta=w.view('<u4')!=old.view('<u4')
            cols=np.flatnonzero(delta.any((0,1)))
            changed=int((ids[name]!=ids[last_name]).sum())
            reverse=w.copy()
            reverse[:,:,cols]=old[:,:,cols]
            assert reverse.tobytes()==old.tobytes()
            assert machine.attach(reverse).payload==readers[last_name].payload
            reports[name]['edit']=dict(words=int(delta.sum()),columns=len(cols),actions=changed,rollback=True)
            if name in ('revised','final'):
                assert (int(delta.sum()),len(cols),changed)==(image['changed_words'],image['columns'],image['changed_addresses'])
        prev=name,w
    estimates={}
    for kind in 'semantics','digits':
        removed=w.copy()
        if kind=='semantics':removed[:5]=0
        else:removed[5:]=0
        probe=machine.attach(removed)
        results=Counter()
        for r,j in np.ndindex(11,128):
            try:val=probe.forward(r,j,'8','2')
            except ArithmeticError:results['failed']+=1
            else:
                assert val==('stop',None,'stop') and ids['final'][r,j]==0
                results['stop']+=1
        assert results['failed']==(1408 if kind=='semantics' else int((ids['final']!=0).sum()))
        estimates[kind]=dict(results)
    return readers,ids,dict(physical=receipt,machine=machine.meta,stages=reports,removed=estimates)
