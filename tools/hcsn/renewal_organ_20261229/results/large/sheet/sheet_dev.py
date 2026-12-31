"""Development-only aggregate scan. No text or cell contents in reports."""
from pathlib import Path
import json,sys,hashlib,collections,re,statistics
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import sheet_split as s
from sheet_input import task,static,allowed_addresses
from sheet_store import same
SPLIT='249d652964a47188b57ac04121862beb3bcc771766774e91fcc7f0c2d086fb34'
def quantiles(seq):
    if not seq:return []
    return [sorted(seq)[min(len(seq)-1,int(len(seq)*p))]for p in [0,.1,.25,.5,.75,.9,1]]
def devdata(folder):
    part=json.loads((folder/'work/split.json').read_bytes())
    s.check(s.sha(s.canonical(part))==SPLIT,'split')
    with s.archive(folder/'verified400.tar.gz')as archive:
        index=s.bind(archive)
        selected=[(i,r,f,g)for i,(r,f,g)in enumerate(index)if part[i][0]=='dev']
        s.check(len(selected)==302,'count')
        for i,r,f,g in sorted(selected,key=lambda e:min(e[2].offset,e[3].offset)):
            yield i,r,s.read(archive,f),s.read(archive,g)
def summary(folder):
    report=collections.Counter()
    metric=collections.defaultdict(list)
    words=collections.Counter()
    issues=collections.Counter()
    for i,r,b,ref in devdata(folder):
        report['n']+=1
        report['extra_sheet']+=int('answer_sheet'in r)
        report['extra_table']+=int('data_position'in r)
        report['exclude']+=int('exclude'in r)
        for k in ['answer_sheet','instruction_type','answer_position']:
            report[k+'_'+type(r.get(k)).__name__]+=1
        report['cell']+=int(r['instruction_type'].lower().startswith('cell'))
        text=r['instruction'].casefold()
        metric['words'].append(len(text.split()))
        for w in 'sum average add arithmetic multiply divide subtract forecast calculate extract separate split contains remove first last after before count countif criteria find match lookup copy unique duplicates remove delete keep sort ascending descending blank replace insert multi letter case lower uppercase concatenate text number ignore filter highlight color fill conditional dates date column row format formula formulas'.split():
            if re.search(r'\b'+w+r'\w*\b',text):words[w]+=1
        try:
            p,mi,fi=task(r,b);raw=p['sheets'];z=p['targets']
            answer,missing,f=static(ref)
        except Exception as ex:
            why=type(ex).__name__+(' '+str(ex)if type(ex)is ValueError and len(str(ex))<26 and str(ex).islower()else'')
            issues[why]+=1
            continue
        report['parsed']+=1
        report['input_uncached']+=int(bool(mi))
        report['input_formula']+=int(bool(fi))
        report['target_formula']+=int(bool(f))
        report['target_missing']+=int(bool(missing))
        if not all(t in answer for t,u in z):report['miss_sheet']+=1;continue
        if set(z)&missing:report['miss_cache']+=1;continue
        metric['sheets'].append(len(raw))
        metric['cells'].append(sum(len(q)for q in raw.values()))
        metric['dest'].append(len(z))
        shift=[(t,u)for t,u in z if not same(raw[t].get(u),answer[t].get(u))]
        report['changed']+=int(bool(shift))
        report['blank_input']+=int(all(raw[t].get(u)is None for t,u in z))
        report['target_empty']+=int(all(answer[t].get(u)is None for t,u in z))
        report['all_numeric']+=int(all(type(answer[t].get(u))in (int,float)for t,u in z))
        report['all_text']+=int(all(type(answer[t].get(u))is str for t,u in z))
        report['single']+=int(len(z)==1)
        report['single_col']+=int(len({(t,re.sub('[0-9]','',u))for t,u in z})==1)
    return dict(summary=report,keywords=words,quantiles={k:quantiles(v)for k,v in metric.items()},failure=issues)
if __name__=='__main__':print(json.dumps(summary(Path(sys.argv[1])),sort_keys=True))
