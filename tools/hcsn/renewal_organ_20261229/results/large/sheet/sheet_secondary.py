"""Secondary cross-check only. Shares container binding, resource limits and openpyxl library.
Whole XLSX object reader, separate address expansion, value deserializer and count implementation.
Do not mix extra eligibility diagnostics with the pre-registered primary totals.
"""
import collections,datetime,hashlib,io,json,os,pathlib,sys,warnings
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import openpyxl as xl
from sheet_split import archive,bind,read,canonical,sha,write,check
from sheet_input import safe_zip
SPLIT='249d652964a47188b57ac04121862beb3bcc771766774e91fcc7f0c2d086fb34'
def typed(v):
    if isinstance(v,datetime.timedelta):v=v.total_seconds()/86400
    if type(v)in(float,int):
        if type(v)is float or abs(v)>=10**16:v=float(format(v,'.16g'))
        return ('real',v)
    if isinstance(v,(datetime.datetime,datetime.time)):
        v=v.replace(microsecond=(v.microsecond//1000)*1000)
    if v=='':v=None
    return (type(v).__name__,v)
def decode(rec):
    kind,v=rec
    if kind in ('date','datetime','time'):
        v=getattr(datetime,kind).fromisoformat(v)
    return typed(v)
def positions(r,names):
    allowed=[]
    for group in r['answer_position'].split(','):
        left,sep,right=group.strip().rpartition('!')
        sheet=left if sep else(r.get('answer_sheet')or names[0])
        title=sheet.strip().strip("'").replace("''","'").lower()
        title=next(k for k in names if k.lower()==title)
        region=right.upper().replace('$','').strip("' ")
        lo,top,hi,bottom=xl.utils.cell.range_boundaries(region)
        check((hi-lo+1)*(bottom-top+1)<=16000,'region')
        for row in range(top,bottom+1):
            allowed.extend((title,row,c)for c in range(lo,hi+1))
    return list(dict.fromkeys(allowed))
def load(blob,r=None,pairs=None):
    safe_zip(blob)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        a=xl.load_workbook(io.BytesIO(blob),read_only=False,keep_links=False,data_only=True)
        b=xl.load_workbook(io.BytesIO(blob),read_only=False,keep_links=False,data_only=False)
    try:
        if pairs is None:pairs=positions(r,a.sheetnames)
        values=[];unknown=0
        for s,row,col in pairs:
            value=a[s].cell(row,col).value
            if value is None and b[s].cell(row,col).data_type=='f':unknown+=1
            values.append(typed(value))
        return pairs,values,unknown
    finally:a.close();b.close()
def check_all(w,outdir,stamp,report,lock=None):
    b=(outdir/'seal.json').read_bytes()
    check(sha(b)==stamp==report['seal'],'manifest')
    seal=json.loads(b);part=seal['partition']
    if lock is not None:check(seal['lock']==lock,'lock')
    b=(outdir/'private_results.json').read_bytes()
    check(sha(b)==seal['prediction_sha']==report['source'],'payload')
    predictions=json.loads(b)
    splitbytes=(w/'work/split.json').read_bytes()
    check(sha(splitbytes)==SPLIT,'partition')
    split=json.loads(splitbytes)
    with archive(w/'verified400.tar.gz')as corpus:
        records=[r for r,q in zip(bind(corpus),split)if q[0]==part]
        records.sort(key=lambda q:q[1].offset)
        n=len(predictions)
        check(n==len(records)=={'dev':302,'hold':98}[part],'all')
        src=[read(corpus,f)for r,f,g in records]
        for (r,f,g),x,e in zip(records,src,predictions):
            check(e['initial']==sha(canonical([r['instruction'],r['instruction_type'],r['answer_position'],r.get('answer_sheet'),sha(x)])),'row')
        ref={}
        for j in sorted(range(n),key=lambda j:records[j][2].offset):
            if predictions[j]['status']!='input':ref[j]=read(corpus,records[j][2])
    tally=collections.Counter()
    count={a:collections.Counter()for a in report['results']}
    checked_pairs={k:[0,0,0]for k in report['comparisons']}
    for i,pred in enumerate(predictions):
        if i not in ref:
            tally['input_failure']+=1;continue
        try:
            coords,before,m=load(src[i],records[i][0])
            _,expected,missing=load(ref[i],pairs=coords)
        except Exception as ex:
            tally['parse_failure']+=1;continue
        if missing:tally['uncached_target']+=1;continue
        tally['verified']+=1;tally['fields']+=len(expected);tally['known_input']+=int(not m)
        prior=set(j for j,v in enumerate(before)if v==expected[j])
        tally['input_correct']+=len(prior)
        perfect={}
        for a in count:
            op=pred.get('arms',{}).get(a,dict(status='failed',edits=[]))
            patches={j:decode(v)for j,v in op['edits']}
            check((op['status']=='saved')==bool(patches),'applied')
            check(len(patches)==len(op['edits'])and all(0<=j<len(expected)and patches[j]!=before[j]for j in patches),'scope')
            fixed=set(j for j,v in patches.items()if v==expected[j])
            lost=set(patches)&prior
            left=len(expected)-len(prior)-len(fixed)+len(lost)
            perfect[a]=int(left==0 and bool(patches))
            count[a].update(dict(applied=int(bool(patches)),edited=len(patches),right_tasks=perfect[a],
                new_correct=len(fixed),lost_correct=len(lost),still_wrong=len(patches)-len(fixed)-len(lost),
                exact_known_input=int(perfect[a]and not m),typed_cells=len(expected)-left))
        for k in checked_pairs:
            a,b=k.split('/')
            v=perfect[a]-perfect[b]
            checked_pairs[k][0 if v>0 else (1 if v<0 else 2)]+=1
    mismatches=[]
    for arm,row in count.items():
        for key,value in row.items():
            if key!='exact_known_input'and value!=report['results'][arm]['all'][key]:mismatches.append(arm+'.'+key)
    for key,totals in checked_pairs.items():
        for j,name in enumerate(('gained','lost')):
            if totals[j]!=report['comparisons'][key]['right_tasks'][name]:mismatches.append(key+'.'+name)
    for key,name in [('verified','evaluable'),('fields','typed_target_count'),('input_correct','input_correct'),('input_failure','input_failure'),('uncached_target','uncached_target')]:
        if tally[key]!=report['audit'][name]:mismatches.append(key)
    return dict(n=n,partition=part,seal=stamp,totals=tally,check=count,compared_pairs=len(checked_pairs),different_metrics=mismatches)
if __name__=='__main__':
    os.umask(0o077)
    w,out=map(Path,sys.argv[1:3]);report=json.loads(Path(sys.argv[4]).read_bytes())
    summary=check_all(w,out,sys.argv[3],report,sha((ROOT/'sheet_lock.json').read_bytes()))
    print(write(Path(sys.argv[5]),summary))
    check(not summary['different_metrics'],'secondary discrepancy')