"""Metadata, split and capsule verification for 158 additional historical Git objects."""
import argparse,ast,csv,hashlib,io,json,math,re,struct,zipfile,zlib
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parent
CROSS={
  "R2584": "2a269ef908e1e70c127aa3b2893b07e0e31cd073",
  "R2546": "5cd3d42687a6c2ef2d5c4ecb642db87cbcfb4a8a",
  "R2288": "6c5a6eb3ef1a070c21cf3ab20a7302b51b143f9a",
  "R2400": "732251b7dbe26ce5f6523e2756e4abab4008e180",
  "R2326": "8e231fe78ad47c5fa18fa004240e5c167eaa47bb",
  "R2175": "92ba66c4c823a7561c6770c93418788ab062bda4",
  "R2113": "9bd80c68ef5e4ef0552641e71e34ebb39dbaa370",
  "R2696": "da924fdc44a509f18f5d6b03ffcf54c6cd5ff786",
  "R2250": "ec39298c008544fc10b93b8216e034ebd4cdacf8"
}
def check(ok,reason='identity'):
    if not ok:raise ValueError(reason)
def sha(buf):return hashlib.sha256(buf).hexdigest()
def sign(seq):return sha(json.dumps(sorted(seq),separators=(',',':')).encode())
def cache(root,b):
    item=root/b
    check(item.is_file() and not item.is_symlink() and item.stat().st_size<=3_000_000)
    raw=item.read_bytes()
    check(hashlib.sha1(b'blob %d\0'%len(raw)+raw).hexdigest()==b)
    return raw
def inventory(ledger,previous):
    check(sha(ledger)=='c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a')
    table=list(map(json.loads,ledger.splitlines()))
    index={g+str(i) if g!='-' else 'B'+str(j):j for j,(b,c,g,i,state,p,t) in enumerate(table)}
    bits=int(previous['remaining_zero_based_ledger_hex'],16)
    left={r[0] for j,r in enumerate(table) if bits>>j&1}
    check(len(left)==bits.bit_count()==3235 and sign(left)=='86a6b7b44df3f7f3e706ee91201541683a527b985f027780fa3d52c6e388c7a7')
    raw=(ROOT/'history_capsule_map.json').read_bytes()
    check(sha(raw)=='0749d400b56e12700144db3cbf994edff3286bb0c770794d31ae2d5c82d56327')
    new=json.loads(raw)
    check(len(set(new.values())&left)==len(new)==158 and not set(CROSS.values())&left)
    paths={}
    for label,b in (new|CROSS).items():
        j=index[label]
        check(table[j][0]==b)
        if label in new:
            paths[label]=table[j][5]
            bits^=1<<j
    missing=[r for j,r in enumerate(table) if bits>>j&1]
    reviewed=[r[0] for j,r in enumerate(table) if not bits>>j&1]
    report=dict(prior=41527,additional=len(new),reviewed=len(reviewed),remaining=len(missing),
        covered_ids_sha256=sign(reviewed),remaining_ids_sha256=sign(r[0]for r in missing),
        remaining_zero_based_ledger_hex=hex(bits)[2:],by_category=dict(Counter(r[1]for r in missing)),
        by_queue=dict(Counter(r[2]for r in missing)),script_sha256=sha(Path(__file__).read_bytes()))
    return report,new,paths
def split_zip(buf):
    z=zipfile.ZipFile(io.BytesIO(buf))
    names=z.namelist()
    check(0<len(set(names))==len(names)<=200)
    check(sum(f.file_size for f in z.infolist())<=8<<20)
    result={}
    for f in z.infolist():
        check(f.compress_type in (0,8) and not(f.flag_bits&1))
        with z.open(f) as file:
            data=file.read((8<<20)+1)
            check(len(data)==f.file_size)
        result[f.filename]=data
    return result
def npy(data):
    check(data[:8]==b'\x93NUMPY\x01\x00')
    n=struct.unpack_from('<H',data,8)[0]
    check(n<1024)
    header=ast.literal_eval(data[10:10+n].decode('ascii'))
    check(header['fortran_order'] is False)
    shape=header['shape']
    check(0<len(shape)<=4 and all(type(i)==int and 0<=i<10_000_000 for i in shape))
    dtype=header['descr']
    check(re.fullmatch(r'(?:<f8|<i4|<i8|<U\d{1,3}|\|u1)',dtype) is not None)
    width=int(dtype[2:])*(4 if dtype[1]=='U' else 1)
    body=data[10+n:]
    check(len(body)==math.prod(shape)*width)
    return dtype,shape,body

def partitions(study):
    summary={}
    tests={}
    for name,arrays in study.items():
        report={}
        keys=[]
        for field in ('sample_ids','group_ids','audio_source_ids','image_source_ids'):
            if 'train_'+field not in arrays:continue
            sets=[]
            for split in ('train','val','test'):
                dtype,shape,raw=arrays[split+'_'+field]
                check(dtype.startswith('<U') and len(shape)==1)
                width=int(dtype[2:])*4
                # Treat source descriptors as opaque IDs, record only intersections and multiplicities.
                values=[hashlib.sha256(raw[j:j+width].decode('utf-32le').rstrip('\x00').encode()).digest()
                        for j in range(0,len(raw),width)]
                counts=Counter(values)
                sets.append(set(values))
            n=sum(counts.values())
            a,b,c=sets
            overlap=[len(a&b),len(a&c),len(b&c)]
            constant=len(a|b|c)==1
            report[field]=dict(constant=constant,unique=[len(a),len(b),len(c)],intersections=overlap,
                test_rows=n,test_inverse_concentration=n*n/sum(v*v for v in counts.values()),
                test_max_repeats=max(counts.values()))
            if field in ('sample_ids','group_ids'):
                check(not any(overlap))
            if field in ('audio_source_ids','image_source_ids') and not constant:
                keys.append(tuple(values))
        if len(keys)==2:tests[name]=tuple(keys)
        summary[name]=report
    pairs=[]
    for i in tests:
        for j in tests:
            if i<j and tests[i]==tests[j]:
                pairs.append([i,j])
    return dict(layouts=summary,same_order_of_both_modalities=sorted(pairs))

def npz_recover(raw,old):
    study={}
    pieces={}
    numerical={}
    counts=Counter()
    for key,data in raw.items():
        parts=split_zip(data)
        check(all(k.endswith('.npy')for k in parts))
        tables={k[:-4]:npy(v) for k,v in parts.items()}
        counts['npz']+=1
        counts['npy']+=len(tables)
        if 'bytes' in tables:
            check(len(tables)==1 and tables['bytes'][0]=='|u1')
            pieces[sha(data)]=(key,tables['bytes'][2])
        elif 'train_sample_ids' in tables:
            study[key]=tables
        elif 'x' in tables:
            code,shape,body=tables['x']
            check(code=='<i4' and len(shape)==2 and shape[1]==15)
            numerical[key]=dict(published_comparison_features=shape[0])
        elif key=='P2758':
            check(len(tables)==16)
            def vector(k):
                check(tables[k][0]=='<f8')
                return list(struct.unpack('<%dd'%(len(tables[k][2])//8),tables[k][2]))
            for variant in ('float64_cpu','float32_cpu','float32_cuda'):
                for field,ref in [('values','reference'),('jacobian','reference_jacobian')]:
                    x,y=vector(variant+'_'+field),vector(variant+'_'+ref)
                    check(len(x)==len(y) and all(map(math.isfinite,x+y)))
                    numerical[variant+'_'+field]=dict(size=len(x),max_error=max(abs(a-b)for a,b in zip(x,y)))
        else:raise ValueError('unexpected container')
    refs=Counter()
    for label,desc in old.items():
        aliases,buf=zip(*(pieces[part['sha256']] for part in desc['parts']))
        refs.update(aliases)
        merged=b''.join(buf)
        check(len(merged)==desc['nbytes'])
        counts['reconstructed_bytes']+=len(merged)
        offset=0
        arrays={}
        for k,v in sorted(desc['arrays'].items(),key=lambda a:a[1]['offset']):
            check(offset==v['offset'])
            chunk=merged[offset:offset+v['nbytes']]
            check(sha(chunk)==v['sha256'])
            offset+=len(chunk)
            arrays[k]=(v['dtype'],v['shape'],chunk)
            counts['inner_hashes']+=1
        check(offset==len(merged))
        study[label]=arrays
    check(len(refs)==len(pieces)==31)
    counts.update(unique_pieces=len(pieces),piece_references=sum(refs.values()),source_groups=len(old))
    return dict(counts=dict(counts),reused_fragments=[k for k,n in refs.items()if n>1],numerical=numerical,
                split_audit=partitions(study))

def cap128(raw):
    check(raw[:8] in (b'HCSNN128',b'HCSN3C01'))
    check(struct.unpack_from('<4H',raw,8)==(1,0x4c45,5,236))
    offset=236
    sections=[]
    for k in range(5):
        sid,flag,n,checksum=struct.unpack_from('<HHQ32s',raw,16+44*k)
        check(sid==k+1 and flag==0)
        value=raw[offset:offset+n]
        check(len(value)==n and hashlib.sha256(value).digest()==checksum)
        offset+=n
        sections.append(value)
    check(offset==len(raw)-32)
    scalars=sections[1]
    n=int.from_bytes(scalars[:8],'little')
    check(n in (1320,1975) and len(scalars)==8*(n+1))
    check(all(map(math.isfinite,struct.unpack('<%dd'%n,scalars[8:]))))
    return sections,dict(state_size=n,packet_count=int.from_bytes(sections[2][:4],'little'))
def dense128(values):
    state=values[1][8:]
    matrices={}
    operators=io.BytesIO(values[3])
    def take(f,fmt):
        return struct.unpack(fmt,f.read(struct.calcsize(fmt)))
    for _ in range(take(operators,'<I')[0]):
        key=operators.read(32)
        start=operators.tell()
        dim,size=take(operators,'<IQ')
        check(dim<=512 and size<=dim*dim)
        offsets=take(operators,'<%dQ'%(dim+1))
        cols=take(operators,'<%dI'%size)
        w=take(operators,'<%dd'%size)
        check(offsets[0]==0 and offsets[-1]==size and list(offsets)==sorted(offsets))
        check(all(map(math.isfinite,w)) and all(c<dim for c in cols))
        check(hashlib.sha256(values[3][start:operators.tell()]).digest()==key)
        square=bytearray(8*dim*dim)
        for row,(low,high) in enumerate(zip(offsets,offsets[1:])):
            check(list(cols[low:high])==sorted(set(cols[low:high])))
            for n in range(low,high):
                struct.pack_into('<d',square,8*(row*dim+cols[n]),w[n])
        matrices[key]=(dim,square)
    check(not operators.read(1))
    packets=io.BytesIO(values[2])
    stream=io.BytesIO()
    stream.write(state)
    for _ in range(take(packets,'<I')[0]):
        head=packets.read(108)
        check(len(head)==108)
        size,square=matrices[head[-32:]]
        alpha=packets.read(40*size)
        output=packets.read(8*size)
        check(len(alpha)==40*size and len(output)==8*size)
        check(all(math.isfinite(v) for v, in struct.iter_unpack('<d',alpha+output)))
        stream.write(alpha)
        stream.write(square)
        stream.write(output)
    check(not packets.read(1))
    return stream.getvalue(),len(matrices)

def cap256(raw):
    v2=raw[:8]==b'HCSNFSP2'
    check(v2 or raw[:8]==b'HCSNFSP1')
    f=io.BytesIO(raw[8:-32])
    def get(n):
        check(0<=n<=len(raw))
        buf=f.read(n)
        check(len(buf)==n)
        return buf
    def u(n):return int.from_bytes(get(n),'big')
    def blob():return get(u(4))
    def sizes():
        d=u(4)
        check(0<d<=4)
        return [u(8) for _ in range(d)]
    def values(shape):
        body=get(u(8))
        check(len(body)%8==0)
        if shape:check(len(body)==8*math.prod(shape))
        check(all(math.isfinite(x)for x, in struct.iter_unpack('<d',body)))
        return len(body)//8
    metadata=json.loads(blob())
    start=f.tell()+8
    check(u(4)==5)
    fields=[]
    for i in range(5):
        key=blob()
        if not v2:check(blob()==b'<f8')
        fields.append(values(sizes()))
    packets=u(4)
    check(packets in (8,9))
    lengths=Counter()
    for i in range(packets):
        packet=json.loads(blob())
        check('start'in packet and 'end'in packet)
        for v in range(3 if v2 else 2):
            lengths[values(sizes() if v2 else None)]+=1
    check(not f.read(1))
    return dict(packet_count=packets,vector_lengths=fields,packet_arrays=sum(lengths.values()),
                packet_values=sum(x*n for x,n in lengths.items()),all_closed=metadata.get('all_closed'),
                production_adoption=metadata.get('production_adoption'),post_metadata_digest=sha(raw[start:-32]))

def capsules(registry):
    parsed={}
    stats={}
    for label,body in registry.items():
        check(hashlib.sha256(body[:-32]).digest()==body[-32:])
        if body.startswith(b'HCSNFSP'):
            stats[label]=cap256(body)
        else:
            parsed[label],stats[label]=cap128(body)
    for label,sections in parsed.items():
        wire,n=dense128(sections)
        stats[label].update(dense_coordinates=len(wire)//8,dense_sha256=sha(wire),operators=n)
    first=parsed['P10220']
    expanded=parsed['P10219']
    raw=first[1][8:]
    target=expanded[1][8:]
    reader=io.BytesIO(raw)
    expected=[]
    for width,new in ((254,127),(3,1),(2,1),(2,1),(3,1)):
        for _ in range(5):
            expected.extend([reader.read(8*width),b'\x00'*(8*new)])
    check(not reader.read(1) and b''.join(expected)==target)
    check(first[2]==expanded[2] and first[3]==expanded[3] and stats['P10219']['packet_count']==22)
    changed=sum(raw[j:j+8]!=target[j:j+8]for j in range(0,len(raw),8))
    check(changed>0 and stats['P10221']['post_metadata_digest']==stats['P10222']['post_metadata_digest'])
    return dict(summaries=stats,n128_directory_checks=5*len(parsed),outer_checks=len(stats),
                verified_old=1320,inserted_positive_zeros=655,prefix_copy_wrong_coordinates=changed,
                packet_and_operator_sections_identical=True,n256_body_match_after_metadata=True)
def main(a):
    r,new,paths=inventory(a.ledger.read_bytes(),json.loads(a.previous.read_bytes()))
    counts=Counter()
    bins={}
    arrays={}
    metrics=Counter()
    digest=hashlib.sha256()
    for label,b in sorted(new.items()):
        body=cache(a.cache,b)
        metrics['stored_bytes']+=len(body)
        if body.startswith(b'\x1f\x8b'):
            d=zlib.decompressobj(31)
            body=d.decompress(body,4<<20)
            check(d.eof and not d.unused_data and not d.unconsumed_tail)
            metrics['gzip']+=1
        digest.update((label+b+sha(body)).encode())
        if body.startswith(b'HCSN'):
            bins[label]=body
            counts['capsule']+=1
        elif paths[label].endswith('.npz'):
            arrays[label]=body
            counts['npz']+=1
        elif body.startswith(b'PK'):
            entries=split_zip(body)
            counts['small_fixture_zip']+=1
            metrics['fixture_crc_ok']=len(entries)
        else:
            source=body.decode('utf8')
            check('\x00'not in source)
            if paths[label].endswith(('.tsv','.csv.gz')):
                sep='\t' if paths[label].endswith('.tsv') else ','
                widths=Counter(len(row)for row in csv.reader(io.StringIO(source),delimiter=sep,strict=True))
                metrics['table_rows']+=sum(widths.values())
                counts['rectangular_table' if len(widths)==1 else 'irregular_table']+=1
            elif '.py.evidence.gz' in paths[label]:
                ast.parse(source)
                counts['python_parsed_only']+=1
            else:counts['text_only']+=1
    desc={k:json.loads(cache(a.cache,b)) for k,b in CROSS.items()}
    r.update(types=dict(counts),metrics=dict(metrics),capsules=capsules(bins),arrays=npz_recover(arrays,desc),
             combined_identity=digest.hexdigest())
    with a.out.open('x')as f:
        json.dump(r,f,sort_keys=True,indent=2,allow_nan=False)
        f.write('\n')
    print(r['reviewed'],r['covered_ids_sha256'],r['types'],r['metrics'],r['arrays']['counts'])
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for field in ['ledger','previous','cache','out']:
        parser.add_argument(field,type=Path)
    main(parser.parse_args())
