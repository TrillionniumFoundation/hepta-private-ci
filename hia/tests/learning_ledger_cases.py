"""Deterministic input fixtures only; expected bytes come from the retained Rust CLI."""
import struct
U64=(1<<64)-1
MAX_SOURCE=1024*1024
MAX_PAYLOAD=65536
INVALID=0xffffffff
CAPACITY=0xfffffffe

def u64(v):return struct.pack('<Q',v)
def stable(value):return u64(len(value))+value

def field(kind,variant,index,level):
    sample=b'A' if level==0 else (b'entry._-:0129' if level==1 else b'Z'*128)
    digest=bytes((variant*19+index*7+i*3+level)&255 for i in range(32))
    if kind=='id':return stable(sample)
    if kind=='digest':return digest
    if kind in ('u64','fixed'):return u64((0,1<<63,U64)[level])
    if kind=='u32':return u64((0,1,(1<<32)-1)[level])
    if kind=='probability':return u64((0,1<<31,1<<32)[level])
    if kind in ('bool','complete','finality'):return u64((0,1,0)[level])
    if kind=='terminality':return u64(level)
    if kind.startswith('opt_'):
        return u64(0) if level==0 else u64(1)+field(kind[4:],variant,index,level)
    if kind.startswith('ids'):
        limit=int(kind[3:]);count=(0,1,limit)[level]
        return u64(count)+stable(sample)*count
    if kind.startswith('digests'):
        limit=int(kind[7:]);count=(0,1,limit)[level]
        return u64(count)+digest*count
    if kind.startswith('indices'):
        limit=int(kind[7:]);count=(0,1,limit)[level]
        return u64(count)+b''.join(u64((i*3)&0xffffffff) for i in range(count))
    if kind=='allocations256':
        count=(0,1,256)[level]
        return u64(count)+b''.join(stable(sample)+u64((i*37)&U64) for i in range(count))
    raise ValueError('unknown fixture field '+kind)

def neutral(schema,tag,level,overrides=None):
    variant=schema['variants'][tag]
    if variant[0]!=tag:raise ValueError('schema ordering')
    parts=[u64(tag)];positions={};offset=8
    for index,(name,kind) in enumerate(variant[3]):
        raw=(overrides or {}).get(name,field(kind,tag,index,level))
        positions[name]=(offset,len(raw),kind);parts.append(raw);offset+=len(raw)
    return b''.join(parts),positions

def case(name,family,op,source,capacity=MAX_SOURCE,**extra):
    return dict(id=name,family=family,op=op,source=source,capacity=capacity,**extra)

def seeds(schema):
    for tag,variant,typ,fields in schema['variants']:
        for level in range(3):
            raw,_=neutral(schema,tag,level)
            yield case(f'event/{tag}/{variant}/seed-{level}',0,0,raw,tag=tag,level=level)

def event_transport_negatives(schema):
    for tag,variant,typ,fields in schema['variants']:
        raw,positions=neutral(schema,tag,0)
        for end in range(len(raw)):
            yield case(f'event/{tag}/transport-truncated-{end}',0,0,raw[:end],tag=tag)
        yield case(f'event/{tag}/transport-trailing',0,0,raw+b'\x00',tag=tag)
        for name,(offset,length,kind) in positions.items():
            if kind in ('bool','complete','finality','terminality','probability','u32') or kind.startswith(('opt_','ids','digests','indices','allocations')):
                yield case(f'event/{tag}/{name}/word-overflow',0,0,raw[:offset]+u64(U64)+raw[offset+8:],tag=tag)
        name=fields[0][0]
        for label,value in [('empty',b''),('slash',b'/'),('nul',b'\x00'),('invalid-utf8',b'\xff'),('overlong-utf8',b'\xc0\x80'),('surrogate-utf8',b'\xed\xa0\x80'),('nonascii-utf8','é'.encode()),('length129',b'a'*129)]:
            changed,_=neutral(schema,tag,0,{name:stable(value)})
            yield case(f'event/{tag}/id-{label}',0,0,changed,tag=tag)
    for tag in (10,255,U64):
        yield case(f'event/invalid-tag-{tag}',0,0,u64(tag))
    for count in (129,256,4096,65536):
        vector=u64(count)+stable(b'a')*count
        raw,_=neutral(schema,0,0,{'candidate_ids':vector})
        yield case(f'event/0/original-encoder-count-{count}',0,0,raw,tag=0)

def from_original_events(seed_cases,seed_answers):
    for seed,answer in zip(seed_cases,seed_answers,strict=True):
        if answer['code']>=CAPACITY:raise ValueError('typed seed rejected by original Rust')
        wire=answer['body'];tag=seed['tag'];prefix=seed['id']
        yield case(prefix+'/decode-original-wire',0,1,wire,tag=tag)
        for capacity in sorted({0,max(0,len(wire)-1),len(wire),len(wire)+1}):
            yield case(prefix+f'/encode-cap-{capacity}',0,0,seed['source'],capacity,tag=tag)
        for capacity in sorted({0,max(0,len(seed['source'])-1),len(seed['source']),len(seed['source'])+1}):
            yield case(prefix+f'/decode-cap-{capacity}',0,1,wire,capacity,tag=tag)
        if seed['level']==0:
            for end in range(len(wire)):
                yield case(prefix+f'/wire-truncated-{end}',0,1,wire[:end],tag=tag)
            for at in sorted({0,7,29,30,31,34,35,len(wire)//2,len(wire)-1}):
                mutated=bytearray(wire);mutated[at]^=255
                yield case(prefix+f'/wire-byte-{at}',0,1,bytes(mutated),tag=tag)
            for n in (0,2,129,(1<<32)-1):
                yield case(prefix+f'/wire-declared-id-size-{n}',0,1,wire[:31]+struct.pack('>I',n)+wire[35:],tag=tag)
            for label,value in [('ff',b'\xff'),('nul',b'\x00'),('slash',b'/')]:
                yield case(prefix+'/wire-id-'+label,0,1,wire[:35]+value+wire[36:],tag=tag)
        yield case(prefix+'/wire-trailing',0,1,wire+b'\x00',tag=tag)
        frame=u64(U64)+bytes(range(32))+bytes(reversed(range(32)))+wire
        yield case(prefix+'/v1-v2-frame',1,0,frame,tag=tag,derive='frame')
    yield case('event/wire-over-65536',0,1,b'\x00'*65537)
    yield case('event/transport-at-1MiB',0,0,b'\x00'*MAX_SOURCE)

def envelope_inputs():
    binding=bytes(range(32));chain=bytes(reversed(range(32)))
    for n in (0,1,7,31,32,55,56,63,64,65,119,120,127,128,255,256,257,65535,65536,65616):
        raw=bytes((i*37+11)&255 for i in range(n))
        yield case(f'envelope/sha256-{n}',1,4,raw,derive='digest')
    for n in (0,1,31,32,33,71,72,73,79,80,81,95,96,97,103,104,105,65608,65609,65648,65649):
        raw=bytes((i*13+3)&255 for i in range(n))
        for op in (0,1,2,3,5,6,7,8):
            yield case(f'envelope/op-{op}/shape-{n}',1,op,raw)
    for label,b in [('zero',bytes(32)),('pattern',binding),('maximum',bytes([255])*32)]:
        yield case('envelope/v1-header-'+label,1,1,b,derive='header-v1',binding=b)
    for index,sequence,records,limit in ((0,0,0,0),(1,1,1024,8*1024*1024),(U64,U64,U64,U64)):
        data=binding+u64(index)+u64(sequence)+chain+u64(records)+u64(limit)
        yield case(f'envelope/v2-header-{index}',1,2,data,derive='header-v2')
        yield case(f'envelope/v2-seal-{index}',1,3,data[:80],derive='seal-v2')
    for n in (0,1,65535,65536,65537,(1<<32)-1):
        for op in (7,8):
            prefix=struct.pack('>II',n,n^0xffffffff)
            yield case(f'envelope/prefix-{op}-{n}',1,op,prefix)
            yield case(f'envelope/prefix-{op}-{n}-bad-complement',1,op,prefix[:4]+struct.pack('>I',n))
    for n in (1,65536):
        yield case(f'envelope/frame-payload-{n}',1,0,u64(U64)+binding+chain+bytes([83])*n,derive='frame')

def from_original_envelopes(cases,answers):
    for original,answer in zip(cases,answers,strict=True):
        if original['family']!=1 or answer['code']>=CAPACITY:continue
        raw=original['source'];body=answer['body'];base=original['id']
        for capacity in sorted({0,max(0,len(body)-1),len(body),len(body)+1}):
            yield case(base+f'/output-cap-{capacity}',1,original['op'],raw,capacity)
        kind=original.get('derive')
        if kind in ('frame','header-v1','header-v2'):
            yield case(base+'/checksum',1,5,body)
            changed=bytearray(body);changed[-1]^=1
            yield case(base+'/checksum-flip',1,5,bytes(changed))
        if kind=='header-v1':
            binding=original['binding']
            yield case(base+'/validate',1,6,binding+body)
            other=bytes([binding[0]^1])+binding[1:]
            yield case(base+'/binding-mismatch',1,6,other+body)
            changed=bytes([body[0]^1])+body[1:]
            yield case(base+'/corrupt-before-binding',1,6,other+changed)
            changed=body[:-1]+bytes([body[-1]^1])
            yield case(base+'/checksum-before-binding',1,6,other+changed)
        if kind=='frame':
            yield case(base+'/v1-prefix',1,7,body[:8])
            yield case(base+'/v2-prefix',1,8,body[:8])

def native_only_controls(event_source):
    for family,worklen,maximum in ((0,32,MAX_SOURCE),(1,69632,65648)):
        op=0 if family==0 else 4
        source=event_source if family==0 else b''
        for name,control in [('version0',(0,op,0,0)),('version2',(2,op,0,0)),('opcode',(1,U64,0,0)),('reserved2',(1,op,1,0)),('reserved3',(1,op,0,1))]:
            yield dict(id=f'abi/{family}/{name}',family=family,op=op,source=source,capacity=1024,control=control,workspace_length=worklen)
        for length in sorted({0,31,worklen-1,worklen+1}):
            yield dict(id=f'abi/{family}/workspace-{length}',family=family,op=op,source=source,capacity=1024,control=(1,op,0,0),workspace_length=length)
        yield dict(id=f'abi/{family}/source-over-profile',family=family,op=op,source=b'\x00'*(maximum+1),capacity=32,control=(1,op,0,0),workspace_length=worklen)
        yield dict(id=f'abi/{family}/output-over-profile',family=family,op=op,source=source,capacity=MAX_SOURCE+1,control=(1,op,0,0),workspace_length=worklen)
