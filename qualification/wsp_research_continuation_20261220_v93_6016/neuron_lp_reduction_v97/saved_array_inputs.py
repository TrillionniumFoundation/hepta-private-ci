"""Original V95 saved LP page loader; no features, targets or solver."""
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import zlib
from fractions import Fraction as F

HEADER=struct.Struct('<8sIIQ32s8s')
ROW_BYTES=311*8
ROWS,COMPARISONS=18561,18251
ZERO=bytes(8)
ONE,MINUS_ONE=struct.pack('<d',1.0),struct.pack('<d',-1.0)
TAU=F(1,1<<20)

def need(ok,message):
    if not ok:raise ValueError(message)

def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def read_regular(path,expected,cap=4194304):
    path=Path(path)
    need(path.is_absolute() and path.resolve(strict=True)==path,'canonical input path')
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    with os.fdopen(fd,'rb') as f:
        a=os.fstat(f.fileno())
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and 0<=a.st_size<=cap
             and a.st_uid==os.geteuid() and not a.st_mode&0o077,'owned private regular input')
        raw=f.read(cap+1);b=os.fstat(f.fileno())
        need(len(raw)==a.st_size and all(getattr(a,k)==getattr(b,k) for k in
             ('st_dev','st_ino','st_size','st_mtime_ns','st_ctime_ns')),'stable full input')
    need(pin(raw)=={k:expected[k] for k in ('bytes','sha256')},'frozen original input')
    return raw

def word_fraction(raw):
    need(len(raw)==8,'one f64 word')
    v=struct.unpack('<d',raw)[0]
    need(math.isfinite(v),'finite stored word')
    return F.from_float(v)

def bounded_gunzip(raw,size):
    need(type(size) is int and 0<=size<=262144,'one original raw slice cap')
    d=zlib.decompressobj(31);out=d.decompress(raw,size+1)
    need(d.eof and not d.unused_data and not d.unconsumed_tail and len(out)==size,
         'one complete bounded gzip member')
    return out

def load_arrays(input_root,expected_inputs,budget,emit):
    need(len(expected_inputs)==3 and sum(x['bytes'] for x in expected_inputs)==3967189,
         'three frozen input extent')
    data={}
    for item in expected_inputs:
        budget();name=item['name']
        need(name==Path(name).name and name not in data,'unique flat input')
        data[name]=read_regular(Path(input_root)/name,item)
    need(set(data)=={'SAVED_GZIP_ARRAY_PAGES.packet','JOINT_ACTUAL_PROBLEM.original.json',
                     'ORIGINAL_INPUT_CONTEXT.json'},'fixed input roles')
    origin=json.loads(data['ORIGINAL_INPUT_CONTEXT.json'])
    need(origin['schema']=='v97-after-only-source-input-origin-v1' and origin['source_archive']=={
         'bytes':9603105,'sha256':'72778fd948d05d81345954d8428b1580b4b48bf56ba567bb639d63e1c62cdac8'}
         and origin['source_frame_count']==733 and origin['source_closed_archive_member_count']==37,
         'same closed V95 archive')
    problem_raw=data['JOINT_ACTUAL_PROBLEM.original.json']
    need(pin(problem_raw)==origin['original_problem'],'same original problem')
    problem=json.loads(problem_raw);packet=data['SAVED_GZIP_ARRAY_PAGES.packet']
    records=origin['original_gzip_records'];need(len(records)==438,'all original gzip members')
    cursor=0;payloads={}
    for ordinal,record in enumerate(records):
        budget()
        magic,number,n,size,digest,reserved=HEADER.unpack_from(packet,cursor)
        need(magic==b'HLPR0001' and number==ordinal and reserved==bytes(8) and
             n<=120 and size<=4194304 and record['offset']==cursor,'fixed input frame')
        name=packet[cursor+64:cursor+64+n].decode('ascii')
        raw=packet[cursor+64+n:cursor+64+n+size]
        need(name==record['name']==Path(name).name and name not in payloads and
             hashlib.sha256(raw).digest()==digest and
             pin(raw)=={k:record[k] for k in ('bytes','sha256')},'same compressed payload')
        payloads[name]=raw;cursor+=64+n+size
    need(cursor==len(packet),'exact input end')
    used=set();compressed=decoded=0
    def array(item,shape):
        nonlocal compressed,decoded
        need(item['actual_original_array_not_reconstructed'] is True and
             item['dtype']=='<f8' and item['shape']==shape,'actual original array layout')
        chunks=[];offset=0
        for part in item['gzip_parts']:
            budget();r=part['gzip'];name=r['name']
            need(name in payloads and name not in used and part['offset']==offset,'contiguous actual page')
            packed=payloads[name]
            need(pin(packed)=={k:r[k] for k in ('bytes','sha256')},'same saved gzip')
            raw=bounded_gunzip(packed,part['raw_bytes'])
            need(hashlib.sha256(raw).hexdigest()==part['raw_sha256'],'same decompressed words')
            chunks.append(raw);offset+=len(raw);used.add(name)
            compressed+=len(packed);decoded+=len(raw)
        raw=b''.join(chunks)
        need(pin(raw)=={k:item[k] for k in ('bytes','sha256')},'whole actual array page')
        return raw
    aa=[];bb=[];next_row=0;pages=problem['matrix_pages']
    need(len(pages)==146,'whole page membership')
    for page in pages:
        budget();first,last=page['first'],page['last']
        need(first==next_row and first<last<=min(first+128,ROWS),'original row order')
        a=array(page['A'],[last-first,311]);b=array(page['b'],[last-first])
        need(len(a)==(last-first)*ROW_BYTES and len(b)==(last-first)*8,'complete row slice')
        aa.append(a);bb.append(b);next_row=last
    objective=array(problem['objective'],[311])
    need(next_row==ROWS and used==set(payloads) and decoded==46330744,'all and only original arrays')
    a,b=b''.join(aa),b''.join(bb)
    emit('INPUT_ARRAYS_BOUND.json',{'source_archive':origin['source_archive'],
         'actual_problem':pin(problem_raw),'A':pin(a),'b':pin(b),'objective':pin(objective),
         'original_gzip_members':len(used),'compressed_bytes':compressed,
         'actual_retained_numeric_bytes':decoded,'new_features_or_dots':0})
    return problem,problem_raw,a,b,objective

def verify_numeric_contract(problem,a,b,objective,budget):
    expected={'rows':18561,'columns':311,'parameters':155,'Q_parameters':147,
        'sidecar_parameters':8,'tau_column':155,'absolute_value_auxiliaries':155,
        'original_comparison_rows':18251,'additional_epigraph_rows':310,
        'original_box_inequalities_bound_only':294,'strict_margin_exact':'1/1048576',
        'original_Q_fixed':False,'original_B49_and_body_fixed':True,'feature_rescaling':False,
        'original_square16_checked_only_after_actual_storage':True}
    need(all(problem.get(k)==v for k,v in expected.items()),'same original contract')
    need(len(a)==ROWS*ROW_BYTES and len(b)==ROWS*8 and objective==ZERO*156+ONE*155,
         'original L1 objective exact words')
    need(problem['objective_kind']=='min sum absolute deviations from original P_Q and zero sidecar',
         'original objective meaning')
    bounds=problem['bounds'];need(type(bounds) is list and len(bounds)==311,'all original bounds')
    for j,pair in enumerate(bounds):
        budget();need(type(pair) is list and len(pair)==2,'bound pair')
        lo,hi=pair
        need(type(lo) is float and math.isfinite(lo),'finite original lower word')
        lo=F.from_float(lo)
        if j<147:
            need(type(hi) is float and math.isfinite(hi) and lo<=F.from_float(hi),'147 original ordered Q boxes')
        elif j<155:
            need(lo==-1 and type(hi) is float and F.from_float(hi)==1,'eight unchanged unit boxes')
        elif j==155:
            need(lo==TAU and type(hi) is float and F.from_float(hi)==TAU,'exact fixed tau')
        else:need(lo==0 and hi is None,'nonnegative unbounded abs variable')
    for row in range(COMPARISONS):
        if row%128==0:budget()
        need(a[row*ROW_BYTES+155*8:row*ROW_BYTES+156*8] in (ZERO,ONE),'original strict +0/+1')
    centers=bytearray()
    for j in range(155):
        budget();row=COMPARISONS+2*j
        positive,negative=bytearray(ROW_BYTES),bytearray(ROW_BYTES)
        positive[8*j:8*(j+1)]=ONE;negative[8*j:8*(j+1)]=MINUS_ONE
        positive[8*(156+j):8*(157+j)]=MINUS_ONE
        negative[8*(156+j):8*(157+j)]=MINUS_ONE
        need(a[row*ROW_BYTES:(row+1)*ROW_BYTES]==bytes(positive) and
             a[(row+1)*ROW_BYTES:(row+2)*ROW_BYTES]==bytes(negative),'all original epigraph coefficients')
        center=b[8*row:8*(row+1)];opposite=b[8*(row+1):8*(row+2)]
        word_fraction(center);word_fraction(opposite)
        need(int.from_bytes(opposite,'little')==(int.from_bytes(center,'little')^(1<<63)),
             'exact sign-negated center including signed zero')
        if j>=147:need(center==ZERO,'original zero sidecar center')
        centers.extend(center)
    return {'same_input_problem_and_all_bound_bytes':True,'ordered_Q_boxes':147,
        'unit_sidecar_boxes':8,'fixed_tau_exact':str(TAU),'all_epigraph_rows_verified':310,
        'objective':pin(objective),'original_epigraph_centers':pin(bytes(centers)),
        'P196_origin_inherited_from_original_V95_source_binding':True,
        'new_P196_or_B49_cost_computations':0,'endpoint_or_norm_admission_attempts':0}
