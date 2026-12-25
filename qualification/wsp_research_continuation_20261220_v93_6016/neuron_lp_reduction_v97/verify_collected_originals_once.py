"""After-only byte/frame/row-copy validation; no float, reducer, model or LP calls."""
import resource,signal
resource.setrlimit(resource.RLIMIT_CPU,(8,9))
resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
resource.setrlimit(resource.RLIMIT_FSIZE,(16777216,16777216))
resource.setrlimit(resource.RLIMIT_CORE,(0,0))
signal.alarm(20)
import base64,hashlib,io,json,os,stat,struct,time,zipfile,zlib
from pathlib import Path
B=Path(__file__).resolve().parent
O=B/'actual_collected'/'verified'
ARCHIVE={'bytes':4438019,'sha256':'0a44b20e4f651886ec2aa1b3d9da47be89d0370c0d326c9a8137a15acbe03e80'}
REMOTE='/home/qian-qi/.local/hepta-research-wsp601614-row-reduction-v97/afteronly-collection-v1/V97_ORIGINALS.zip'
VERSION='66306:36462650:4438019:1797952917066840926:1797952917066840926'
INPUTS={'SAVED_GZIP_ARRAY_PAGES.packet':{'bytes':3582716,'sha256':'53850cdc848d90e1b3aef866b486d329083da89de38283a5cd224d8dd1fce33f'},'JOINT_ACTUAL_PROBLEM.original.json':{'bytes':293441,'sha256':'b9591169552f85493866f35b3c687de52c9234612ec31efdb99140eaf922d694'},'ORIGINAL_INPUT_CONTEXT.json':{'bytes':91032,'sha256':'430ac92c190ecbd7764507818f0d7ae40bd38549665cd2c5ac753eaf511da045'}}
HEADER=struct.Struct('<8sIIQ32s8s')
T0=time.monotonic();C0=time.process_time();os.umask(0o077)
def need(ok,message):
    if not ok:raise ValueError(message)
def budget():need(time.process_time()-C0<7 and time.monotonic()-T0<18,'byte validation cooperation')
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def encoded(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def read(path,cap):
    budget();fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_size<=cap,'bounded ordinary input')
        raw=f.read(cap+1);b=os.fstat(f.fileno())
        need(len(raw)==a.st_size and tuple(getattr(a,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns'))==tuple(getattr(b,k) for k in ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'whole stable input')
        return raw
def write(name,raw):
    need(name==Path(name).name,'flat output');fd=os.open(O/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    need(read(O/name,16777216)==raw,'complete output readback');return pin(raw)
def gunzip(raw,size):
    need(0<=size<=262144,'original gzip slice size');d=zlib.decompressobj(31);out=d.decompress(raw,size+1)
    need(d.eof and not d.unused_data and not d.unconsumed_tail and len(out)==size,'bounded complete gzip');return out
def main():
    for name,expected in INPUTS.items():need(pin(read(B/'inputs'/name,4194304))==expected,'fixed input before byte verification')
    O.mkdir(mode=0o700,exist_ok=False)
    write('INTENT.json',encoded({'schema':'v97-independent-after-only-byte-intent','archive':ARCHIVE,'version':VERSION,'source':pin(read(Path(__file__),20000)),'new_numeric_analysis':False,'new_solver_model_calls':0}))
    chunks=[];receipts=[]
    for offset in range(0,ARCHIVE['bytes'],65536):
        original=read(B/'actual_collected/archive_chunks'/('RESPONSE_%07d.json'%offset),200000)
        v=json.loads(original);q=v['q'];r=json.loads(v['response']['content'][0]['text'])
        need(not v['response'].get('isError') and q=={'host':'rog','path':REMOTE,'expected_version':VERSION,'offset':offset,'limit':65536},'fixed read request')
        raw=base64.b64decode(r['data_base64'],validate=True);end=min(offset+65536,ARCHIVE['bytes'])
        need(r['offset']==offset and r['next_offset']==end and r['path']==REMOTE and r['size']==ARCHIVE['bytes'] and r['version']==VERSION and r['eof']==(end==ARCHIVE['bytes']),'whole immutable archive range')
        need(len(raw)==end-offset and hashlib.sha256(raw).hexdigest()==r['chunk_sha256'],'independent chunk digest')
        need(read(B/'actual_collected/archive_chunks'/('BLOCK_%07d.bin'%offset),65536)==raw,'same retained block')
        chunks.append(raw);receipts.append({'offset':offset,'end':end,'chunk':pin(raw),'original_response':pin(original)})
    raw=b''.join(chunks);del chunks;need(pin(raw)==ARCHIVE,'whole archive')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        need(len(z.namelist())==len(set(z.namelist()))==38,'exact unique 38 archive members')
        idx_raw=z.read('ORIGINAL_FILE_INDEX.json');idx=json.loads(idx_raw)
        need(idx['original_count']==37 and len(idx['files'])==37 and idx['original_bytes']==12408225,'fixed complete original inventory')
        need(set(z.namelist())=={'ORIGINAL_FILE_INDEX.json'}|{r['name'] for r in idx['files']},'no undeclared archive members')
        need(sum(x.file_size for x in z.infolist())==12408225+len(idx_raw),'bounded archive extent')
        data={}
        for row in idx['files']:
            budget();body=z.read(row['name']);need(pin(body)=={k:row[k] for k in ('bytes','sha256')},'every original member and CRC')
            data[row['name']]=body
    completion=json.loads(data['COMPLETION.json']);result=json.loads(data['artifacts/RESULT.json'])
    need(pin(data['COMPLETION.json'])=={'bytes':7680,'sha256':'3cc8edf271c52a3c44330530b811bfd46ae5399ab3026230e0b522ab24bf42e1'},'owner identity')
    need(pin(data['artifacts/RESULT.json'])=={'bytes':5419,'sha256':'124342cc0b30fa2804e9a0f0c81286b307f467f5f8498fd3f539f7b488442049'},'scientific result identity')
    need(completion['analysis_completed'] and result['completed'] and result['solver_calls']==result['model_calls']==0,'actual after-only outcome')
    for row in completion['present_artifacts']:need(pin(data['artifacts/'+row['name']])=={k:row[k] for k in ('bytes','sha256')},'32 owner artifact bindings')
    index=json.loads(data['artifacts/EVIDENCE_INDEX.json'])
    need(pin(data['artifacts/EVIDENCE_INDEX.json'])=={k:result['index'][k] for k in ('bytes','sha256')},'result binds index')
    need(not index['poisoned'] and not index['io_errors'] and index['all_part_prefix_bytes_read_back'],'successful packet closeout')
    parts=[]
    for number,item in enumerate(index['parts']):
        need(item['name']=='EVIDENCE_PART_%02d.bin'%number and item['readback_complete'] and item['fsync_succeeded'],'28 complete ordered parts')
        body=data['artifacts/'+item['name']];need(pin(body)=={k:item[k] for k in ('bytes','sha256')},'each part digest');parts.append(body)
    need(len(parts)==28,'all empty suffix parts present');stream=b''.join(parts);del parts
    need(pin(stream)=={'bytes':index['stream_actual_prefix_bytes'],'sha256':index['stream_actual_prefix_sha256']},'whole frame stream')
    need(index['record_attempts']==index['completed_records']==len(index['records'])<=4608,'complete frames')
    frames={};cursor=0
    for ordinal,r in enumerate(index['records']):
        budget();magic,n,nlen,size,digest,reserved=HEADER.unpack_from(stream,cursor)
        need(magic==b'HTAPF002' and n==ordinal and reserved==bytes(8) and 1<=nlen<=120 and size<=2097152,'frame header')
        name=stream[cursor+64:cursor+64+nlen].decode('ascii');body=stream[cursor+64+nlen:cursor+64+nlen+size]
        need(name==r['name']==Path(name).name and name not in frames and r['ordinal']==ordinal and r['offset']==cursor,'unique contiguous frame')
        need(pin(body)=={k:r[k] for k in ('bytes','sha256')} and hashlib.sha256(body).digest()==digest,'each original frame bytes')
        need(r['completed'] and r['frame_bytes_expected']==r['frame_bytes_written']==64+nlen+size and r['payload_bytes_written']==size,'full frame extents')
        frames[name]=body;cursor+=64+nlen+size
    need(cursor==len(stream),'exact frame stream EOF');del stream,data
    summary=json.loads(frames['REDUCTION_SUMMARY.json']);replay=json.loads(frames['INDEPENDENT_ROW_REPLAY.json'])
    need(replay==result['independent_replay'] and replay['passed'],'actual independent proof result')
    kept=summary['kept_original_row_indices'];need(kept==sorted(set(kept)) and len(kept)==10518 and kept[-310:]==list(range(18251,18561)),'whole retained row map')
    proofs=[]
    for first in range(0,18251,64):
        item=json.loads(frames['IMPLICATIONS_%05d.json'%first]);need(item['first']==first and item['last']==min(first+64,18251),'whole implication page order');proofs.extend(item['records'])
    need(len(proofs)==18251 and [r['row_id'] for r in proofs]==list(range(18251)),'every original comparison proof retained')
    need(sorted(r['row_id'] for r in proofs if r['kept'])==kept[:-310],'saved implications and retained map agree')
    tallies={'constant_true':0,'constant_false':0,'nonzero':0,'removed_nonzero':0,'removed_equal_threshold':0,'removed_stronger_threshold':0}
    for r in proofs:
        tallies[r['kind']]+=1
        if r['kind']=='nonzero' and not r['kept']:
            tallies['removed_nonzero']+=1
            slack=int(r['effective_rhs_slack_exact']['numerator'])
            need(slack>=0,'saved nonnegative implication slack')
            tallies['removed_equal_threshold' if slack==0 else 'removed_stronger_threshold']+=1
    # Independently decode only retained bytes, never evaluate numerical rows.
    arrays={};gzip_count=0;gzip_raw_bytes=0
    for label,item in summary['reduced_arrays'].items():
        chunks=[];at=0
        for part in item['parts']:
            budget();entry=json.loads(frames[part['logical_name']]);packed=base64.b64decode(entry['gzip_base64'],validate=True)
            need(entry['offset']==part['offset']==at and pin(packed)==entry['gzip']==part['gzip'],'same retained compressed row bytes')
            body=gunzip(packed,entry['raw']['bytes']);need(pin(body)==entry['raw']==part['raw'],'same decompressed row slice')
            chunks.append(body);at+=len(body);gzip_count+=1;gzip_raw_bytes+=len(body)
        body=b''.join(chunks);need(pin(body)=={k:item[k] for k in ('bytes','sha256')},'whole reduced array');arrays[label]=body
    need(arrays['original_problem']==read(B/'inputs/JOINT_ACTUAL_PROBLEM.original.json',4194304),'unchanged entire original problem')
    origin=json.loads(read(B/'inputs/ORIGINAL_INPUT_CONTEXT.json',4194304));packet=read(B/'inputs/SAVED_GZIP_ARRAY_PAGES.packet',4194304)
    compressed={};at=0
    for ordinal,r in enumerate(origin['original_gzip_records']):
        magic,n,nlen,size,digest,reserved=HEADER.unpack_from(packet,at);name=packet[at+64:at+64+nlen].decode('ascii');body=packet[at+64+nlen:at+64+nlen+size]
        need(magic==b'HLPR0001' and n==ordinal and reserved==bytes(8) and name==r['name'] and r['offset']==at,'original saved input frame')
        need(pin(body)=={k:r[k] for k in ('bytes','sha256')} and hashlib.sha256(body).digest()==digest,'original gzip member identity');compressed[name]=body;at+=64+nlen+size
    need(at==len(packet) and len(compressed)==438,'all original gzip inputs')
    problem=json.loads(arrays['original_problem']);mapped=0;used=set();raw_count=0;original_a_hash=hashlib.sha256();original_b_hash=hashlib.sha256()
    def original_array(item):
        nonlocal raw_count
        parts=[];offset=0
        for part in item['gzip_parts']:
            r=part['gzip'];name=r['name'];need(name not in used and part['offset']==offset,'one original compressed member')
            packed=compressed[name];need(pin(packed)=={k:r[k] for k in ('bytes','sha256')},'whole original compressed digest')
            body=gunzip(packed,part['raw_bytes']);need(hashlib.sha256(body).hexdigest()==part['raw_sha256'],'original full slice hash')
            parts.append(body);used.add(name);offset+=len(body);raw_count+=len(body)
        body=b''.join(parts);need(pin(body)=={k:item[k] for k in ('bytes','sha256')},'whole original numeric page');return body
    nextrow=0
    for page in problem['matrix_pages']:
        budget();first,last=page['first'],page['last'];need(first==nextrow,'full old row coverage');a=original_array(page['A']);b=original_array(page['b']);original_a_hash.update(a);original_b_hash.update(b)
        while mapped<len(kept) and first<=kept[mapped]<last:
            old=kept[mapped]-first
            need(arrays['A'][mapped*2488:(mapped+1)*2488]==a[old*2488:(old+1)*2488] and arrays['b'][mapped*8:(mapped+1)*8]==b[old*8:(old+1)*8],'independent retained row equals exact original words');mapped+=1
        nextrow=last
    objective=original_array(problem['objective'])
    need(mapped==10518 and nextrow==18561 and used==set(compressed) and raw_count==46330744,'full original array and output byte coverage')
    need(objective==arrays['objective'] and original_a_hash.hexdigest()==summary['input_array_sha256'] and original_b_hash.hexdigest()==summary['input_rhs_sha256'],'same objective and original array identities')
    write('V97_ORIGINALS.private.zip',raw)
    for name in ('REDUCTION_SUMMARY.json','INDEPENDENT_ROW_REPLAY.json','ORIGINAL_NUMERIC_CONTRACT.json','INPUT_ARRAYS_BOUND.json','BOOT_INTENT.json'):write(name,frames[name])
    write('ORIGINAL_FILE_INDEX.json',idx_raw)
    write('EVIDENCE_INDEX.json',encoded(index))
    for name,expected in INPUTS.items():need(pin(read(B/'inputs'/name,4194304))==expected,'same fixed input after byte verification')
    budget()
    report={'schema':'v97-independent-after-only-byte-closure-v1','completed':True,'source':pin(read(Path(__file__),20000)),'archive':ARCHIVE,'version':VERSION,'transport_blocks':receipts,'archive_originals':idx['files'],'original_count':37,'original_bytes':12408225,'artifact_count':32,'artifact_bytes':12398138,'frame_count':len(index['records']),'frame_stream_bytes':cursor,'frame_stream_sha256':index['stream_actual_prefix_sha256'],'original_comparison_proof_records':len(proofs),'retained_rows_compared_by_bytes':mapped,'retained_columns':311,'all_310_epigraph_rows_preserved':True,'old_comparison_rows':18251,'kept_comparison_rows':10208,'proof_record_tallies':tallies,'retained_gzip_slices':gzip_count,'retained_raw_array_bytes':gzip_raw_bytes,'original_gzip_slices':len(used),'original_raw_array_bytes':raw_count,'original_problem_and_objective_preserved':True,'numeric_analyses_replayed':0,'new_solver_model_feature_entropy_calls':0,'independent_mathematical_replay':result['independent_replay'],'cpu_seconds_before_result':time.process_time()-C0,'wall_seconds_before_result':time.monotonic()-T0}
    rp=write('LOCAL_BYTE_CLOSURE_RESULT.json',encoded(report));budget()
    print(json.dumps({'completed':True,'result':rp,'frames':len(index['records']),'retained_rows':mapped,'tallies':tallies,'new_numeric_analysis':False,'cpu_seconds':time.process_time()-C0,'wall_seconds':time.monotonic()-T0},sort_keys=True))
if __name__=='__main__':main()
