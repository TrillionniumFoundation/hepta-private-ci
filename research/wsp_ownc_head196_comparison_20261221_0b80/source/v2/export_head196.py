"""Exact byte rearrangement only: interleaved theta49 -> F64 W2 and b2."""
import json,struct
from event_io import need,pin

def export(raw,parent_sha256):
 need(type(raw) is bytes and len(raw)==196*8,'196 serialized binary64 words')
 need(len(parent_sha256)==64 and all(c in '0123456789abcdef' for c in parent_sha256),'parent SHA identity')
 for i in range(196):
  word=int.from_bytes(raw[i*8:(i+1)*8],'little')
  need(((word>>52)&2047)!=2047,'finite F64 word for runtime byte artifact')
 w2=b''.join(raw[j*49*8:(j*49+48)*8] for j in range(4))
 bias=b''.join(raw[(j*49+48)*8:(j*49+49)*8] for j in range(4))
 tensors={'network.w2':dict(dtype='F64',shape=[4,48],data_offsets=[0,1536]),
          'network.b2':dict(dtype='F64',shape=[4],data_offsets=[1536,1568])}
 header={'__metadata__':dict(scope='research fixed E6 core/W1; offline head byte artifact',
  parent_e6_sha256=parent_sha256,theta49_sha256=pin(raw)['sha256']),**tensors}
 hb=json.dumps(header,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
 hb+=b' '*((-len(hb))%8);start=8+len(hb)
 artifact=struct.pack('<Q',len(hb))+hb+w2+bias
 parsed=json.loads(artifact[8:start]);need(parsed==header and start%8==0,'standard padded JSON header')
 need(len(artifact)-start==1568,'all tensor data exactly covered')
 mapping=[];restored=[]
 for j in range(4):
  for k in range(49):
   tensor='network.w2' if k<48 else 'network.b2'
   index=48*j+k if k<48 else j
   offset=8*index+(0 if k<48 else 1536)
   value=artifact[start+offset:start+offset+8]
   need(value==raw[(49*j+k)*8:(49*j+k+1)*8],'each original F64 word mapped exactly')
   restored.append(value)
   mapping.append(dict(theta49_index=49*j+k,theta49_byte_offset=8*(49*j+k),tensor=tensor,
    tensor_index=index,tensor_data_relative_byte_offset=offset,file_byte_offset=start+offset))
 need(b''.join(restored)==raw,'entire interleaved head restored byte for byte')
 return artifact,dict(schema='hepta.own-c-head196.safetensors-byte-mapping.v1',
  source_theta49=pin(raw),artifact=pin(artifact),header_bytes=len(hb),data_start=start,
  tensors=tensors,words=mapping,dtype='F64',scalar_words=196,
  numeric_conversion=0,model_forward=0,runtime_patch_or_adopt=0,
  scope='byte artifact only; live F64 inspect/patch/restore requires separate qualification')
