"""Post-hoc paired cluster uncertainty of fixed JMultiWOZ 1.0 comparisons. No new estimator."""
import io,math,zipfile,json,sys,hashlib
from pathlib import Path
if 'project' not in globals():
    from meta_ja import project

def pairs(raw,tables):
    if hashlib.sha256(raw).hexdigest()!='283dea36f5abeea8f016fea2bd4df4dfba67a40f89c4600e47ed701c57ea2bc2':
        raise ValueError('input')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        def read(file):
            key,=[n for n in z.namelist() if n.split('/')[-1]==file]
            return json.loads(z.read(key))
        tx=read('dialogues.json')
        split=read('split_list.json')
    results={}
    compare=['ja_carry','ja_hold','english_meta','position_meta']
    pairs=[('ja_meta',k) for k in compare]+[('ja_hold','position_hold'),('ja_carry','position_carry')]
    for name in ('dev','test'):
        rawrows=[]
        for rid in split[name]:
            turns=[(v['speaker'],v['utterance']) for v in tx[rid]['turns']]
            row={}
            for k in sorted(set(y for xx in pairs for y in xx)):
                paths=list(project(turns,k.split('_')[0]))
                costs=[0.0]*6
                for i,x,y in paths:
                    for j,t in enumerate((x,y)):
                        p=tables[k][i][j]/4294967296
                        costs[3*j+0]-=math.log(p) if t else math.log1p(-p)
                        costs[3*j+1]+=(p-t)**2
                        costs[3*j+2]+=int((p>=.5)!=bool(t))
                if row and len(paths)!=n:
                    raise ValueError('coverage')
                n=len(paths)
                row[k]=costs
            rawrows.append((n,row))
        N=sum(n for n,_ in rawrows)
        G=len(rawrows)
        out={}
        for a,b in pairs:
            values=[]
            for j in range(6):
                d=[(n,r[a][j]-r[b][j]) for n,r in rawrows]
                v=math.fsum(y for _,y in d)/N
                se=math.sqrt((G/(G-1))*math.fsum((y-n*v)**2 for n,y in d))/N
                values.append([round(i,13) for i in [v,se,v-1.96*se,v+1.96*se]])
            out[a+'__'+b]=values
        results[name]=dict(dialogs=G,events=N,paired=out)
    return results

if __name__=='__main__':
    print(json.dumps(pairs(Path(sys.argv[1]).read_bytes(),json.load(sys.stdin)),sort_keys=True))
