"""Independent byte/layout reader. No probability updates or scientific codec calls."""
import ast,hashlib,struct,zipfile
from pathlib import Path
import audit_common as A
METHODS=('gaussian','direct','rho_1_128','rho_0','known_law_oracle')
FAMILIES=(('markov_iid',8),('markov_high_hazard',4))
HEADER=struct.Struct('<8sIIQ');FRAME=struct.Struct('<4sBBHIIII');FOOTER=struct.Struct('<8sIQ32s')
def words_finite(raw,nonnegative=False):
    A.need(len(raw)%8==0,'WHOLE_U64_PAYLOAD')
    for (w,) in struct.iter_unpack('<Q',raw):
        A.need(((w>>52)&2047)!=2047,'SAVED_F64_FINITE_BITS')
        if nonnegative:A.need(not(w>>63) or (w&((1<<63)-1))==0,'NONNEGATIVE_MASS_BITS_NEGATIVE_ZERO_ALLOWED')
def read_trace(p,family_index,model_ids,expected):
    A.need(p.stat().st_size<=96*A.MIB,'TRACE_FILE_CAP')
    logical=hashlib.sha256(b'hepta.new-seed.raw-state-bits.v1')
    with p.open('rb') as f:
        header=A.exact(f,HEADER.size)
        A.need(HEADER.unpack(header)==(b'HPTNSD01',1,4160,10387584),'TRACE_ENVELOPE')
        stream=hashlib.sha256(header);slots=frame_bytes=0
        for ordinal in range(4160):
            A.tick();raw=A.exact(f,FRAME.size)
            magic,version,sparse,reserved,n,kept,mn,maskn=FRAME.unpack(raw)
            local,cursor=(ordinal//130),(ordinal%130)//2
            flow=family_index*32+local
            order=('gaussian','direct') if cursor==0 or (flow+cursor)%2==0 else ('direct','gaussian')
            method=order[ordinal%2]
            length=2178 if method=='gaussian' else 2 if cursor==0 else 2*cursor*(cursor+1)
            A.need((magic,version,reserved)==(b'HGF1',1,0) and sparse==int(method=='direct') and n==length,'FRAME_IDENTITY_AND_DIMENSION')
            A.need(0<=kept<=n and 0<=mn<=2016 and maskn==((n+7)//8 if sparse else 0),'FRAME_BOUNDS')
            A.need(sparse or kept==n,'DENSE_WORD_COUNT')
            body=A.exact(f,mn+maskn+8*kept);checksum=A.exact(f,32)
            A.need(A.sha(raw+body)==checksum.hex(),'FRAME_DIGEST')
            stream.update(raw);stream.update(body);stream.update(checksum)
            meta=A.loads(body[:mn]);wanted={'flow':flow,'cursor':cursor,'method':method,'model_id':model_ids[method]}
            A.need(meta==wanted and type(meta['flow']) is int and type(meta['cursor']) is int,'EXACT_FRAME_METADATA')
            A.need(body[:mn]==A.canonical(meta),'CANONICAL_FRAME_METADATA')
            mask=body[mn:mn+maskn];stored=body[mn+maskn:]
            words_finite(stored,True)
            if sparse:
                A.need(sum(x.bit_count() for x in mask)==kept,'SPARSE_POPULATION')
                A.need(n%8==0 or mask[-1]>>(n%8)==0,'UNUSED_MASK_BITS')
                A.need(all(w!=0 for(w,)in struct.iter_unpack('<Q',stored)),'NO_STORED_POSITIVE_ZERO')
                full=bytearray(n*8);j=0
                for i in range(n):
                    if mask[i//8]&(1<<(i%8)):
                        full[i*8:i*8+8]=stored[j*8:j*8+8];j+=1
                A.need(j==kept,'SPARSE_EXACT_COVERAGE')
            else:full=stored
            logical.update(struct.pack('<II',mn,n));logical.update(body[:mn]);logical.update(full)
            slots+=n;frame_bytes+=len(raw)+len(body)+32
            A.COUNTS['trace_frames']+=1;A.COUNTS['trace_slots']+=n;A.COUNTS['trace_stored_words']+=kept
        footer=FOOTER.unpack(A.exact(f,FOOTER.size))
        A.need(footer==(b'HNSDDONE',4160,frame_bytes,stream.digest()),'TRACE_FOOTER_AND_STREAM_DIGEST')
        A.need(slots==10387584 and not A.read_part(f,1),'TRACE_COMPLETE_NO_TRAILING_BYTES')
    got={'frames':4160,'slots':slots,'bytes':p.stat().st_size,'original_state_bits_sha256':logical.hexdigest()}
    A.need(got==expected,'TRACE_INFO_ORIGINAL_BITS')
    return got
def read_baseline_logs(p,records):
    with p.open('rb') as f:
        A.need(A.exact(f,6)==b'\x93NUMPY','NPY_MAGIC')
        v=A.exact(f,2);A.need(v in (b'\x01\x00',b'\x02\x00'),'NPY_VERSION')
        hsize=struct.unpack('<H' if v==b'\x01\x00' else '<I',A.exact(f,2 if v==b'\x01\x00' else 4))[0]
        A.need(hsize<=65536,'NPY_HEADER_CAP')
        hdr=ast.literal_eval(A.exact(f,hsize).decode('latin1'))
        A.need(hdr=={'descr':'<f8','fortran_order':False,'shape':(2,32,65,12,2)},'BASELINE_ARRAY_EXACT_LAYOUT')
        for method in METHODS[2:4]:
            for record in records:
                hashes=record['baseline_log_state_sha256'][method]
                A.need(type(hashes) is list and len(hashes)==65,'ALL_65_LOG_IDENTITIES')
                for h in hashes:
                    b=A.exact(f,192);words_finite(b)
                    A.need(A.sha(b)==h,'SAVED_ORIGINAL_LOG_SLAB_SHA')
                    A.COUNTS['baseline_log_slabs']+=1
        A.need(not A.read_part(f,1),'NPY_TRAILING_BYTES')
def family_inputs(folder,group):
    family,den=FAMILIES[group]
    rows=A.document(folder/'INPUTS.json',65536)
    A.need(type(rows) is list and len(rows)==32,'FAMILY_32_MIRROR_FLOWS')
    keys={'family','family_index','pair','seed','mirror','hazard_denominator','latent_truth','observations'}
    for pair in range(16):
        for parity,mirror in enumerate((1,-1)):
            row=rows[2*pair+parity]
            A.need(set(row)==keys,'EXACT_INPUT_FIELDS')
            for k in ('family_index','pair','seed','mirror','hazard_denominator'):A.need(type(row[k]) is int,'INTEGER_INPUT_IDENTITY')
            A.need((row['family'],row['family_index'],row['pair'],row['seed'],row['mirror'],row['hazard_denominator'])==
                   (family,group,pair,202701030900000+10000*group+pair,mirror,den),'PREDECLARED_NEW_SEEDS')
            for k in ('observations','latent_truth'):
                A.need(len(row[k])==64 and all(type(x)is int and x in (-1,1) for x in row[k]),'SAVED_SIGNS')
        for k in ('observations','latent_truth'):
            A.need(rows[2*pair+1][k]==[-x for x in rows[2*pair][k]],'EXACT_DEPENDENT_MIRROR')
    lines=A.read(folder/'RECORDS.jsonl',8*A.MIB).splitlines(keepends=True)
    A.need(len(lines)==32 and all(x.endswith(b'\n') and len(x)<=262144 for x in lines),'FULL_BOUNDED_RECORDS')
    records=[A.loads(x) for x in lines]
    extra={'flow','steps','oracle','initial_summary','baseline_log_state_sha256','metrics','per_step_scores'}
    for local,(row,record) in enumerate(zip(rows,records)):
        A.need(set(record)==keys|extra and all(record[k]==v for k,v in row.items()),'RECORD_INPUT_BYTE_PROJECTION')
        A.need(type(record['flow'])is int and record['flow']==group*32+local,'FLOW_ORDER')
        A.need(set(record['steps'])==set(METHODS[:4]) and set(record['metrics'])==set(METHODS) and set(record['per_step_scores'])==set(METHODS),'ALL_FIXED_METHODS')
        A.need(set(record['initial_summary'])==set(METHODS[:2]) and set(record['baseline_log_state_sha256'])==set(METHODS[2:4]),'INITIAL_AND_LOG_METHODS')
        for values in record['initial_summary'].values():
            A.need(len(values)==6,'SIX_INITIAL_SUMMARIES')
            for x in values:A.finite(x)
        for method in METHODS[:4]:
            timeline=record['steps'][method]
            A.need(len(timeline)==64,'COMPLETE_STEP_TIMELINE')
            for step in timeline:
                A.need(len(step)==(10 if method in METHODS[:2] else 5),'STEP_SHAPE')
                for x in step:A.finite(x)
                A.need(0<step[0]<1 and step[1]>0 and step[2]>0 and step[3]>0,'INTERIOR_SAVED_STEP')
        A.need(len(record['oracle'])==64,'SAVED_ORACLE_TIMELINE')
        for rowq in record['oracle']:
            A.need(len(rowq)==4 and all(type(x)is str and x.isascii() and x.isdigit() and len(x)<=110 for x in rowq),'INTEGER_ORACLE_SERIALIZATION')
            qn,qd,fn,fd=map(int,rowq)
            A.need(0<qn<qd and 0<fn<fd and max(qd.bit_length(),fd.bit_length())<=342,'SAVED_ORACLE_DOMAIN')
        A.COUNTS['saved_records']+=1
    return records
def archive_family(science,folder,declared):
    manifest=A.document(folder/'MANIFEST.json',65536)
    expected_names={'INPUTS.json','PROTOCOL.json','BASELINE_LOG_JOINT.npy','RECORDS.jsonl','STATES.f64b','TRACE_INFO.json'}
    A.need(set(manifest)==expected_names,'FAMILY_MANIFEST_EXACT_SET')
    for name,d in manifest.items():A.need(A.hash_file(folder/name)==d,'FAMILY_LOCAL_MANIFEST')
    zip_path=science/(folder.name+'.RAW.zip')
    A.need(A.hash_file(zip_path)==declared and declared['bytes']<=120*A.MIB,'ORIGINAL_RAW_ARCHIVE')
    with zipfile.ZipFile(zip_path) as z:
        infos=z.infolist();A.need(len(infos)==7 and set(z.namelist())==expected_names|{'MANIFEST.json'},'RAW_ARCHIVE_EXACT_SET')
        for info in infos:
            A.need(not info.is_dir() and not info.flag_bits&1 and info.compress_type==zipfile.ZIP_STORED,'ORIGINAL_UNCOMPRESSED_RAW_MEMBER')
            local=A.hash_file(folder/info.filename);A.need(info.file_size==local['bytes'],'ZIP_MEMBER_LENGTH')
            h=hashlib.sha256();n=0
            with z.open(info) as f:
                while True:
                    b=A.read_part(f,A.MIB)
                    if not b:break
                    n+=len(b);A.need(n<=128*A.MIB,'ZIP_MEMBER_READ_CAP');h.update(b)
            A.need({'bytes':n,'sha256':h.hexdigest()}==local,'ZIP_CRC_AND_MEMBER_SHA_MATCH_LOCAL')
            A.COUNTS['archive_members_checked']+=1
    A.need(sum((folder/x).stat().st_size for x in expected_names|{'MANIFEST.json'} if x!='STATES.f64b')<=16*A.MIB,'ALL_SIDECAR_BYTES')
    return {'archive':declared,'members':7,'all_members_CRC_SHA_lengths_match':True}
