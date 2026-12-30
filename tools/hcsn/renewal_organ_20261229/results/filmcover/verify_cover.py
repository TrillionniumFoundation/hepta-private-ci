"""Independent train-only certificate and checked correspondence.
No unseen questions, qtypes, answers or performance in the search."""
from pathlib import Path
import os,sys,io,json,hashlib,zipfile,struct,zlib
from collections import Counter,defaultdict
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
if os.environ.get('METAPILOT_HOME'):sys.path.insert(0,os.environ['METAPILOT_HOME'])
from pilot_source import sha,need,TRAIN,readspan
import pilot_source as original
from cover521 import PLAN,pin
def mask(raw):
    l=raw.index(b'[');r=raw.index(b']')
    need(r>l+1 and raw.count(b'[')==raw.count(b']')==1)
    return raw[:l]+b'[]'+raw[r+1:]
def metadata(meta,n):
    foot=readspan(meta,meta['size']-65536,65536,[])
    end=foot.rfind(b'PK\x06\x06');need(end>=0)
    count,total,loc=struct.unpack_from('<QQQ',foot,end+32)
    need(count==n)
    table=readspan(meta,loc,total,[])
    record={};i=0;pos=0
    while pos<total:
        need(table[pos:pos+4]==b'PK\x01\x02')
        f,c=struct.unpack_from('<HH',table,pos+8)
        crc,cz,sz,flen,extra,comment=struct.unpack_from('<IIIHHH',table,pos+16)
        start=struct.unpack_from('<I',table,pos+42)[0]
        begin=pos+46
        name=table[begin:begin+flen]
        if start==0xffffffff:
            tag,a,start=struct.unpack_from('<HHQ',table,begin+flen)
            need((tag,a)==(1,8))
        index=int(name.removeprefix(b'qa_train-').removesuffix(b'.npy'))
        need(index not in record and c==0 and not(f&9)and cz==sz)
        record[index]=(start,30+flen+cz,cz,crc)
        i+=1;pos=begin+flen+extra+comment
    need(pos==total and i==n and set(record)==set(range(n)))
    cursor=0
    for start,length,_,_ in sorted(record.values()):
        need(cursor==start)
        cursor+=length
    need(cursor==loc)
    return record
def examine(root,pins,catalogue,templates,old):
    cfg=json.loads(pin(HERE/'cover_protocol.json',PLAN))
    s=json.loads(pin(pins,cfg['source']))
    cat=json.loads(pin(catalogue,cfg['archive_catalogue']))
    all_keys=set(pin(templates,cfg['masks']).splitlines())
    basis={mask(json.loads(x).encode())for x in pin(old/'train_questions.jsonl',cfg['prior_text']).splitlines()}
    todo=all_keys-basis
    minimum={};ties=defaultdict(list);payload={};support=Counter()
    oldfetch=original.section
    def prohibit(*args):raise ValueError('directory missing')
    original.section=prohibit
    try:
        for h,n in enumerate(TRAIN,1):
            path=f'{h}-hop/vanilla/qa_train.txt'
            raw=pin(root/path,s[path][1])
            members=metadata(cat[f'{h}-hop/audio/qa_train.npz'],n)
            for i,line in enumerate(raw.splitlines()):
                q=line[:line.index(b'\t')]
                t=mask(q);need(t in all_keys)
                if t not in todo:continue
                start,length,cz,crc=members[i]
                support[t]+=1;payload[t]=min(payload.get(t,cz),cz)
                if t not in minimum or length<minimum[t]:
                    ties[t]=[];minimum[t]=length
                if length==minimum[t]:
                    ties[t].append((h,i,start,cz,crc,q))
    finally:original.section=oldfetch
    need(len(minimum)==len(todo)==310)
    starts={(h,offset):t for t,opts in ties.items()for h,i,offset,cz,crc,q in opts}
    eligible=0
    for (h,start),t in starts.items():
        nxt=starts.get((h,start+minimum[t]))
        eligible+=int(nxt is not None and nxt!=t)
    rows=[min(c,key=lambda m:sha(b'MetaQA-coverage-v1:%d:%d'%m[:2]))for c in ties.values()]
    rows.sort(key=lambda m:sha(b'MetaQA-cover-order-v1:%d:%d'%m[:2]))
    val=sha(b''.join(b'%d:%d\n'%m[:2] for m in rows))
    expected=json.loads((HERE/'cover521_plan.json').read_bytes())
    need(val==expected['selected_commitment']and sum(minimum.values())==expected['selected_bytes'])
    selected_payload=sum(m[3]for m in rows)
    stats=dict(program=sha(Path(__file__).read_bytes()),n=len(todo),eligible_rows=sum(support.values()),
               tied_minima=sum(len(c)>1 for c in ties.values()),eligible_minimum_members=len(starts),
               adjacent_pairs_from_distinct_tied_minimum_classes=eligible,
               all_admissible_minima_require_one_range_per_class=not bool(eligible),
               complete_record_minimum=sum(minimum.values()),payload_lower_bound=sum(payload.values()),
               chosen_payload_total=selected_payload,minimum_payload_attained=selected_payload==sum(payload.values()),
               selection_commitment=val)
    return stats,rows
def confirm(fresh,old,rows):
    def qfile(p):return [json.loads(x).encode()for x in (p/'train_questions.jsonl').read_bytes().splitlines()]
    originals=qfile(old);expanded=qfile(fresh)
    need(expanded==originals+[r[5]for r in rows])
    need(len(set(map(mask,expanded)))==521)
    with zipfile.ZipFile(old/'train.npz')as initial,zipfile.ZipFile(fresh/'train.npz')as bank:
        need(len(bank.namelist())==598)
        for i in range(len(expanded)):
            k=f'row_{i:06d}.npy';raw=bank.read(k)
            if i<288:
                need(raw==initial.read(k));continue
            h,j,offset,cz,crc,q=rows[i-288]
            need(zlib.crc32(raw)==crc and len(raw)==cz)
            x=np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=1024)
            need(x.ndim==2 and x.shape[1]==20 and x.dtype.str=='<f8'and np.isfinite(x).all())
    return True
if __name__=='__main__':
    os.umask(0o077)
    need(len(sys.argv)in(6,7))
    result,rows=examine(*map(Path,sys.argv[1:6]))
    if len(sys.argv)==7:result['all_bindings_checked']=confirm(Path(sys.argv[6]),Path(sys.argv[5]),rows)
    print(json.dumps(result,sort_keys=True,indent=2))
