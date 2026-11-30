"""Whole-byte and algebraic saved-witness audit; no readout, graph or value DP."""
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import struct
import time
import zipfile

started=time.monotonic();cpu=time.process_time()
allowed=os.sched_getaffinity(0);os.sched_setaffinity(0,{min(x for x in allowed if x!=0)})
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):os.environ[k]='1'
import numpy as np

ROOT=Path(__file__).resolve().parent
MAGIC=b'HBFQ1\r\n\0'
ONE=0x3ff0000000000000
ARMS=('KEEP','RAW_DIRECT','RAW_GD','ALIGNED_DIRECT','ALIGNED_GD')
work=dict(archive_members=0,frames=0,array_words_bytes=0,arrays=0,saved_models=0,
          exact_affine_words=0,exact_ball_checks=0,certificate_algebra_checks=0,
          model_forwards=0,policy_DPs=0,graph_builds=0,optimizer_calls=0)


def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())
def canonical(v):return (json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def parse(raw):
    def pairs(items):
        d={}
        for k,v in items:
            if k in d:raise ValueError('duplicate original JSON key')
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda s:(_ for _ in ()).throw(ValueError(s)))
def frac(v):return Fraction(int(v['numerator']),int(v['denominator']))
def read(path,expected):
    raw=Path(path).read_bytes()
    if pin(raw)!=expected:raise ValueError('complete pinned bytes')
    return raw
def array_frame(raw):
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        if len(z.namelist())!=len(set(z.namelist())) or z.testzip()is not None:raise ValueError('complete NPZ CRC')
    with np.load(io.BytesIO(raw),allow_pickle=False)as z:
        record=parse(z['_record'].tobytes());a={n:z[n]for n in z.files if n!='_record'}
    observed={k:dict(dtype=v.dtype.str,shape=list(v.shape),bytes=v.nbytes,sha256=pin(v.tobytes())['sha256'])for k,v in a.items()}
    if observed!=record['arrays']:raise ValueError('complete array words')
    work['arrays']+=len(a);work['array_words_bytes']+=sum(x.nbytes for x in a.values())
    return record,a
def frames(raw,index):
    if raw[:8]!=MAGIC:raise ValueError('frame magic')
    at=8
    for item in index:
        if at!=item['offset']:raise ValueError('gap-free frame index')
        n=struct.unpack('>Q',raw[at:at+8])[0];digest=raw[at+8:at+40].hex();body=raw[at+40:at+40+n]
        if n!=item['payload_bytes']or digest!=item['payload_sha256']or pin(body)['sha256']!=digest:raise ValueError('whole frame')
        record,arrays=array_frame(body)
        if (record['fit'],record['stage'])!=(item['fit'],item['stage']):raise ValueError('frame identity')
        yield record,arrays
        work['frames']+=1;at+=40+n
    if at!=len(raw):raise ValueError('unknown trailing frame bytes')
def head(model):
    return np.column_stack((np.asarray(model['network']['w2'],dtype='<f8'),np.asarray(model['network']['b2'],dtype='<f8')))
def model(raw,words):
    m=parse(gzip.decompress(raw))
    if head(m).tobytes()!=words.tobytes():raise ValueError('saved model-to196words')
    work['saved_models']+=1
    return m


study=parse((ROOT/'STUDY_REQUESTS.json').read_bytes());source=Path(study['source_root'])
protocol_raw=(source/'PROTOCOL.json').read_bytes()
if pin(protocol_raw)['sha256']!=study['protocol_sha256']:raise ValueError('frozen protocol')
p=parse(protocol_raw)
for n,expected in p['source_files'].items():read(source/n,expected)
config=parse((ROOT/'fit_11/INPUTS.json').read_bytes())
prior=read(config['calibration']['archive'],p['calibration_prior']['archive'])
endpoints={};prior_heads=0
with zipfile.ZipFile(io.BytesIO(prior))as z:
    index=parse(z.read('FRAME_INDEX.json'))['frames']
    for fit in study['fit_order']:
        stream=z.read('FIT_'+str(fit)+'.frames')
        endpoints[fit]={}
        for item in index:
            if item['fit']!=fit or item['stage']!='SAVED_CANDIDATE':continue
            at=item['offset'];size=struct.unpack('>Q',stream[at:at+8])[0];raw=stream[at+40:at+40+size]
            if pin(raw)['sha256']!=item['payload_sha256']:raise ValueError('sealed original endpoint frame')
            rec,a=array_frame(raw);arm=rec['metadata']['arm'];words=a['head'];expected=p['endpoint_models'][str(fit)][arm]
            if pin(words.tobytes())['sha256']!=expected['head_sha256']or pin(a['model_gzip'].tobytes())['sha256']!=expected['model_sha256']:raise ValueError('frozen endpoint hash')
            model(a['model_gzip'].tobytes(),words);endpoints[fit][arm]=words;prior_heads+=1
if prior_heads!=25 or any(set(x)!=set(ARMS)for x in endpoints.values()):raise ValueError('complete25endpoint family')

results={};point_rows=[];best_worlds=[]
for fit in study['fit_order']:
    d=ROOT/('fit_'+str(fit));request_raw=read(d/'REQUEST.json',study['fits'][str(fit)]['request'])
    request=parse(request_raw);final=parse((d/'owner/OWNED_FINAL.json').read_bytes());outer=parse((d/'OUTER_EXIT.json').read_bytes())
    process=parse((d/'owner/PROCESS_RESULT.json').read_bytes())
    if (final['process']!=process or final['terminal']!='SUCCEEDED' or final['request_sha256']!=pin(request_raw)['sha256']
            or final['protocol_sha256']!=study['protocol_sha256']or final['readback_error']is not None
            or final['scientific_complete']is not True or process['child_exit_code']!=0 or process['child_signal']is not None
            or any(process[k]is not True for k in ('child_reaped','all_children_absent_echild','cleanup_certain','scientific_cost_complete'))
            or process['unexpected_descendants']is not False or process['errors']or outer['exit_code']!=0
            or outer['cleanup_certain']is not True or outer['error']is not None
            or outer['request_sha256']!=pin(request_raw)['sha256']or outer['waited_cpu_seconds']>120 or outer['wall_seconds']>150):
        raise ValueError('original complete owner/external termination and costs')
    zip_raw=read(d/'owner/RESULTS.zip',{k:final['archive'][k]for k in ('bytes','sha256')})
    with zipfile.ZipFile(io.BytesIO(zip_raw))as z:
        manifest=parse(z.read('ARTIFACT_MEMBERS.json'));members={n:z.read(n)for n in manifest}
        if z.testzip()is not None or set(z.namelist())!=set(manifest)|{'ARTIFACT_MEMBERS.json'}or len(z.namelist())!=len(manifest)+1:raise ValueError('whole archive membership')
    for n,raw in members.items():
        if pin(raw)!=manifest[n]or raw!=(d/'owner/science'/n).read_bytes():raise ValueError('whole archive-tooriginal member bytes')
        work['archive_members']+=1
    result=parse(members['RESULT.json'])
    if result['status']!='COMPLETE'or result['error']is not None or result['fit']!=fit:raise ValueError('original scientific completion')
    index=parse(read(d/'owner/science/FRAME_INDEX.json',result['frame_index']))['frames']
    complete={};heads={};current=-1;baseline=None
    for record,a in frames(members['FIT_'+str(fit)+'.frames'],index):
        stage=record['stage'];m=record['metadata']
        if stage=='POINT_HEAD':
            current+=1;words=a['head'];raw=a['model_gzip'].tobytes();saved=model(raw,words)
            if current==0:
                baseline=saved
                if words.tobytes()!=endpoints[fit]['KEEP'].tobytes():raise ValueError('original center words')
            else:
                t=Fraction(struct.unpack('>d',struct.pack('>Q',m['key']))[0]);q0=endpoints[fit]['KEEP'];q1=endpoints[fit][ARMS[m['ray']+1]]
                expected=q0.copy()
                if t==1:expected=q1.copy()
                elif t!=0:
                    for i in range(3):
                        for j in range(49):expected[i,j]=float((1-t)*Fraction(float(q0[i,j]))+t*Fraction(float(q1[i,j])))
                    work['exact_affine_words']+=147
                if words.tobytes()!=expected.tobytes()or m['point_index']!=current or m['head_sha256']!=pin(words.tobytes())['sha256']or m['model_sha256']!=pin(raw)['sha256']:raise ValueError('actual complete represented ray witness')
            protected=parse(canonical(saved));protected['network']['w2']=baseline['network']['w2'];protected['network']['b2']=baseline['network']['b2']
            if canonical(protected)!=canonical(baseline)or words[3].tobytes()!=endpoints[fit]['KEEP'][3].tobytes():raise ValueError('all nonhead/B49 words')
            q0=endpoints[fit]['KEEP'];delta=sum((Fraction(float(x))-Fraction(float(y)))**2 for x,y in zip(words[:3].flat,q0[:3].flat));radius=sum(Fraction(float(x))**2 for x in q0[:3].flat)/4
            if delta>radius:raise ValueError('exact original common147 ball')
            work['exact_ball_checks']+=1;heads[current]=pin(words.tobytes())['sha256']
        elif stage=='POINT_COMPLETE':
            k=m['point_index']
            if k!=current or k in complete or m['head_sha256']!=heads[k]or len(m['worlds'])!=32:raise ValueError('one complete ordered point')
            objective=sum((Fraction(float(w['report']['utility']))for w in m['worlds']),Fraction())/32
            if objective!=frac(m['objective']):raise ValueError('exact mean of savedF64 utility words')
            for w in m['worlds']:
                if k:
                    cert=w['certificate']
                    if (frac(cert['exact_PDI_residual'])!=0 or frac(cert['initial_delta'])!=frac(cert['new_initial_value'])-frac(cert['old_initial_value'])
                            or frac(cert['initial_delta'])!=frac(cert['incumbent_advantage_sum'])):raise ValueError('complete original certificate algebra')
                    work['certificate_algebra_checks']+=1
            complete[k]=m
            point_rows.append(dict(fit=fit,point_index=k,ray=m['ray'],key=m['key'],objective=m['objective'],head_sha256=m['head_sha256'],quality=m['quality'],worlds=[{'world_index':w['world_index'],'utility':w['report']['utility'],'expected_expense':w['report']['expected_expense'],'continuation_gap_contribution':w['report']['continuation_gap_contribution'],'terminal_gap_contribution':w['report']['terminal_gap_contribution']}for w in m['worlds']]))
        elif stage!='FRONTIER':raise ValueError('unexpected scientific frame stage')
    if set(complete)!=set(range(17))or set(heads)!=set(range(17)):raise ValueError('all17 complete point witnesses')
    search=result['search'];winner=max(range(17),key=lambda k:(frac(complete[k]['objective']),-k))
    if winner!=search['best']['point_index']or search['point_attempts']!=16 or search['bound_attempts']>24:raise ValueError('best tie/order and caps')
    for ray in range(4):
        intervals=sorted([x for x in search['pending']+search['removed']if x['ray']==ray],key=lambda x:x['lo']);at=0
        for x in intervals:
            if x['lo']!=at or x['hi']<at:raise ValueError('complete original frontier coverage')
            at=x['hi']+1
        if at!=ONE+1:raise ValueError('whole ray endpoint coverage')
    upper=None if any(x['upper']is None for x in search['pending'])else max([frac(search['best']['objective'])]+[frac(x['upper'])for x in search['pending']])
    if (upper is None)!=(search['upper']is None)or upper is not None and (upper!=frac(search['upper'])or upper-frac(search['best']['objective'])!=frac(search['gap'])):raise ValueError('retained full-family upper and gap')
    with zipfile.ZipFile(io.BytesIO(members['BEST.zip']))as z:
        if z.testzip()is not None or parse(z.read('POINT.json'))!=complete[winner]:raise ValueError('best complete point authority')
        bm=parse(z.read('MEMBERS.json'))
        if set(z.namelist())!=set(bm)|{'POINT.json','MEMBERS.json'}:raise ValueError('best complete member closure')
        for n,expected in bm.items():
            raw=z.read(n)
            if pin(raw)!=expected:raise ValueError('best complete raw member')
            if n.endswith('.npz'):array_frame(raw)
    if pin(members['BEST.zip'])!=result['best_complete_arrays_archive']:raise ValueError('original best archive commitment')
    for w in complete[winner]['worlds']:best_worlds.append(dict(fit=fit,point_index=winner,**w))
    results[str(fit)]=dict(source_result=pin(members['RESULT.json']),archive=pin(zip_raw),outer=outer,original_owner_final=pin((d/'owner/OWNED_FINAL.json').read_bytes()),
        best=search['best'],alpha=struct.unpack('>d',struct.pack('>Q',search['best']['key']))[0],baseline=complete[0]['objective'],upper=search['upper'],gap=search['gap'],
        route=result['declared_GEN_route'],best_raw=result['best_complete_arrays_archive'],source_work=result['source_work'],work=result['work'],phase_costs=result['phase_costs'],
        science_body_cpu=result['process_cpu_seconds'],science_body_wall=result['wall_seconds'],owner_whole_cpu=final['whole_cpu_seconds'],owner_whole_wall=final['whole_wall_seconds'],
        pending_intervals=len(search['pending']),removed_intervals=len(search['removed']),search_outcome=result['search_outcome'])
out=dict(schema='hepta-four-ray-independent-readback-v1',completed=True,results=results,work=work,
    actual_new_model_calls=0,actual_new_DP_calls=0,actual_new_solver_calls=0,
    scope='Original complete bytes, saved represented affine/ball words, certificate identities and finite-word cover; no numerical score/DP replay or new source authority',
    cpu_seconds=time.process_time()-cpu,wall_seconds=time.monotonic()-started)
for name,value in [('READBACK.json',out),('POINT_ROWS.json',point_rows),('BEST_WORLD_ROWS.json',best_worlds)]:
    raw=canonical(value)
    with (ROOT/name).open('xb')as f:f.write(raw);f.flush();os.fsync(f.fileno())
    print(name,len(raw),pin(raw)['sha256'])
