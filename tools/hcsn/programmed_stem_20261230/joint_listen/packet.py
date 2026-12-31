"""Offline packet readback independent of main, legacy page and recording access."""
from pathlib import Path
import struct,hashlib,base64,json,sys
import numpy as np
import micro
import rhythm as r

def unpack(packet):
    r.need(len(packet)==1152 and packet[:4]==b'LST1')
    r.need(hashlib.sha256(packet[:1120]).digest()==packet[1120:])
    r.need(tuple(packet[4:8])==(8,16,1,1))
    f=lambda offset:struct.unpack_from('<f',packet,offset)[0]
    raw=int.from_bytes(packet[160:1120],'little')
    codes=np.array([((raw>>(6*j))&63)-31 for j in range(1280)]).reshape(10,128)
    r.need(codes.min()>=-31 and codes.max()<=31)
    scales=np.array([f(80+4*j)for j in range(10)])
    bias=np.array([f(120+4*j)for j in range(10)])
    need_fields=np.array([f(8+4*j)for j in range(18)])
    return codes,scales,bias,need_fields


def test():
    packet=base64.b64decode((r.HERE/'SMALL.b64').read_text().strip(),validate=True)
    obj=micro.Micro(packet)
    cfg=obj.cfg
    codes,scales,bias,fields=unpack(packet)
    r.need(np.array_equal(codes.T*scales,cfg[5]) and np.array_equal(bias,cfg[6]))
    r.need(np.array_equal(fields[:6],[cfg[0][k]for k in ('g','f','norm','lifter','compress','anchor')]))
    r.need(np.array_equal(fields[6:13],[cfg[1],cfg[2],*cfg[3],cfg[7],cfg[8]]))
    r.need(np.array_equal(fields[16:],cfg[9:]))
    x=np.cos(np.outer(np.arange(1,100),np.arange(128))/17.)
    x/=np.linalg.norm(x,axis=1,keepdims=True)
    direct=np.array([[sum(a*b for a,b in zip(row,codes[j]))*scales[j]+bias[j]
                       for j in range(10)]for row in x])
    loaded=np.einsum('ik,kj->ij',x,cfg[5],optimize=False)+cfg[6]
    diff=float(abs(loaded-direct).max())
    r.need(diff<1.e-12 and np.array_equal(loaded.argmax(1),direct.argmax(1)))
    rejected=0
    for i in range(len(packet)):
        try:micro.Micro(packet[:i])
        except ValueError:rejected+=1
    r.need(rejected==1152)
    r.need(not {'spoken','features','corpus','digit_listener'}&sys.modules.keys())
    return dict(length=len(packet),hash=hashlib.sha256(packet).hexdigest(),
                coeffs=codes.size,score_checks=int(loaded.size),max_diff=diff,
                short_rejected=rejected,legacy_modules=0)


if __name__=='__main__':
    print(json.dumps(test(),sort_keys=True,indent=1))
