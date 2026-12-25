"""One byte-only transport preparation over closed V95/V97 originals.

No floating decode/arithmetic, reduction, feature, candidate, model or solver.
Q-prefix duplication is omitted; runtime must reconstruct the whole V97 A by
literal byte copying from the already admitted original Q inputs and verify SHA.
"""
import resource, signal
resource.setrlimit(resource.RLIMIT_CPU, (8, 9))
resource.setrlimit(resource.RLIMIT_AS, (268435456, 268435456))
resource.setrlimit(resource.RLIMIT_FSIZE, (4194304, 4194304))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
signal.alarm(15)
import base64, gzip, hashlib, io, json, os, stat, struct, time, zipfile, zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
OLD = BASE/'neuron_fkeep_v85_recovery_v89/joint_q8_candidate_v94/configured_host_successor_v95/afteronly_collection/local_verified_originals'
NEW = BASE/'neuron_lp_reduction_v97'
OUT = ROOT/'prepared_inputs'
HEADER = struct.Struct('<8sIIQ32s8s')
V95 = {'bytes': 9603105, 'sha256': '72778fd948d05d81345954d8428b1580b4b48bf56ba567bb639d63e1c62cdac8'}
V97 = {'bytes': 4438019, 'sha256': '0a44b20e4f651886ec2aa1b3d9da47be89d0370c0d326c9a8137a15acbe03e80'}
RESULT = {'bytes': 5419, 'sha256': '124342cc0b30fa2804e9a0f0c81286b307f467f5f8498fd3f539f7b488442049'}
CLOSURE = {'bytes': 31366, 'sha256': '943bb2d5070a5e4036c8b9f411027cf4f281c06c76bdae8e6284a443a6d0c216'}
T0, C0 = time.monotonic(), time.process_time()
os.umask(0o077)

def need(ok, why):
    if not ok: raise ValueError(why)

def pin(raw): return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
def encode(value): return (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)+'\n').encode()
def budget(): need(time.process_time()-C0 < 7 and time.monotonic()-T0 < 13, 'byte preparation budget')

def read(path, cap, expected=None):
    budget()
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd, 'rb') as f:
        a = os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink == 1 and 0 <= a.st_size <= cap, 'bounded ordinary original')
        raw = f.read(cap+1); b = os.fstat(f.fileno())
        need(len(raw) == a.st_size and all(getattr(a,k)==getattr(b,k) for k in
             ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')), 'whole stable original')
    if expected is not None: need(pin(raw)==expected, 'exact original input identity')
    return raw

def write(name, raw):
    need(name == Path(name).name and len(raw) <= 4194304, 'one output bound')
    fd = os.open(OUT/name, os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd,'wb') as f: f.write(raw); f.flush(); os.fsync(f.fileno())
    need(read(OUT/name,4194304)==raw, 'whole output readback')
    return dict(name=name, **pin(raw))

def decompress(raw, cap, expected=None):
    d = zlib.decompressobj(31); body = d.decompress(raw,cap+1)
    need(d.eof and not d.unused_data and not d.unconsumed_tail and len(body)<=cap,
         'bounded whole gzip')
    if expected is not None: need(pin(body)==expected, 'whole decoded saved bytes')
    return body

def selected_frames(archive_path, expected, prefix, wanted):
    archive_raw = read(archive_path,10000000,expected)
    with zipfile.ZipFile(io.BytesIO(archive_raw)) as z:
        need(len(z.namelist())==len(set(z.namelist()))<=38
             and sum(x.file_size for x in z.infolist())<=16000000, 'closed bounded original archive')
        index = json.loads(z.read(prefix+'EVIDENCE_INDEX.json'))
        need(not index['poisoned'] and not index['io_errors'] and index['all_part_prefix_bytes_read_back'], 'closed original stream')
        parts=[]
        for i,item in enumerate(index['parts']):
            budget();need(item['name']=='EVIDENCE_PART_%02d.bin'%i, 'original part order')
            body=z.read(prefix+item['name'])
            need(pin(body)=={k:item[k] for k in ('bytes','sha256')}, 'original whole part')
            parts.append(body)
    stream=b''.join(parts);del parts,archive_raw
    need(pin(stream)=={'bytes':index['stream_actual_prefix_bytes'],
         'sha256':index['stream_actual_prefix_sha256']},'original whole frame stream')
    found={}
    for ordinal,item in enumerate(index['records']):
        if not wanted(item['name']): continue
        budget();at=item['offset']
        magic,n,nlen,size,digest,reserved=HEADER.unpack_from(stream,at)
        name=stream[at+64:at+64+nlen].decode('ascii')
        body=stream[at+64+nlen:at+64+nlen+size]
        need(magic==b'HTAPF002' and n==ordinal and reserved==bytes(8)
             and name==item['name'] and name not in found and size<=2097152
             and pin(body)=={k:item[k] for k in ('bytes','sha256')}
             and hashlib.sha256(body).digest()==digest, 'selected original frame')
        found[name]=body
    return found

def main():
    OUT.mkdir(mode=0o700,exist_ok=False)
    write('PREPARATION_INTENT.json',encode({'source':pin(read(Path(__file__),20000)),
        'V95_archive':V95,'V97_archive':V97,'byte_closure':CLOSURE,
        'new_float_feature_solver_model_calls':0}))
    closure_raw=read(NEW/'actual_collected/verified/LOCAL_BYTE_CLOSURE_RESULT.json',100000,CLOSURE)
    closure=json.loads(closure_raw)
    need(closure['completed'] and closure['retained_rows_compared_by_bytes']==10518
         and closure['independent_mathematical_replay']['passed'], 'closed row-copy source')
    result_raw=read(NEW/'actual_collected/RESULT.json',10000,RESULT)
    summary_raw=read(NEW/'actual_collected/verified/REDUCTION_SUMMARY.json',1048576)
    summary=json.loads(summary_raw);kept=summary['kept_original_row_indices']
    need(len(kept)==10518 and kept==sorted(set(kept)) and kept[-310:]==list(range(18251,18561)), 'actual kept rows')
    wanted={p['logical_name'] for a in summary['reduced_arrays'].values() for p in a['parts']}
    wanted.add('REDUCTION_SUMMARY.json')
    frames=selected_frames(NEW/'actual_collected/verified/V97_ORIGINALS.private.zip',V97,
                           'artifacts/',lambda n:n in wanted)
    need(set(frames)==wanted and len(frames)==105
         and frames['REDUCTION_SUMMARY.json']==summary_raw,
         'all 104 saved slices and exact original summary frame')
    actual={}
    for role,item in summary['reduced_arrays'].items():
        chunks=[];offset=0
        for part in item['parts']:
            budget();v=json.loads(frames[part['logical_name']]);packed=base64.b64decode(v['gzip_base64'],validate=True)
            need(v['offset']==part['offset']==offset and pin(packed)==v['gzip']==part['gzip'],'original saved gzip')
            body=decompress(packed,262144,v['raw']);need(v['raw']==part['raw'],'same saved slice descriptor')
            chunks.append(body);offset+=len(body)
        body=b''.join(chunks);need(pin(body)=={k:item[k] for k in ('bytes','sha256')},'same complete reduced array')
        actual[role]=body
    del frames
    need(len(actual['A'])==10518*2488,'actual retained matrix extent')
    suffix=b''.join(actual['A'][i*2488+1176:(i+1)*2488] for i in range(10208))
    epigraph=actual['A'][10208*2488:]
    prefixes_hash=hashlib.sha256(b''.join(actual['A'][i*2488:i*2488+1176] for i in range(10208))).hexdigest()

    origin_raw=read(NEW/'inputs/ORIGINAL_INPUT_CONTEXT.json',1048576,
        {'bytes':91032,'sha256':'430ac92c190ecbd7764507818f0d7ae40bd38549665cd2c5ac753eaf511da045'})
    origin=json.loads(origin_raw)
    packet=read(NEW/'inputs/SAVED_GZIP_ARRAY_PAGES.packet',4194304,
        {'bytes':3582716,'sha256':'53850cdc848d90e1b3aef866b486d329083da89de38283a5cd224d8dd1fce33f'})
    need(origin['source_archive']==V95 and pin(actual['original_problem'])==origin['original_problem'],'same old numeric source')
    payload={};at=0
    for ordinal,item in enumerate(origin['original_gzip_records']):
        magic,n,nlen,size,digest,reserved=HEADER.unpack_from(packet,at)
        name=packet[at+64:at+64+nlen].decode('ascii');body=packet[at+64+nlen:at+64+nlen+size]
        need(magic==b'HLPR0001' and n==ordinal and name==item['name'] and item['offset']==at
             and reserved==bytes(8) and hashlib.sha256(body).digest()==digest
             and pin(body)=={k:item[k] for k in ('bytes','sha256')},'actual old gzip frame')
        payload[name]=body;at+=64+nlen+size
    need(at==len(packet) and len(payload)==438,'all original saved matrix payloads')
    used=set()
    def old_array(item):
        chunks=[];offset=0
        for p in item['gzip_parts']:
            r=p['gzip'];name=r['name'];need(name not in used and p['offset']==offset,'one old numeric page')
            packed=payload[name];need(pin(packed)=={k:r[k] for k in ('bytes','sha256')},'old compressed bytes')
            body=decompress(packed,262144,{'bytes':p['raw_bytes'],'sha256':p['raw_sha256']})
            chunks.append(body);offset+=len(body);used.add(name)
        body=b''.join(chunks);need(pin(body)=={k:item[k] for k in ('bytes','sha256')},'old complete page')
        return body
    problem=json.loads(actual['original_problem'],parse_float=str)
    oldC=bytearray(18251*64);oldb=bytearray(18251*8);nextrow=mapped=0
    ah,bh=hashlib.sha256(),hashlib.sha256()
    for p in problem['matrix_pages']:
        budget();first,last=p['first'],p['last'];need(first==nextrow,'all old rows in order')
        a,b=old_array(p['A']),old_array(p['b']);ah.update(a);bh.update(b)
        for i in range(first,min(last,18251)):
            oldC[i*64:(i+1)*64]=a[(i-first)*2488+1176:(i-first)*2488+1240]
            oldb[i*8:(i+1)*8]=b[(i-first)*8:(i-first+1)*8]
        while mapped<10518 and first<=kept[mapped]<last:
            i=kept[mapped]-first
            need(actual['A'][mapped*2488:(mapped+1)*2488]==a[i*2488:(i+1)*2488]
                 and actual['b'][mapped*8:(mapped+1)*8]==b[i*8:(i+1)*8], 'same actual original retained rows')
            mapped+=1
        nextrow=last
    need(old_array(problem['objective'])==actual['objective'] and used==set(payload)
         and nextrow==18561 and mapped==10518 and ah.hexdigest()==summary['input_array_sha256']
         and bh.hexdigest()==summary['input_rhs_sha256'], 'full old and retained numeric byte coverage')
    del payload,packet
    assembly=selected_frames(OLD/'V95_A_COMPLETE_ORIGINALS.private.zip',V95,
        'work/wsp601614-q147-joint-q8-proposal-20261220-v94-a/',lambda n:n.startswith('ASSEMBLY_') and n.endswith('.json.gz'))
    need(len(assembly)==286,'all saved assembly pages')
    reserves=[];raw_assembly_bytes=0
    for number in range(286):
        budget();name='ASSEMBLY_%04d.json.gz'%number;wrapper=json.loads(assembly[name])
        need(wrapper['schema']=='exact-raw-bytes-base64-v1','old exact raw wrapper')
        packed=base64.b64decode(wrapper['base64'],validate=True)
        need(wrapper['raw']==dict(name=name,complete=True,**pin(packed)),'old saved assembly raw bytes')
        body=decompress(packed,2097152);raw_assembly_bytes+=len(body)
        need(raw_assembly_bytes<=268435456,'bounded whole historical assembly decode')
        records=json.loads(body,parse_float=str)
        need(1<=len(records)<=64,'original saved record page')
        for row in records:
            need(row['row']==len(reserves) and type(row['conditional_saved_hidden_RN64_reserve_exact']) is str,
                 'original saved reserve axis and literal')
            reserves.append(row['conditional_saved_hidden_RN64_reserve_exact'])
    need(len(reserves)==18251,'all original reference reserves copied without arithmetic')
    del assembly
    physical={'comparison_suffixes':suffix,'epigraph_A':epigraph,
        'b':actual['b'],'objective':actual['objective'],'original_problem':actual['original_problem'],
        'original_C_words':bytes(oldC),'original_b_words':bytes(oldb),
        'reference_reserves':encode(reserves)}
    need(sum(map(len,physical.values()))<=50331648,'same runtime decoded extent cap')
    members={'V97_RESULT.json':result_raw,'V97_BYTE_CLOSURE.json':closure_raw,
             'V97_REDUCTION_SUMMARY.json':summary_raw}
    arrays={}
    for role,body in physical.items():
        parts=[]
        for at in range(0,len(body),262144):
            budget();piece=body[at:at+262144];packed=gzip.compress(piece,compresslevel=6,mtime=0)
            need(decompress(packed,262144)==piece,'lossless prepared byte transport')
            name='%s_%04d.gz'%(role,at//262144);members[name]=packed
            parts.append({'name':name,'offset':at,'raw':pin(piece)})
        arrays[role]=dict(pin(body),parts=parts)
    manifest={'schema':'v98-exact-retained-original-word-transport-v1',
        'V95_archive':V95,'V97_archive':V97,'V97_result':RESULT,'V97_byte_closure':CLOSURE,
        'members':{n:pin(b) for n,b in members.items()},'arrays':arrays,
        'metadata':{'V97_result':'V97_RESULT.json','V97_byte_closure':'V97_BYTE_CLOSURE.json',
                    'V97_reduction_summary':'V97_REDUCTION_SUMMARY.json'},
        'full_actual_retained_A':pin(actual['A']),
        'omitted_existing_original_Q_prefix_bytes':10208*1176,
        'omitted_prefixes_sha256':prefixes_hash,
        'runtime_requires_whole_retained_A_digest_after_literal_copy':True}
    manifest_raw=encode(manifest);members['INPUT_MANIFEST.json']=manifest_raw
    need(sum(map(len,members.values()))<=4194304 and len(members)<=512,'private transport member cap')
    sink=io.BytesIO()
    with zipfile.ZipFile(sink,'w',compression=zipfile.ZIP_STORED) as z:
        for name,body in sorted(members.items()):
            info=zipfile.ZipInfo(name,date_time=(1980,1,1,0,0,0));info.external_attr=0o600<<16
            z.writestr(info,body)
    packed=sink.getvalue()
    need(len(packed)<=4194304 and 5747805+len(packed)<=8388608,'same normal private input total cap')
    with zipfile.ZipFile(io.BytesIO(packed)) as z:
        need(set(z.namelist())==set(members) and all(z.read(n)==b for n,b in members.items()),'complete transport readback')
    archive_pin=write('RETAINED_ORIGINAL_WORDS_DELTA.private.zip',packed)
    spec={'archive':archive_pin,'member_manifest':pin(manifest_raw),'byte_closure':CLOSURE,
          'reduction_summary':pin(summary_raw),'full_actual_retained_A':pin(actual['A'])}
    write('REDUCED_INPUT_SPEC.private.json',encode(spec))
    write('INPUT_MANIFEST.original.json',manifest_raw)
    budget()
    report={'schema':'v98-byte-transport-preparation-result-v1','completed':True,
        'source':pin(read(Path(__file__),20000)),'archive':archive_pin,
        'private_total_with_unchanged_original_parts':5747805+len(packed),
        'normal_private_total_cap':8388608,'old_parts_unchanged':True,
        'copied_retained_rows':10518,'copied_reference_reserve_strings':18251,
        'new_float_decodes':0,'new_constraint_assembly_or_reduction':0,
        'new_feature_dot_solver_model_candidate_entropy_calls':0,
        'whole_original_A_checked':ah.hexdigest(),'full_actual_retained_A':pin(actual['A']),
        'cpu_seconds_before_result':time.process_time()-C0,
        'wall_seconds_before_result':time.monotonic()-T0}
    rp=write('PREPARATION_RESULT.json',encode(report));budget()
    print(json.dumps({'completed':True,'result':rp,'archive':archive_pin,
        'private_total':5747805+len(packed),'science_calls':0,
        'cpu_seconds':time.process_time()-C0,'wall_seconds':time.monotonic()-T0},sort_keys=True))

if __name__=='__main__': main()
