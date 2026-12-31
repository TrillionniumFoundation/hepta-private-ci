from pathlib import Path
import hashlib,json,tarfile,urllib.request,io,collections
from sheet_split import sha,canonical,check
WIKI='cffb423077756d04c1bac5bcd45167c86903fbcb'
ARCHIVE='941de4cb2ad5fa7aeb2e37d314468636ce070af7'
SIZE=26164664
TABLE_REV='7d455a5a707b96341ef72aff9428749d443d8aa9'
TREE='970edc56386e488262c0ecd91a175a090d4bcdde'
def fetch(cwd):
    target=cwd/'data.tar.bz2'
    if not target.exists():
        url=f'https://raw.githubusercontent.com/salesforce/WikiSQL/{WIKI}/data.tar.bz2'
        import time
        buf=cwd/'incoming.part'
        for trial in range(10):
            seek=buf.stat().st_size if buf.exists()else 0
            if seek==SIZE:break
            print('bytes',seek,flush=True)
            try:
                response=urllib.request.urlopen(urllib.request.Request(url,headers={'Range':f'bytes={seek}-','Accept-Encoding':'identity'}),timeout=65)
                check(response.status==200 or (response.status==206 and response.headers.get('Content-Range','').startswith(f'bytes {seek}-')),'range')
                if response.status==200:seek=0
                with buf.open('ab'if seek else'wb')as targetbuf:
                    while seek<SIZE:
                        block=response.read(min(32768,SIZE-seek))
                        if not block:break
                        seek+=len(block);targetbuf.write(block)
            except (OSError,TimeoutError)as e:
                print(type(e).__name__,flush=True)
                time.sleep(3)
        q=buf.read_bytes()
        check(len(q)==SIZE and hashlib.sha1(b'blob '+str(len(q)).encode()+b'\0'+q).hexdigest()==ARCHIVE,'identity')
        buf.rename(target)
    print(sha(target.read_bytes()),target.stat().st_size,flush=True)
    with tarfile.open(target,'r|bz2')as arc:
        print([(m.name,m.size)for m in arc],flush=True)
    url=f'https://api.github.com/repos/ppasupat/WikiTableQuestions/git/trees/{TREE}?recursive=1'
    obj=json.load(urllib.request.urlopen(url,timeout=30))
    check(not obj['truncated']and obj['sha']==TREE,'tree')
    csvs=sorted(t['path'] for t in obj['tree']if t['path'].endswith('.csv'))
    print(len(csvs),sha(canonical(csvs)),collections.Counter(x.split('/')[0]for x in csvs),csvs[:2],flush=True)
    (cwd/'private_wtq.json').write_bytes(canonical(csvs))