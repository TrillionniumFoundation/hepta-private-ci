"""Static XML mechanism audit. No formula interpretation, evaluation or source disclosure."""
from pathlib import Path
import sys,collections,re,zipfile,io
from xml.etree import ElementTree as ET
import openpyxl as xl
from sheet_split import check
from sheet_dev import devdata
from sheet_input import safe_zip,task,static
from sheet_store import same,bounds
def formulas(ref):
    safe_zip(ref)
    coll={}
    with zipfile.ZipFile(io.BytesIO(ref))as z:
        b=ET.fromstring(z.read('xl/workbook.xml'))
        links=ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))
        routes={r.get('Id'):r.get('Target')for r in links if r.get('Type','').endswith('/worksheet')}
        for sh in b.findall('.//{*}sheets/{*}sheet'):
            name=sh.get('name')
            link=next(iter(v for k,v in sh.attrib.items()if k.endswith('}id')),None)
            if link not in routes:continue
            target=routes[link].lstrip('/')
            if not target.startswith('xl/'):target='xl/'+target
            if target not in z.namelist():continue
            for cell in ET.fromstring(z.read(target)).findall('.//{*}c'):
                f=cell.find('{*}f')
                if f is not None:coll[name,cell.get('r')]=f.text or ''
    return coll
def top(f):
    raw=f.strip().lstrip('=+').upper().replace('_XLFN.','')
    if not f:return 'shared'
    label=re.match(r'([A-Z]+)\s*\(',raw)
    if label and label[1]in ('SUM SUMPRODUCT IF MAX MIN SUMIF COUNTIF COUNTIFS SUMIFS VLOOKUP XLOOKUP FIND CLEAN REPLACE MID LEFT RIGHT LEN IFERROR IFS INDEX MATCH AND OR FILTER SORT UNIQUE AVERAGE AVERAGEIF TODAY DATE WEEKDAY COUNT COUNTA ROUND INDIRECT TRIM TEXT DAY NETWORKDAYS OFFSET MOD EXACT CONCAT CONCATENATE TEXTJOIN ISNUMBER VALUE SUBSTITUTE YEAR MONTH LARGE SMALL ABS ROW AGGREGATE'.split()):return label[1]
    return 'other'
def mechanism(t,ref):
    names=set(s for s,a in t['targets'])
    if len(names)!=1:return 'multi',None
    name=next(iter(names));before=t['sheets'][name];after=ref[name]
    grid={(bounds(a)):a for s,a in t['targets']};rows=sorted(set(i for i,j in grid));cols=sorted(set(j for i,j in grid))
    if len(grid)!=len(rows)*len(cols)or rows!=list(range(rows[0],rows[-1]+1)):return 'sparse',None
    x=[[before.get(grid[i,j])for j in cols]for i in rows];y=[[after.get(grid[i,j])for j in cols]for i in rows]
    target=list(y)
    while target and all(z is None for z in target[-1]):target.pop()
    keep=[];idx=0
    for j,q in enumerate(target):
        while idx<len(rows)and not all(map(same,q,x[idx])):idx+=1
        if idx>=len(rows):return 'rewrite',None
        keep.append(idx);idx+=1
    if x==y:return 'unchanged',None
    count=collections.Counter()
    for j,col in enumerate(cols):
        v=[u[j]for u in x]
        if [i for i,k in enumerate(v)if k is not None]==keep:count['nonblank']+=1
        if list(dict.fromkeys(v))==[v[i]for i in keep]and len(keep)==len(dict.fromkeys(v)):count['unique']+=1
        for header in (0,1):
            yes=set(v[i]for i in keep if i>=header)
            no=set(v[i]for i in range(header,len(v))if i not in keep)
            if not yes&no and len(no)==1:count['delete_eq']+=1
            if not yes&no and len(yes)==1:count['keep_eq']+=1
            if yes and no and all(type(v)in (float,int)for v in yes|no):
                if max(yes)<min(no)or max(no)<min(yes):count['threshold']+=1
    return 'subsequence',set(count)
def assess(folder):
    types=collections.Counter();features=collections.Counter()
    tally=collections.Counter()
    for i,r,b,ref in devdata(folder):
        try:
            t,missing,k=task(r,b);keys=t['targets'];f=formulas(ref);maps,m,fn=static(ref)
        except Exception:tally['ineligible']+=1;continue
        iscell=t['kind'].lower().startswith('cell')
        if iscell:
            tally['cell']+=1
            families=collections.Counter(top(f[q])for q in keys if q in f)
            tally['formula_target']+=bool(families)
            if families:types[families.most_common(1)[0][0]]+=1
            tally['all_target_formula']+=sum(families.values())==len(keys)
            tally['single_family']+=len(families)==1
        else:
            tally['sheet']+=1
            if m&set(keys)or any(s not in maps for s,a in keys):tally['missing']+=1;continue
            kind,ops=mechanism(t,maps)
            tally[kind]+=1
            if ops:features.update(ops)
    return dict(summary=tally,formula=types,subseq=features)