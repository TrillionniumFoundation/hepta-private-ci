"""Lossless compressed actual numeric arrays, with bounded original readback."""
import gzip
import hashlib
import struct
from collections.abc import Mapping

def need(ok,why):
    if not ok:raise ValueError(why)

def record_array(np,name,value,write_bytes,count):
    a=np.asarray(value)
    need(a.dtype.kind in 'fiu' and not a.dtype.hasobject and a.size<=128*311
         and a.nbytes<=318464,'one bounded actual numeric array')
    raw=a.tobytes(order='C');parts=[]
    for offset in range(0,len(raw),262144):
        block=raw[offset:offset+262144];packed=gzip.compress(block,compresslevel=6,mtime=0)
        need(gzip.decompress(packed)==block,'actual compressed-byte readback')
        ref=write_bytes(name+'_%03d.bin.gz'%(offset//262144),packed)
        parts.append({'offset':offset,'raw_bytes':len(block),
            'raw_sha256':hashlib.sha256(block).hexdigest(),'gzip':ref})
    count['retained_numeric_array_bytes']=count.get('retained_numeric_array_bytes',0)+len(raw)
    return {'dtype':a.dtype.str,'shape':list(a.shape),'bytes':len(raw),
            'sha256':hashlib.sha256(raw).hexdigest(),'gzip_parts':parts,
            'actual_original_array_not_reconstructed':True}

def retain_result(np,result,write_bytes,count):
    nodes=0
    def visit(value,path):
        nonlocal nodes
        nodes+=1;need(nodes<=10000,'bounded solver tree')
        if isinstance(value,np.ndarray):
            need(value.ndim<=2,'bounded actual returned array dimension')
            return {'array':record_array(np,'SOLVER_'+path,value,write_bytes,count)}
        if isinstance(value,np.generic):return visit(value.item(),path)
        if value is None or type(value) in (bool,int,str):
            need(type(value) is not str or len(value.encode())<=65536,'bounded actual text')
            return value
        if type(value) is float:return {'F64_little_endian':struct.pack('<d',value).hex()}
        if isinstance(value,Mapping):
            need(all(type(k) is str and k.replace('_','').isalnum() for k in value),'known result keys')
            return {k:visit(v,path+'_'+k) for k,v in value.items()}
        if isinstance(value,(tuple,list)):
            need(len(value)<=10000,'bounded solver sequence')
            return [visit(v,path+'_'+str(i)) for i,v in enumerate(value)]
        raise TypeError('unsupported actual solver field '+type(value).__name__)
    out=visit(result,'result');count['retained_solver_tree_nodes']=nodes;return out
