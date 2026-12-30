"""Replay the 92 pinned split bundles, never load a model or execute a member.
All file recovery is byte verification in memory. No archive extraction to disk.
--available keeps fully present groups and enumerates outstanding ones.
--limit N requests the original 39 groups plus the next N by encoded bytes.
"""
import argparse,ast,io,json,math,re,stat,struct,tarfile,zipfile,zlib
from collections import Counter
from hashlib import sha1,sha256
from pathlib import Path,PurePosixPath as P

PAYLOAD='e06ad50ce7503b65039d2bcccd4a8b55ee23d794168adf3a5485d00fa0410a64'
MACHINE='4d11e43d637eb9e0018cc79a9e463d1c29b98b46f53bfd7a02ecdf96e4052981'
ORDER='1b30c7835338e3761e8ce4dc7cbaf238c32bb4f2a6da34d77a8edb66467c2054'
EXTRA='4ee9401952fcb010c94ccb3bfa7f5d8b821c60f5a6b8cfb001621347697c8ff1'
OID=re.compile('[0-9a-f]{40}')
HEX=re.compile('[0-9a-f]{64}')
STOP=re.compile(r'(?i)(?:^|[/_.-])(?:logs?|stdout|stderr|private|secret[s]?|passwords?|tokens?|devices?|personal|phone|android|auth|crash|env|environment|credential[s]?|screenshot[s]?|traceback|messages?|user|private[-_]data)(?:[/_.-]|$)')
M=1<<20
PT={'.pt','.pth','.ckpt'}
NP={'.npy','.npz','.safetensors'}
def need(ok,tag):
    if not ok:raise ValueError(tag)
def digest(b):return sha256(b).hexdigest()
def git(b):
    g=sha1(b'blob %d\0'%len(b));g.update(b)
    return g.hexdigest()
def packed(x):return json.dumps(x,separators=(',',':'),ensure_ascii=True,allow_nan=False,sort_keys=True).encode()
def pinned(path,expected):
    b=path.read_bytes()
    need(digest(b)==expected,'pinned_input')
    return json.loads(b)
def pathok(name):
    p=P(name)
    return not p.is_absolute() and '..' not in p.parts and '\\'not in name and not STOP.search(name)
def data_at(cache,oid,lim):
    need(OID.fullmatch(oid),'invalid_git_id')
    p=cache/oid
    need(not p.is_symlink() and p.is_file(),'cache_missing')
    need(p.stat().st_size<=lim,'cache_size_limit')
    b=p.read_bytes()
    need(git(b)==oid,'git_mismatch')
    return b
def inflate(data,budget):
    need(0<budget<=128*M,'expansion_budget')
    d=zlib.decompressobj(31)
    out=d.decompress(data,budget+1)
    need(len(out)<=budget and d.eof and not d.unused_data and not d.unconsumed_tail,'gzip_boundary')
    return out

def queue_info(payload,source):
    tra=payload['transport']
    prior={j for j,_ in tra['extra_recovery']}|{9880}
    sequence=sorted(tra['manifest_rows'],key=lambda r:(r[0]not in prior,r[3],r[0]))
    q=[]
    for j,mode,size,nbytes,mismatch,ids,sizes in sequence:
        need(not mismatch and len(ids)==len(sizes)and sum(sizes)==nbytes and size<=64*M,'prior_partition')
        if j in prior:continue
        for i,size in zip(ids,sizes):
            p,b,_,t=source[i-1]
            need(pathok(p),'transport_path')
            q.append([p,b,size,t])
    need(len(prior)==39 and len(sequence)==92 and len(q)==len(set(r[1]for r in q))==505 and
        sum(x[2]for x in q)==228785493 and digest(packed(q))==EXTRA,'queue_order')
    return q,sequence

def recover(cache,row,source,machine):
    j,mode,original_bytes,encoded_bytes,_,ids,sizes=row
    meta_oid=machine[j-1][1]
    manifest=json.loads(data_at(cache,meta_oid,2*M))
    g=manifest.get('original',manifest)
    parts=g.get('ordered_parts',g.get('parts'))
    src_sha,src_oid=(g['archive_sha256'],g['original_git_blob'])if mode=='ordered'else(
        g['sha256'],g.get('source_git_blob_sha1',g.get('oid')))
    need(len(parts)==len(ids)and OID.fullmatch(src_oid) and HEX.fullmatch(src_sha),'manifest_fields')
    result=bytearray()
    accepted=sha256()
    for i,(part,k,n)in enumerate(zip(parts,ids,sizes,strict=True)):
        path,oid,_,_=source[k-1]
        need(pathok(path) and part['offset']==len(result),'piece_order')
        b=data_at(cache,oid,500000)
        need(len(b)==n and digest(b)==part.get('encoded_sha256',part.get('sha256')) and
             part.get('git_blob_sha1',part.get('oid',oid))==oid,'piece_binding')
        accepted.update(bytes.fromhex(oid)+sha256(b).digest())
        if mode=='gzip':
            need(part['index']==i and part['encoding']=='gzip-single-member'and n==part['encoded_bytes'] and
                 0<part['decoded_bytes']<=M,'piece_field')
            b=inflate(b,part['decoded_bytes'])
            need(len(b)==part['decoded_bytes']and digest(b)==part['decoded_sha256'],'decoded_piece')
        else:need(part['bytes']==n,'raw_piece')
        result.extend(b)
    need(len(result)==original_bytes and digest(result)==src_sha and git(result)==src_oid,'original_binding')
    return result,manifest,dict(ordered_pieces=accepted.hexdigest(),original_sha256=src_sha,original_git=src_oid)


def npy(data,total=None):
    total=len(data)if total is None else total
    need(data[:6]==b'\x93NUMPY'and data[6]in(1,2,3)and data[7]==0,'array_magic')
    start=10 if data[6]==1 else 12
    n=int.from_bytes(data[8:start],'little')
    need(n<=65536 and n>0 and start+n<=len(data)and data[start+n-1]==10,'array_header')
    h=data[start:start+n].decode('utf-8'if data[6]==3 else 'latin1')
    need(not re.search(r'[^0-9A-Za-z_\'"<>=|:,.{}() \n]',h),'unsupported_header')
    meta=ast.literal_eval(h)
    need(type(meta)is dict and set(meta)=={'descr','shape','fortran_order'}and
        type(meta['descr'])is str and type(meta['shape'])is tuple and type(meta['fortran_order'])is bool
        and len(meta['shape'])<=24 and all(type(x)is int and 0<=x<=1<<32 for x in meta['shape']),'array_descriptor')
    m=re.fullmatch(r'[<>|=]([iubfUSVc])(\d{1,6})',meta['descr'])
    need(m,'object_or_unsupported_dtype')
    size=math.prod(meta['shape'])
    stride=int(m[2])*(4 if m[1]=='U'else 1)
    need(stride>0 and size*stride==total-start-n,'array_size')
    return meta['descr'],meta['shape'],size,total-start-n

def inner_header(archive,entry):
    with archive.open(entry)as f:
        prefix=f.read(8)
        need(len(prefix)==8 and prefix[:6]==b'\x93NUMPY','array_magic')
        nbytes=2 if prefix[6]==1 else 4
        length=f.read(nbytes)
        n=int.from_bytes(length,'little')
        need(0<n<=65536 and 8+nbytes+n<=entry.file_size,'array_header')
        return npy(prefix+length+f.read(n),entry.file_size)

def tensor(data):
    need(len(data)>=10,'safetensor_length')
    n=int.from_bytes(data[:8],'little')
    need(2<=n<=min(4*M,len(data)-8),'safetensor_header')
    header=json.loads(data[8:8+n])
    widths={'F32':4,'F16':2,'BF16':2,'F64':8,'I64':8,'I32':4,'I16':2,'I8':1,'U8':1,'BOOL':1}
    checks=[]
    for k,v in header.items():
        if k=='__metadata__':continue
        a,b=v['data_offsets'];dtype=v['dtype'];shape=v['shape']
        need(dtype in widths and len(shape)<=24 and all(type(x)is int and 0<=x<=1<<32 for x in shape)
             and type(a)is type(b)is int and b-a==math.prod(shape)*widths[dtype],'safetensor_size')
        checks.append((a,b,dtype,tuple(shape)))
    end=0
    for a,b,dtype,shape in sorted(checks):
        need(a==end,'safetensor_overlap')
        end=b
    need(end==len(data)-8-n,'safetensor_end')
    return [(d,s,math.prod(s),b-a)for a,b,d,s in checks]

def torch_directory(data):
    # Inspection stops at ZIP central directory. No unpickling, no reads of
    # data.pkl, metadata objects, storage records, or TorchScript sources.
    # Local records are checked using only fixed header magic, no extraction.
    if not zipfile.is_zipfile(io.BytesIO(data)):return Counter(pt_opaque=1)
    with zipfile.ZipFile(io.BytesIO(data))as arc:
        entries=arc.infolist()
        need(len(entries)<32768,'torch_directory_size')
        storages=[m for m in entries if re.search(r'(?:^|/)data/[0-9]+$',m.filename)]
        broken=[e for e in entries if e.header_offset<0 or data[e.header_offset:e.header_offset+4]!=b'PK\x03\x04']
        return Counter(pt_zip_directories=1,pt_storage_records=len(storages),
            pt_inconsistent_local_files=int(bool(broken)),pt_inconsistent_header_records=len(broken),
            pt_inconsistent_storage_records=sum(e in storages for e in broken),
            pt_inconsistent_pickle_headers=sum(P(e.filename).name=='data.pkl'for e in broken),
            pt_declared_storage_bytes=sum(s.file_size for s in storages),
            pt_has_data_pickle_entry=int(any(P(e.filename).name=='data.pkl'for e in entries)))

def kind(name):
    p=P(name).name.lower()
    if re.search(r'prediction|feature|input|activations?|encoded|logits|targets?|scores?|label|observation',p):
        return 'feature_or_output'
    if re.search(r'weight|checkpoint|candidate|head|model|parameter|state_dict|learn|selected',p):
        return 'parameter_candidate'
    return 'unassigned'

class Tally:
    def __init__(self):
        self.count=Counter()
        self.roles=Counter()
        self.shapes=Counter()
        self.bad=Counter()
        self.content=[]
        self.invalid_pt=[]
    def arrays(self,ext,blob):
        if ext=='.npy':return [npy(blob)]
        if ext=='.safetensors':return tensor(blob)
        rows=[]
        with zipfile.ZipFile(io.BytesIO(blob))as z:
            es=z.infolist()
            need(len(set(x.filename for x in es))==len(es)<4096 and sum(e.file_size for e in es)<=64*M,
                 'npz_extent')
            state_fields={'state_density.npy','state_boundary.npy','state_drift.npy','state_cost.npy'}
            keys={e.filename for e in es}
            is_state=state_fields<=keys
            if {'audio.npy','video.npy','y.npy','elapsed_seconds.npy'}<=keys:
                self.count['audiovisual_input_groups']+=1
            if keys=={'mean.npy','scale.npy'}:
                self.count['normalizer_groups']+=1
            if keys&{'weight.npy','weights.npy','bias.npy','parameters.npy','kernel.npy'}:
                self.count['named_weight_groups']+=1
            if is_state:self.count['state_archives']+=1
            if set(['parameter_vjp.npy','input_vjp.npy'])<=set(e.filename for e in es):
                self.count['stored_vjp_archives']+=1
            for e in es:
                numerical_message=is_state and e.filename=='state_message.npy'
                need((pathok(e.filename)or numerical_message) and P(e.filename).suffix=='.npy'
                     and not e.flag_bits&1,'npz_entry')
                arr=inner_header(z,e)
                if numerical_message:
                    need(arr[0]in ('<f4','<f8','<f2'),'non_numerical_message')
                    self.count['numerical_state_message_headers']+=1
                rows.append(arr)
        return rows
    def member(self,name,n,read):
        ext=P(name).suffix.lower()
        self.count['regular_files']+=1
        self.count['regular_bytes']+=n
        if not pathok(name):
            self.count['skipped_path']+=1
            return
        if ext not in NP|PT:
            if ext in {'.pkl','.pickle','.bin','.h5','.hdf5','.onnx'}:self.count['opaque_data_hint']+=1
            return
        self.roles[ext+'_'+kind(name)]+=1
        try:
            need(n<=64*M,'container_extent')
            data=read()
            need(len(data)==n,'container_length')
            if ext in PT:
                c=torch_directory(data)
                self.count.update(c)
                if c['pt_inconsistent_header_records']:
                    self.invalid_pt.append(digest(data))
                    self.count['pt_inconsistent_tamper_name']+=('tamper'in name.lower())
            else:
                shapes=self.arrays(ext,data)
                self.count['numeric_containers']+=1
                self.count['arrays']+=len(shapes)
                for dtype,shape,size,nbytes in shapes:
                    self.shapes[dtype+' '+','.join(str(x)for x in shape)]+=1
                    self.count['array_entries']+=size
                    self.count['array_bytes']+=nbytes
            self.content.append((digest(data),ext,kind(name)))
            self.count['containers_by_header']+=1
        except Exception as e:self.bad[err(e)]+=1

def err(exc):
    if isinstance(exc,ValueError)and re.fullmatch('[a-z_]{2,42}',str(exc)):return str(exc)
    return type(exc).__name__

def directory(data,g,mode,rank):
    audit=Tally()
    facts={}
    if mode=='ordered' or g.get('logical_path','').endswith('.json'):
        # Hash-only read. A JSON result is not evidence of a serialized tensor.
        return dict(format='opaque_json'),audit
    if data.startswith(b'PK\x03\x04'):
        facts['format']='zip'
        with zipfile.ZipFile(io.BytesIO(data))as z:
            entries=z.infolist()
            need(len(entries)<32768,'directory_extent')
            for e in entries:
                if e.is_dir()or stat.S_ISLNK(e.external_attr>>16):continue
                audit.member(e.filename,e.file_size,lambda:z.read(e))
        return facts,audit
    raw=inflate(data,128*M)
    facts['format']='gzip_tar'
    with tarfile.open(fileobj=io.BytesIO(raw),mode='r:')as tf:
        files=[]
        for e in tf:
            need(len(files)<=32768,'member_limit')
            if e.isfile()and not e.issparse():files.append(e)
        if 'member_manifest_sha256'in g:
            ms=[e for e in files if e.name=='ARCHIVE_MEMBERS.json']
            need(len(ms)==1 and ms[0].size<=4*M,'inner_index_missing')
            h=ms[0];x=tf.extractfile(h).read()
            need(digest(x)==g['member_manifest_sha256'],'inner_index_digest')
            index=json.loads(x)
            other={e.name:e for e in files if e is not h}
            rows=index['files']
            need(len(other)==len(rows)==len(files)-1==g['member_count']-1 and
                 sum(e.size for e in other.values())==g['original_member_bytes'],'inner_totals')
            matched=skipped=0
            reference_sources={
                'programs.py':'b0520c6e776af18cabc06a4597ca82fc94580684c2ceb74d5488ace11ad460d3',
                'cost_replay.py':'1647979b841b9c0ef220fda1be044e1ebab28242a3e9b4fef6f2312a6fd9eb50'}
            verified_equations=0
            for item in rows:
                name=index['source_name']+'/'+item['path']
                need(name in other and HEX.fullmatch(item['sha256']),'inner_index_path')
                e=other.pop(name)
                need(e.size==item['bytes'],'inner_index_size')
                if not pathok(name):
                    skipped+=1
                    continue
                # Digest only, do not parse or emit non-container contents.
                need(digest(tf.extractfile(e).read())==item['sha256'],'member_digest')
                matched+=1
                if rank in (6005,6007,6010) and P(name).name in reference_sources:
                    need(reference_sources[P(name).name]==item['sha256'],'formula_provenance')
                    verified_equations+=1
            need(not other,'inner_coverage')
            if rank in (6005,6007,6010):
                need(verified_equations==(2 if rank==6005 else 1),'formula_sources')
                facts['rule_source_digests_matched']=verified_equations
            facts.update(indexed_members=len(rows),member_hashes=matched,hashes_skipped=skipped)
        if rank==77:
            samples={P(e.name).parent.name:tf.extractfile(e).read()for e in files if pathok(e.name)and
                     P(e.name).name=='PREDICTIONS.npz'and e.size<=4*M}
            records={P(e.name).parent.name:json.loads(tf.extractfile(e).read())for e in files if pathok(e.name)
                     and P(e.name).name=='RESULT.json' and e.size<=M}
            facts['delay_probe']=delay_probe(samples,records)
        if rank==6006:
            cases={}
            for e in files:
                if pathok(e.name) and P(e.name).name in ('DEV_FEATURES.npz','DEV_PREDICTIONS.npz')and e.size<=M:
                    cases.setdefault(P(e.name).parent.name,{})[P(e.name).name]=tf.extractfile(e).read()
            facts['dev_probe']=dev_probe(cases)
        if rank==6009:
            samples=[tf.extractfile(e).read()for e in files if pathok(e.name)and
                     P(e.name).name=='FINAL_PREDICTIONS.npz'and e.size<=4*M]
            facts['relation_probe']=relation_probe(samples)
        for e in files:
            audit.member(e.name,e.size,lambda:tf.extractfile(e).read())
    return facts,audit

def summarize(rows):
    out=Counter(groups=len(rows))
    for r in rows:
        out['planned_parts']+=r['pieces']
        out['planned_encoded_bytes']+=r['encoded']
        out['planned_original_bytes']+=r['original']
        out[r['status']]+=1
        if 'original_git'in r:
            out['verified_sources']+=1
            out['verified_pieces']+=r['pieces']
            out['verified_original_bytes']+=r['original']
            out['verified_encoded_bytes']+=r['encoded']
        for k in ('indexed_members','member_hashes','hashes_skipped'):
            if k in r:out[k]+=r[k]
        if 'indexed_members'in r:out['member_manifests']+=1
    return out


# A direct formula review for pinned machine record 6009. Reuse only archived
# last-time parent logits. No input sequence, checkpoint, or learned head is run.
FIVE=('KEEP','BP','ANALYTIC','STRICT_WSP','HYBRID')
BOOL=((1,1,-1,0),(1,1,1,0),(0,0,1,-1))
def direct(a,b):
    u=1 if a>0 else -1
    v=1 if b>0 else -1
    x=(u,v,abs(u-v),abs(u+v))
    return tuple(sum(c*f for c,f in zip(row,x))for row in BOOL)
def historical(a,b):
    return ((a+b-abs(a-b))/2,(a+b+abs(a-b))/2,abs(a-b)-abs(a+b))
def rules(a,b):
    return (a&b,a|b,a^b)
def signs(row):return tuple(int(x>0)for x in row)
CODE=((0,0,0),(0,1,1),(1,1,0))
def constrained(row):
    # Maximize Bernoulli joint log likelihood among admissible triples, given
    # input logits. Equal maxima pick the first code in increasing count order.
    scores=(0.,row[1]+row[2],row[0]+row[1])
    k=max(range(3),key=scores.__getitem__)
    return CODE[k],int(scores.count(scores[k])>1)

def array_from(archive,key,dtype,shape):
    raw=archive.read(key+'.npy')
    d,sz,n,numbytes=npy(raw)
    need((d,sz)==(dtype,shape),'formula_array')
    start=10 if raw[6]==1 else 12
    length=int.from_bytes(raw[8:start],'little')
    meta=ast.literal_eval(raw[start:start+length].decode())
    need(not meta['fortran_order'] and start+length+numbytes==len(raw),'formula_order')
    return [x[0]for x in struct.iter_unpack({'<i8':'<q','<f4':'<f','<f8':'<d'}[d],raw[-numbytes:])]

def parent_score_rows(blob):
    n=256
    with zipfile.ZipFile(io.BytesIO(blob))as arch:
        margins=[]
        for k in ('a','b'):
            values=array_from(arch,'parent_logits_'+k,'<f4',(12,n,2))[-2*n:]
            need(all(math.isfinite(x)for x in values),'nonfinite_inputs')
            row=[values[j+1]-values[j]for j in range(0,2*n,2)]
            margins.append(row)
        direct_rows=[direct(x,y)for x,y in zip(*margins)]
        raw_rows=[historical(x,y)for x,y in zip(*margins)]
        arms={}
        for k in FIVE:
            vectors=array_from(arch,k+'_scores','<f8',(n,3))
            need(all(math.isfinite(x)for x in vectors),'nonfinite_scores')
            arms[k]=[tuple(vectors[j:j+3])for j in range(0,3*n,3)]
        # Only after producing predictions, read the archived Boolean truth.
        one=array_from(arch,'component_labels_a','<i8',(n,))
        two=array_from(arch,'component_labels_b','<i8',(n,))
        need(set(one+two)<={0,1},'component_labels')
        gold=[rules(a,b)for a,b in zip(one,two)]
        need([v for row in gold for v in row]==array_from(arch,'labels','<i8',(n,3)),'derived_labels')
    return margins,direct_rows,raw_rows,arms,one,two,gold

def relation_probe(blobs):
    need(len(blobs)==9,'nine_relation_panels')
    projected={k:Counter()for k in FIVE}
    panel_delta={k:[]for k in FIVE}
    strata={k:Counter()for k in FIVE+('DIRECT_SIGNS',)}
    controls=Counter()
    confusion=[[0]*3 for _ in range(3)]
    largest=0.
    seed_scores={k:[]for k in strata}
    unique_labels=set()
    for blob in blobs:
        margins,fixed,raw,arms,one,two,gold=parent_score_rows(blob)
        unique_labels.add(digest(packed([one,two])))
        arms['DIRECT_SIGNS']=fixed
        for k in arms:
            seed_scores[k].append(sum(a==b for row,y in zip(arms[k],gold)for a,b in zip(signs(row),y)))
        for k in FIVE:
            delta=0
            for vals,ref,target in zip(arms[k],fixed,gold,strict=True):
                initial=signs(vals)
                code,tie=constrained(vals)
                ok=code==target
                ours=signs(ref)==target
                p=projected[k]
                p['projection_ties']+=tie
                p['changed']+=code!=initial
                p['whole_correct']+=ok
                p['item_correct']+=sum(x==y for x,y in zip(code,target))
                p['projected_only']+=ok and not ours
                p['direct_only']+=ours and not ok
                p['improved']+=ok and initial!=target
                p['lost']+=initial==target and not ok
                delta+=int(ok)-int(ours)
            panel_delta[k].append(delta)
        for j,(x,y)in enumerate(zip(*margins)):
            for k in ('ANALYTIC','HYBRID'):
                controls[k+'_vs_BP_decision_disagreement']+=sum(a!=b for a,b in
                    zip(signs(arms[k][j]),signs(arms['BP'][j])))
                controls[k+'_vs_BP_score_differences']+=sum(a!=b for a,b in zip(arms[k][j],arms['BP'][j]))
            aa,bb=int(x>0),int(y>0)
            answer=signs(fixed[j])
            need(answer==rules(aa,bb)and all(abs(n)==2 for n in fixed[j]),'bounded_output')
            controls['component_a_correct']+=aa==one[j]
            controls['component_b_correct']+=bb==two[j]
            controls['both_component_correct']+=aa==one[j]and bb==two[j]
            controls['parent_zero_pairs']+=x==0 or y==0
            controls['component_swaps']+=aa!=one[j]and bb!=two[j]and aa!=bb
            confusion[one[j]+two[j]][aa+bb]+=1
            controls['ordered_parent_pairs']+=1
            actual=arms['STRICT_WSP'][j]
            largest=max(largest,max(abs(a-b)for a,b in zip(raw[j],actual)))
            controls['stored_strict_vs_recomputed_signs']+=sum(a!=b for a,b in zip(signs(actual),answer))
            controls['stored_strict_vs_naive_reconstructed_logits']+=sum(a!=b for a,b in zip(raw[j],actual))
            for k,vals in arms.items():
                counts=strata[k]
                pred=signs(vals[j])
                counts['coherence_failures']+=not(0<=pred[0]<=pred[1]<=1 and pred[2]==pred[1]-pred[0])
                counts['whole_correct']+=pred==gold[j]
                for name,s,t,truth in zip(('and','or','xor'),pred,answer,gold[j]):
                    counts[name+'_correct']+=s==truth
                    counts['total_correct']+=s==truth
                    counts['direct_only']+=t==truth and s!=truth
                    counts['arm_only']+=s==truth and t!=truth
    relations=strata['DIRECT_SIGNS']
    need(relations['whole_correct']==sum(confusion[i][i]for i in range(3))==
         controls['both_component_correct']+controls['component_swaps'] and
         relations['total_correct']==3*sum(confusion[i][i]for i in range(3))+
         sum(v for i,row in enumerate(confusion)for j,v in enumerate(row)if i!=j),'tuple identity')
    need(all(v['item_correct']==controls['ordered_parent_pairs']+2*v['whole_correct']for v in projected.values()),
        'constrained identity')
    corners=[(a,b)for a in (-1,0,1)for b in (-1,0,1)]+[(2**100,2**-120),(-2**100,2**-120)]
    old_bad=sum(signs(historical(a,b))!=rules(int(a>0),int(b>0))for a,b in corners)
    need(all(signs(direct(a,b))==rules(int(a>0),int(b>0))for a,b in corners),'integer cases')
    return dict(machine_rank=6009,panels=len(blobs),unique_ordered_label_vectors=len(unique_labels),
        matrix=BOOL,comparisons=strata,components=controls,confusion_by_count=confusion,
        interpreted_logit_projection=projected,projected_minus_direct_by_panel={k:sorted(v)for k,v in panel_delta.items()},
        max_float_score_difference=largest,panel_scores={k:sorted(v)for k,v in seed_scores.items()},
        constructed_cases=len(corners),old_disagreements=old_bad,signed_disagreements=0)

def dev_probe(groups):
    result={k:Counter()for k in FIVE}
    seeds={}
    labelled=set()
    direct_counts=Counter()
    for group,entries in groups.items():
        case,arm=group.split('--')
        need(set(entries)=={'DEV_FEATURES.npz','DEV_PREDICTIONS.npz'}and arm in FIVE,'dev_pair')
        with zipfile.ZipFile(io.BytesIO(entries['DEV_FEATURES.npz']))as z:
            vector=[array_from(z,'logits_'+s,'<f4',(12,64,2))[-128:]for s in ('a','b')]
            x,y=([v[i+1]-v[i]for i in range(0,128,2)]for v in vector)
            ours=[signs(direct(u,v))for u,v in zip(x,y)]
            yref=array_from(z,'labels','<i8',(64,3))
            pieces={k:digest(z.read(k+'.npy'))for k in ('logits_a','logits_b','labels','source')}
            signature=digest(packed(pieces))
            need(seeds.setdefault(case,signature)==signature,'same arm inputs')
            labelled.add(pieces['labels'])
        with zipfile.ZipFile(io.BytesIO(entries['DEV_PREDICTIONS.npz']))as z:
            need(yref==array_from(z,'labels','<i8',(64,3)) and
                 digest(z.read('source.npy'))==pieces['source'],'paired row order')
            new,old=[array_from(z,k,'<f8',(64,3))for k in ('scores','original_scores')]
        counts=result[arm]
        counts['seeds']+=1
        counts['score_roundtrip_numerical_differences']+=sum(x!=y for x,y in zip(new,old))
        for j in range(64):
            vals=new[3*j:3*j+3]
            gold=tuple(yref[3*j:3*j+3])
            need(gold in CODE,'rule mismatch')
            pred=signs(vals)
            corr,tie=constrained(vals)
            counts['predictions']+=1
            counts['items_correct']+=sum(a==b for a,b in zip(pred,gold))
            counts['whole_correct']+=pred==gold
            counts['projection_ties']+=tie
            counts['projected_items_correct']+=sum(a==b for a,b in zip(corr,gold))
            counts['projected_whole_correct']+=corr==gold
            if arm=='STRICT_WSP':
                direct_counts['disagreement']+=sum(a!=b for a,b in zip(ours[j],pred))
                direct_counts['whole_correct']+=ours[j]==gold
                direct_counts['items_correct']+=sum(a==b for a,b in zip(ours[j],gold))
    need(len(seeds)==3 and all(v['predictions']==192 for v in result.values()),'development coverage')
    return dict(machine_rank=6006,seeds=len(seeds),label_sequences=len(labelled),
        comparisons=result,direct_reconstruction=direct_counts)

def delay_probe(blobs,records):
    result={}
    names=('parent','GRU','surrogate_LIF','causal_Transformer')
    need(set(blobs)==set(records)and len(blobs)==36,'delay_panels')
    for delay in (64,128):
        prefix='delay'+str(delay)+'_'
        n=128
        length=delay+12
        signature=set()
        totals={k:Counter()for k in names}
        by_model={}
        correct={}
        for tag,blob in blobs.items():
            m=re.fullmatch(r'(parent-|GRU|surrogate_LIF|causal_Transformer)-n(8|32|64)-s(17011|27011|37011)',tag)
            need(m,'model_id')
            kind=m[1].rstrip('-')
            claim=records[tag]
            need(digest(blob)==claim['prediction_sha256'] and claim['no_training_or_selection'],'delay_output_digest')
            row=next(item for item in claim['panels']if item['panel']['delay']==delay)
            size,seed=int(m[2]),int(m[3])
            with zipfile.ZipFile(io.BytesIO(blob))as z:
                logits=array_from(z,prefix+'logits','<f4',(length,n,2))
                late=array_from(z,prefix+'late_step','<i8',(n,))
                need(all(math.isfinite(v)for v in logits)and all(1<=i<length for i in late),'delay_domain')
                def decision(t,i):
                    k=2*(t*n+i)
                    return int(logits[k+1]>logits[k])
                before=[decision(k-1,i)for i,k in enumerate(late)]
                after=[decision(length-1,i)for i in range(n)]
                labels=array_from(z,prefix+'labels','<i8',(n,))
                signature.add(tuple(digest(z.read(prefix+s+'.npy'))for s in ('labels','source','late_step','initial_margin')))
            need(set(labels)=={0,1},'two_labels')
            c=totals[kind]
            pre=sum(x==y for x,y in zip(labels,before))
            post=sum(x==y for x,y in zip(labels,after))
            hit=post*5>=n*4 and (post-pre)*10>=n
            losses=[]
            for i,y in enumerate(labels):
                start=2*((length-1)*n+i)
                d=logits[start+1-y]-logits[start+y]
                losses.append(max(d,0.)+math.log1p(math.exp(-abs(d))))
            ce=math.fsum(losses)/n
            metrics=row['metrics']
            need(hit==row['capability_gate'] and metrics['examples']==n and metrics['pre_late_accuracy']==pre/n and
                 metrics['accuracy']==post/n and math.isclose(ce,metrics['cross_entropy'],rel_tol=2e-12,abs_tol=1e-13),
                 'delay_replay')
            c['mean_cross_entropy_nats']+=ce/9
            c['models']+=1;c['presentations']+=n
            c['late_correct']+=post;c['before_correct']+=pre;c['passed']+=hit
            c['new_correct']+=sum(own!=y==now for own,y,now in zip(before,labels,after))
            c['old_lost']+=sum(own==y!=now for own,y,now in zip(before,labels,after))
            correct[kind,size,seed]=[x==y for x,y in zip(labels,after)]
            by_model.setdefault(kind,[]).append([size,seed,pre,post,int(hit)])
        need(len(signature)==1 and len(correct)==36,'matching_delay_cases')
        for kind in names[1:]:
            c=totals[kind]
            for size,seed,_,_,_ in by_model[kind]:
                x=correct['parent',size,seed]
                y=correct[kind,size,seed]
                c['parent_only']+=sum(a and not b for a,b in zip(x,y))
                c['baseline_only']+=sum(b and not a for a,b in zip(x,y))
            need(c['parent_only']-c['baseline_only']==totals['parent']['late_correct']-c['late_correct'],
                'paired_delay')
        result[str(delay)]=dict(totals=totals,by_model={k:sorted(v)for k,v in by_model.items()})
    return result

def controls():
    def compress(x):
        w=zlib.compressobj(wbits=31)
        return w.compress(x)+w.flush()
    e=compress(b'123')
    need(inflate(e,3)==b'123','control_gzip')
    h=b"{'descr':'<f4','shape':(1,), 'fortran_order':False}"+b' '*66+b'\n'
    sample=b'\x93NUMPY\x01\0'+len(h).to_bytes(2,'little')+h+struct.pack('<f',.0625)
    need(npy(sample)==('<f4',(1,),1,4),'control_npy')
    count=2
    for target,args in ((inflate,(e+e,6)),(inflate,(e[:-1],3)),(inflate,(e,2)),
            (npy,(sample[:-1],)),(npy,(sample.replace(b'<f4',b'|O4'),))):
        try:target(*args)
        except ValueError:count+=1
        else:raise ValueError('negative_control_failed')
    need(not pathok('../x.npy')and not pathok('private/x.npy')and not pathok('x.log'),'skip_controls')
    need(torch_directory(b'\x80\x04N.')==Counter(pt_opaque=1),'opaque_control')
    return count+4

def scan(args):
    prior=pinned(args.payloads,PAYLOAD)
    cache=args.cache
    machine=pinned(args.machine,MACHINE)
    source=pinned(args.queue,ORDER)
    q,sequence=queue_info(prior,source)
    if args.emit_queue:args.emit_queue.write_bytes(packed(q))
    if args.queue_only:
        need(args.emit_queue,'queue_destination')
        return
    chosen=set()
    if args.snapshot:
        prev=json.loads(args.snapshot.read_bytes())
        need(prev['queue_sha256']==EXTRA,'snapshot_queue')
        chosen={r['machine_rank']for r in prev['groups']if r['status']!='pending'}
    elif args.available:
        chosen={j for j,m,o,e,ms,ids,sizes in sequence if all((cache/source[i-1][1]).is_file()for i in ids)}
    else:
        need(0<=args.limit<=53,'group_limit')
        chosen={r[0]for r in sequence[:39+args.limit]}
    bad_pt=set()
    result=[];sizes=Counter();roles=Counter();shapes=Counter();seen=Counter();failures=Counter()
    for i,r in enumerate(sequence):
        j,mode,orig,enc,_,ids,_=r
        row=dict(machine_rank=j,pieces=len(ids),encoded=enc,original=orig,status='pending')
        result.append(row)
        if j not in chosen:continue
        try:
            data,meta,identity=recover(cache,r,source,machine)
            row.update(identity)
        except Exception as e:
            row.update(status='recovery_error',reason=err(e))
            continue
        try:
            facts,audit=directory(data,meta,mode,j)
            bad_pt.update(audit.invalid_pt)
            row.update(facts)
            row.update(status='manifest_ok' if 'indexed_members'in facts else 'container_only',
                       details=audit.count,candidate_roles=audit.roles)
            if audit.bad:
                row.update(status='container_warning',container_rejections=audit.bad)
            failures.update(audit.bad)
            sizes.update(audit.count)
            roles.update(audit.roles)
            shapes.update(audit.shapes)
            for sig,ext,role in audit.content:
                seen[sig,ext]+=1
        except Exception as e:row.update(status='inventory_error',reason=err(e))
        del data
    if len(chosen)==92:
        need(sum(r.get('rule_source_digests_matched',0)for r in result)==4 or
             any('error'in r['status']for r in result),'source_links')
    stats=dict(unique_inconsistent_pt=len(bad_pt),by_extension=Counter(k[1]for k in seen),occurrences=seen.total(),unique_by_digest=len({k[0]for k in seen}),
        candidate_roles=roles,shape_histogram=shapes,counts=sizes,rejections=failures)
    out=dict(schema=1,prior_sha256=PAYLOAD,source_queue_sha256=ORDER,machine_queue_sha256=MACHINE,queue_sha256=EXTRA,
        script_sha256=digest(Path(__file__).read_bytes()),synthetic_checks=controls(),groups=result,
        first39=summarize(result[:39]),extra53=summarize(result[39:]),combined=summarize(result),containers=stats)
    b=packed(out)+b'\n'
    need(len(b)<220000,'index_size')
    args.output.write_bytes(b)
    print(json.dumps(dict(bytes=len(b),digest=digest(b),summary=out['combined'],extras=out['extra53'])))
    if any(r['status']in('recovery_error','inventory_error','container_warning') for r in result):
        raise SystemExit(2)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('payloads','machine','queue','cache','output'):p.add_argument(n,type=Path)
    p.add_argument('--emit-queue',type=Path)
    how=p.add_mutually_exclusive_group()
    how.add_argument('--available',action='store_true')
    how.add_argument('--queue-only',action='store_true')
    how.add_argument('--snapshot',type=Path)
    how.add_argument('--limit',type=int,default=53)
    scan(p.parse_args())
