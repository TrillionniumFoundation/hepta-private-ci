"""Read only the author's public table CSVs, verify each object ID. Keep anonymous content fingerprints."""
from pathlib import Path
import urllib.request,json,re,hashlib,tarfile,io,unicodedata,csv
from rq_get import TREE,TABLE_REV
from sheet_split import write,canonical,sha,check
def norm(s):
    t=unicodedata.normalize('NFKC',str(s)).casefold()
    return re.sub(r'[\W_]+','',t)
def fingerprints(rows):
    u=[list(map(norm,r))for r in rows]
    whole=sha(canonical(sorted(u)))
    cells=set(v for r in u[1:]for v in r if len(v)>=4 and not v.isdigit())
    return whole,sorted(sha(x.encode())[:20]for x in cells)
def fetch(cwd):
    url=f'https://api.github.com/repos/ppasupat/WikiTableQuestions/git/trees/{TREE}?recursive=1'
    obj=json.load(urllib.request.urlopen(url,timeout=40))
    check(not obj['truncated']and obj['sha']==TREE,'tree')
    keys={q['path']:q['sha']for q in obj['tree']if q['path'].endswith('.csv')}
    check(len(keys)==2108 and sha(canonical(sorted(keys)))=='76e180dc980fb7f4a5a359f3606190bc25ba5da3a7ddd1b298e3021fd71db57c','csv list')
    result={}
    url=f'https://codeload.github.com/ppasupat/WikiTableQuestions/tar.gz/{TABLE_REV}'
    with urllib.request.urlopen(url,timeout=90)as resp,tarfile.open(fileobj=resp,mode='r|gz')as a:
        for m in a:
            if not m.isfile():continue
            name=m.name.split('/',1)[1]
            if not name.startswith('csv/'):
                if result:break
                continue
            name=name[4:]
            if name not in keys:continue
            check(0<m.size<2097152 and name not in result,'member')
            b=a.extractfile(m).read()
            check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==keys[name],'blob')
            rows=list(csv.reader(io.StringIO(b.decode('utf-8-sig'))))
            result[name]=fingerprints(rows)
            if len(result)==len(keys):break
    check(set(result)==set(keys),'coverage')
    print('table hashes',len(result),write(cwd/'private_wtq_content.json',sorted(result.values())))
if __name__=='__main__':
    import sys
    fetch(Path(sys.argv[1]))