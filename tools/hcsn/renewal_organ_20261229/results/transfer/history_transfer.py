"""Streaming identity and length audit of outer Git objects. No archive execution."""
from pathlib import Path
import hashlib,json,argparse,re,collections
SERIES=[["early",1,3799],["transfer",3800,4100],["runtime",4101,5166],["numeric",5167,5999],["later",6000,10599]]
ROWS=json.loads('''[["P1106",4371,"5b2f5b54bf15dc25ac74854cf2096470581b26492bfc0b44fd93eba7d89fc1bf"],["P3157",1048576,"22d8ce163d8a37f73285ff9531dde247394799e70319aab6d465b3de5ea85baa"],["P3158",1048576,"d2128553cd017b66a8a736c14eddbbcfc554c8f0a5661eff0cba8326c520b01e"],["P3159",1048576,"d7cbff3a53914a562ff9957134eb0dcd8f909fb2d515471cb66b6faadaaace18"],["P3160",1048576,"09a867a165e72e96796ded2a982deb1377cb01a084d9e46c08bf1ac90f6ff402"],["P3161",1048576,"4ad071b576d046f9d48921df7e86ea48c356ffd41690febd52df8cbdff1ad5d7"],["P3162",1048576,"95067c712c77611a61eef6e274dd0b19f0f6425c55239ba0e90e25deeeeed55b"],["P3163",1048576,"f7d5b0f2d018b8299accc7a519495e3aac97888501f307522ef4c22cd35ff506"],["P3164",1048576,"6a5aed5e1a5efb74a1f701700220ae77e96c3b42cfa528ae054569f7922bdbfa"],["P3165",1048576,"37d6063ae96dd5dfeca38b0fbb7cea5a1897f61eb79709a588786fd6493c32d2"],["P3166",484420,"7b965e11dd34e8792342a5f36434c68f0705d2ab9e29e2a9f31ce9dff86994af"],["P3186",4194304,"03fc7d81260b18208903e6d10ed334d533758645f92cb090dcaca4a32327bd9b"],["P3187",4194304,"4cbfb8cdad23f7ebe8dcbb458cd15d717a76de2d9de5636b9ca3e39533a29561"],["P3188",4194304,"0c9c9b41662a6ff1a7c4979f5de7c429062004caacf681d9d8b2dab338cb895d"],["P3189",4194304,"74bf9022c7f4b382909c206f26eed19a0602b476257a0dfef3939116151c8719"],["P3190",4194304,"a72661ee4742c40506a73e2c4d33e0b0cab1e3714092531e2cb851afa6445519"],["P3191",4194304,"1951ceb6d3d0bc7428d96ace71728488e22f9550d6b311c3fec9ddac609495fe"],["P3192",4194304,"1c85473020d43fff6e58bbdeb09b2110a528b9235d309cb32809d5b17ac9e709"],["P3193",4194304,"692d1062fcba0fbe8da4c1323416911005d7fb2c68fea28db43e40d9bbebf4b7"],["P3194",4194304,"f894844e1f1d2f654d9dc135169f61cffa49c095f92123bb176e038a7fda6d8b"],["P3195",4194304,"6e5a393bd8e030c0a05d316155ca5eb80e6cca082815be44e5ea737679645457"],["P3196",4194304,"f8756d3fe20812e4b54fc2f7646dafd73beda577faa3824f47c02ed1aa40e876"],["P3197",4194304,"455780e8a557c7553edfb30174892a50d0c9aefc0adae9b446d2d3e70bbcc722"],["P3840",4276,"6741da442bd41d84c97e184cc7e7c5343358b709990a37934317b5f4cce5fcb3"],["P3956",199835,"cd128ead61458fd60260b13fe64d91756ca83be007f254e407054aa764fbc031"],["P3958",213673,"635a5f2251de12e8b0531ef5e7bee70634b66bb045c9edab9aacac1f71c38b00"],["P3960",221488,"f125d69cf34cbd4c493c32eeab1986f7438860d179793b2d7ebdb9e10ddf2dd6"],["P3961",348967,"47143cc0add3508794ad07876c73ff4cab3e79f58efc5b84f1b8493939c3a906"],["P3962",169524,"dfb0de7d3680810fb309bf47dcde24ab0f8f22d59dbe0b55d80cd3130177415f"],["P3963",318987,"39a5c50a0293ed2e94276a26f6ab9db6b7d2942ec48ee57e9c41fb035e165e84"],["P3979",150757,"f6091bfdd93b59c172fbc4bdaf7fb571d6e997d5965d6c55bfaf887c7d98cc96"],["P3980",85734,"f97957302a759668080dbed14ab89af2ec22e1e71da595b434eeead293c441fe"],["P3981",428911,"2de2579fd50013dc391aaea8cc45f49eec4c597c010c42de4a3f41a280fd4886"],["P4089",33440,"fc7fbc887f77883d185dd773c866560f02d3b118f46be196d59fe956dce3c115"],["P4100",118821,"6d2a05d5a30223e79643719b108254907e77d2d2616386101975121ee0cdfb1b"],["P4177",185121,"36a79ab70faa0020cd8fb6aca3ed29b318f5db2fb23fefd2f733f6c51b84bcf7"],["P4178",136346,"10663db1e27b020763036f676f22856b9048f3bfa51b906ecf2a8e3610104ae5"],["P4801",4103593,"f32b15255a0a5cfa083d2db3b020b60d3945aeed3ca851da6f4fe8c0b4077fd0"],["P4904",245759,"0cc33d53d5d1a8c7beb79e9558db1abbab6210ee155b866ed96f3b58b2b2000a"],["P4905",74146,"65e1101a0fa670877d82972d616f1a8665ce5f3fe811aaaed7a348c1f7682b26"],["P4952",41189,"882510d2d4fe504b1ea252d00d0d469e8ea938a49a1ba1d8371c1aeebb353faa"],["P5177",35981,"3f400d39e3afc9c1ae6281d05aec1d8722f83ce6e488a334d56d097acc6aed3c"],["P5178",35975,"74da6410f2de1004a91203a6732d83a0ec3ecfd723623cdd8349b379d61e931b"],["P5179",35979,"f46a2dac144a6000f1cc2e21c384c98d7908a1797fd29c33cc6cd155f22a392c"],["P5184",43582,"b25571b3acbfd52e6a85d81d54acc0b48a731c0b31bed6a1ac3d6d69a86ff736"],["P5185",21072,"6e701cb4a8147533016d77f3ffb8839a6e90d1a0c41b6e04aec68cdca228d919"],["P5186",125877,"85e543dc770257e5470af867415d6d1f55e859fac116f37204fc0e5a6bb2348e"],["P5187",11321,"788f18e1244b0b5790bc8c6e5cd60ca7033f23b18d2592f0394a76357bc245f3"],["P5188",130888,"424407ffbbc484768eefa1898c2599c6276a16cd02d8f6e9e98a5ba3c6ab45e8"],["P5189",145125,"6d95ecb448ad3cf5afb1f2b5a11bae314c8d6f4ff12f4634582648c6513f6dd1"],["P5190",9848,"2e98f91a9929ff730d81502d08c13acf3ca70a26158005d502223cd3f85bbcc2"],["P5198",13766,"3c4f5530ba7fdeef2b29b8ca984d9497f90c83b548606b31128792e1ddc4c767"],["P5199",33303,"b219d50fe28288a34241f1d807167dbed9c5582993c46acf0c7ee57a02e6b03c"],["P5200",2399258,"3d89f51f86dafb56ef94f2bebb9b52fb6d529c7900a6b900c04b7ad61dd4bce2"],["P5201",2391214,"60527a8096612624299da6ac75bf3c83592bc80719c1c06aae9e2f3e29dded11"],["P5202",80927,"c43f1dafc128de18bb9c7e67e89b643fa47a5ea7a1faf937da8d7edda5f93dfc"],["P5203",407134,"b901c5605c716a7d524dfc83fd63a7859a1d5e220848906603e9224fa3d19d8f"],["P5206",600000,"8411f2ae25b0a2f3aff9a9bbe4c85ae140324c2145e46d15361ee3b68df8641b"],["P5207",600000,"6c8bd0d8028fd006e67e7b03f905168494cc78868ca11994aa79d68dca946c1c"],["P5208",600000,"fa48039b4bacffd58b2d8d0e50b70efdbe7a8b91f43443f5f5754bec0880442c"],["P5209",600000,"9e18c9b6d9258ca9a0d1f5d688d79e2bbf131a2781fab784628ea30f389969cf"],["P5210",205845,"1e244613ba8666d80dead3e8393063198e062709846818f81172e79dd3cb550c"],["P5211",214317,"44a52f91e1e46dff2681c518a8a1216bb256be6b54ee465f85a738f7a9705a0d"],["P5212",12882,"f1caaa257d4fd29274087a8e610fa6205e612dd6c6f0dfccaa2871c73b8ad15c"],["P5213",4468,"984a43d82378d0fe1a1c17596beedcdb8e7e60eef3883273ac5b18d714f44968"],["P5214",76437,"446f092c385a1f8ae951358e740e0b6ee5fc7329302d20396556b47a897a5bb1"],["P7639",284608,"ef233a302d2c4f4a8e44d847f6ad0c431f11ae994acbdea0af870aa5842e52a6"],["P9115",310452,"4431282fc93f78cb2f2adc91a662398098241b6e9694835a2b5e0f8d2ba00128"],["P9116",307007,"f94b6a412b2ee6c3c044c2a08fefd0a2e957edb7d8bf2125a914f7466a770526"],["P9117",164466,"4319abc08069c7a3d0a5466a5cd92bd95d3a35316c099697bb208c9803bac2fa"],["P9118",360252,"f80bb2459f1a43a565e700eeaf29a47dab8b054e6f17da05455cece59e614137"],["P9119",343073,"92924a163f6944d9904c5ad6c3ce61927aab868206f69340c1e9468c6c54d5d2"],["P9123",400000,"483bc9c53236e3d5dd5b7c30ea2be89ba19b475305ea9306db91671a31e1f262"],["P9124",174945,"9f42eaee1db35f9bdf4fb75fa87ecaa90b338ec26845a0a6e54617c11f3242b3"],["P9128",400000,"3369d3d703e7b968c8b256dffca6303a0fa72e4cd62b88fe316d72326edd2ebb"],["P9129",176308,"6d3a8df255cc096ccc2aae059c721d0cd59365268d8706cec60256b898e5410c"],["P9805",109613,"e865ca78e2301e235c7c660be6a553440d4b5b8133ed0824dc209091ef2e37ae"],["P9806",19519,"a7bcf294137c75aae06700a28f4ba37fc608e80b4dcad2664c86ccb18d113e53"],["P9807",1662446,"b585d326b87ea5e5bb501cd6a145d878d8e0340a79081c593cadf66bdcdbeee6"]]''')
FINGERPRINT='1542c1adc905e78add06119bf0a8337090e8eca191caf2238f0d854cc0fafc61'
def check(value):
    if not value:raise ValueError('integrity or coverage')
def replay(ids,root,recorded):
    h=hashlib.sha256(json.dumps(ROWS,separators=(',',':')).encode())
    check(h.hexdigest()==FINGERPRINT)
    check(len(ROWS)==len(ids)==len(set(ids.values()))and set(ids)=={r[0]for r in ROWS})
    totals={}
    for key,n,digest in ROWS:
        oid=ids[key]
        check(re.fullmatch('[a-f0-9]{40}',oid)and re.fullmatch('[a-f0-9]{64}',digest))
        check(0<=n<=6*1024*1024)
        if not recorded:
            f=root/oid
            check(not f.is_symlink()and f.is_file()and f.stat().st_size==n)
            content=hashlib.sha1(b'blob '+str(n).encode()+b'\0')
            checksum=hashlib.sha256()
            with f.open('rb')as src:
                while chunk:=src.read(65536):
                    content.update(chunk);checksum.update(chunk)
            check(content.hexdigest()==oid and checksum.hexdigest()==digest)
        part=[row[0]for row in SERIES if row[1]<=int(key[1:])<=row[2]]
        check(len(part)==1)
        t=totals.setdefault(part[0],dict(count=0,bytes=0))
        t['count']+=1;t['bytes']+=n
    return dict(group=totals,identities=len(ROWS),bytes=sum(r[1]for r in ROWS),
        check_mode='receipt_only'if recorded else 'local_bytes',manifest_sha256=FINGERPRINT,
        payload_sha256_unique=len({r[2]for r in ROWS}),full_archive_decompression=False)

import zipfile,zlib,io
def safe(ids,root,k):
    oid=ids['P'+str(k)];path=root/oid
    check(re.fullmatch('[a-f0-9]{40}',oid) and not path.is_symlink() and path.is_file()and path.stat().st_size<=2000000)
    b=path.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid)
    return b
def reports(ids,root,k):
    if k<4000:
        with zipfile.ZipFile(io.BytesIO(safe(ids,root,k)))as z:
            items=z.infolist();check(len(items)<=150)
            picked=[m for m in items if Path(m.filename).name in ('fit.json','confirm.json')and 0<m.file_size<65536]
            check(sum(m.file_size for m in picked)<=500000)
            return [json.loads(z.read(m))for m in picked]
    de=zlib.decompressobj(31);raw=de.decompress(safe(ids,root,k),12000000)
    check(de.eof and not de.unused_data and not de.unconsumed_tail)
    return [json.loads(line)for line in raw.splitlines()]if k>9800 else json.loads(raw)

import math

def walk(ids,root,k):
    # Aggregate one row at a time under a fixed expansion cap.
    b=safe(ids,root,k)
    z=zlib.decompressobj(31);pending=b'';size=0
    while b:
        take=z.decompress(b,65536);b=z.unconsumed_tail
        size+=len(take);check(size<=32*1024*1024)
        lines=(pending+take).split(b'\n');pending=lines.pop()
        check(len(pending)<65536)
        for line in lines:
            if line:yield json.loads(line)
    check(z.eof and not z.unused_data)
    if pending:yield json.loads(pending)
def compare(ids,root,k,model,control):
    pairs=collections.Counter()
    util_by_seed=collections.Counter();row_counts=collections.Counter()
    util_by_regime=collections.Counter();regime_counts=collections.Counter()
    metrics=['correct','events','decisions','utility','task_return','cpu_seconds']
    if k!=9805:metrics.append('action_regret_sum')
    scores={name:collections.Counter()for name in (model,control)}
    for t in walk(ids,root,k):
        runs=t['runs'];x,y=runs[model],runs[control]
        for m in scores:
            for metric in metrics:
                v=runs[m][metric];check(type(v)in (int,float)and math.isfinite(v))
                scores[m][metric]+=v
        diff=x['utility']-y['utility']
        seed=t['seed'];regime=t.get('regime')
        util_by_seed[seed]+=diff;row_counts[seed]+=1
        util_by_regime[regime]+=diff;regime_counts[regime]+=1
        pairs['rows']+=1;pairs['gain']+=int(diff>1e-12);pairs['loss']+=int(diff< -1e-12)
        pairs['recovered']+=int(x['correct']>y['correct']);pairs['lost_correct']+=int(x['correct']<y['correct'])
    n=pairs['rows'];check(n=={9805:5120,9806:1024,9807:76800}[k])
    means=[util_by_seed[s]/row_counts[s]for s in row_counts]
    byreg=sorted(round(util_by_regime[s]/regime_counts[s],12)for s in regime_counts)
    return dict(record=k,method=model,control=control,exposures=dict(pairs),
        per_exposure_delta={metric:(scores[model][metric]-scores[control][metric])/n for metric in metrics},
        cpu_ratio=scores[model]['cpu_seconds']/scores[control]['cpu_seconds'],
        fitting_seeds=len(means),minimum_seed_delta=min(means),maximum_seed_delta=max(means),
        gained_seeds=sum(v>1e-12 for v in means),lost_seeds=sum(v< -1e-12 for v in means),
        regime_deltas=byreg)

import statistics
def spatial(ids,root):
    tables=[];errors=[];residual=[]
    for ix in (5177,5178,5179):
        a=reports(ids,root,ix)
        check(not a['full_hcsn_repaired']and not a['original_14336_visits_requalified']and a['production_admission']=='HOLD_NO_GO')
        tables.append(a['rows'])
        for r in a['rows']:
            check(len(r['reference'])==len(r['discrete'])==r['intervals']+1)
            err=max(abs(x-y)for x,y in zip(r['reference'],r['discrete']))
            check(abs(err-r['maximum_absolute_error'])<1e-13)
            errors.append(err);residual.append(r['maximum_interior_residual'])
    c=reports(ids,root,5202)
    check(len(set(tuple(x)for x in c))==len(c)==14336)
    b=[reports(ids,root,k)['payload']for k in (5199,5198)]
    return dict(distinct_identities=len(c),rows_per_run=len(tables[0]),
        same_values=tables[0]==tables[1]==tables[2],max_reference_error=max(errors),max_reported_interior_residual=max(residual),
        full_requalified=False,before_after=[dict(time=u['time'],steps=u['internal_steps'])for u in b])
def compare_fit(ids,root):
    a,b=reports(ids,root,3958)
    check(len(a['rows'])==len(b['rows'])==24 and {r['stem']for r in a['rows']}=={r['stem']for r in b['rows']})
    groups=collections.defaultdict(dict)
    for row in a['rows']:
        feature,seed,arm=row['stem'].split('-')
        groups[(feature,seed)][arm]=row['results']
    check(len(groups)==12)
    res={}
    for f in sorted({key[0] for key in groups}):
        v=[x for (w,_),x in groups.items()if f==w]
        check(len(v)==3 and all(set(x)=={'bp','direct'} for x in v))
        out={}
        for metric in ('accuracy','brier','ce'):
            deltas=[r['direct'][metric]-r['bp'][metric]for r in v]
            if metric=='accuracy':check(all(x==0 for x in deltas))
            out[metric]=dict(max_abs_delta=max(map(abs,deltas)),direct_mean=statistics.mean(r['direct'][metric] for r in v),direct_minus_bp=statistics.mean(deltas),wins=sum((q>0 if metric=='accuracy'else q<0)for q in deltas))
        res[f]=out
    z=reports(ids,root,3963)[0];physical={}
    for mode in ('keep','inverse','matched','wide'):
        data=[r['max_raw_cost_change']for key,r in z.items()if key.split('-')[0]==mode]
        check(len(data)==3)
        physical[mode]=dict(nonzero=sum(x>0 for x in data),peak=max(data))
    return dict(conditional=res,training_cost_changes=physical)
def stream_models(ids,root):
    cohorts={};base=None
    for k in [3979,3980,3981]:
        rows=reports(ids,root,k)
        keys={(r['arm'],r['seed'])for r in rows}
        check(len(keys)==len(rows)==27)
        if base is not None:check(base==keys)
        else:base=keys
        scores=collections.defaultdict(list);off=0
        for r in rows:
            s=r['selected_step'];arm=r['arm']
            panel=[(t['step'],t.get('dev',t)['brier'])for t in r.get('validation',r.get('history')) if t.get('eligible',True)]
            selected=[v for i,v in panel if i==s]
            check(len(selected)>=1 and len(set(selected))==1)
            scores[arm].append(selected[0]);off+=int(selected[0]>min(v for i,v in panel)+1e-12)
        means={k:statistics.mean(v) for k,v in scores.items()}
        cohorts[k]=dict(best_development_brier=min(means,key=means.get),means=means,selected_above_best=off)
    return cohorts
def extra_report(ids,root):
    z=[(9805,'baseline','ordinary_no_cell'),(9805,'baseline','raised_boundary'),(9806,'r9','r8'),(9807,'r9','r8')]
    return dict(projection=projection(ids,root),bands=intervals(ids,root),paired=[compare(ids,root,*v)for v in z],spatial=spatial(ids,root),
           conditional_comparison=compare_fit(ids,root),validation=stream_models(ids,root))

def intervals(ids,root):
    # Five paired fitted seeds. CDF of Student(T,df=4) for t>=0.
    lo=0.;hi=100.
    for _ in range(70):
        q=(lo+hi)/2;s=q/math.sqrt(q*q+4)
        if .5+.75*s-.25*s**3 < 1-.05/6:lo=q
        else:hi=q
    groups=collections.defaultdict(collections.Counter);peak=0.
    for r in walk(ids,root,9807):
        m=r['mode'];reg=r['regime']
        check(m in ('clocked','first_passage','direct')and reg in ('nominal','drift','missing','cost_shift','blind'))
        a=r['runs']['r9'];b=r['runs']['r8']
        for z in (a,b):
            peak=max(peak,abs(z['utility']-(z['task_return']-.0005*z['decisions']-.0002*z['events'])))
        g=groups[(m,reg,r['seed'])]
        g['n']+=1
        for field in ('utility','correct','task_return','events','decisions','action_regret_sum'):
            g[field]+=a[field]-b[field]
        g['recovered']+=int(a['correct']>b['correct']);g['losses']+=int(a['correct']<b['correct'])
    check(peak==0 and len(groups)==75 and all(r['n']==1024 for r in groups.values()))
    out={}
    for mode,regime in sorted(set((m,r)for m,r,s in groups)):
        cells=[g for (m,r,s),g in groups.items()if m==mode and r==regime]
        check(len(cells)==5)
        def band(field):
            vals=[g[field]/g['n']for g in cells];avg=statistics.mean(vals)
            delta=hi*statistics.stdev(vals)/math.sqrt(len(vals))
            return [avg,avg-delta,avg+delta]
        out[mode+'_'+regime]=dict(utility=band('utility'),correct=band('correct'),task=band('task_return'),
            events=band('events'),decisions=band('decisions'),visited_regret=band('action_regret_sum'),
            recovered=sum(g['recovered']for g in cells),lost=sum(g['losses']for g in cells))
    return dict(paired_seeds_per_family=5,tcrit=hi,max_price_residual=peak,families=out)

def projection(ids,root):
    import ast,struct
    from fractions import Fraction as F
    f=lambda v:struct.unpack('<f',struct.pack('<f',v))[0]
    def fp_sum(col):
        t=0.
        for x in col:t=f(t+x)
        return t
    def stats(col):
        mean=f(fp_sum(col)/len(col))
        var=f(fp_sum(f(f(x-mean)**2)for x in col)/len(col))
        return mean,max(f(.001),f(math.sqrt(var)))
    def member(z,filename,limit):
        rows=[r for r in z.infolist() if Path(r.filename).name==filename and 0<r.file_size<=limit]
        check(len(rows)==1)
        return z.read(rows[0])
    def tensor(z,name,dtype,shape):
        b=member(z,name+'.npy',33000)
        check(b.startswith(b'\x93NUMPY\x01\x00'))
        start=10+int.from_bytes(b[8:10],'little');check(start<=256)
        check(ast.literal_eval(b[10:start].decode('ascii'))=={'descr':dtype,'shape':shape,'fortran_order':False})
        fmt='<'+str(math.prod(shape))+({'<f4':'f','<f8':'d'}[dtype])
        vals=struct.unpack(fmt,b[start:]);check(all(math.isfinite(v) for v in vals))
        return vals
    def inputs(z,n,key,digest):
        b=member(z,key+'.npz',65000)
        check(hashlib.sha256(b).hexdigest()==digest)
        with zipfile.ZipFile(io.BytesIO(b))as a:
            check(len(a.infolist())<50)
            x=tensor(a,'x','<f8',(n,6,8))
            y=tensor(a,'scores','<f4',(n,6,2))
            u=tensor(a,'read_scores','<f8',(n,6,2))
        return [[f(x[(i//2)*8+j])for j in (0,1,2,3,4,5,7)]+[y[i],f(2*u[i]-y[i])]for i in range(n*12)]
    with zipfile.ZipFile(io.BytesIO(safe(ids,root,3956)))as z:
        check(len(z.infolist())<=64)
        train=inputs(z,80,'train','e49ab7f29980168425db6f5596ad0b4d82da183efde3660cfa12c3290742611e')
        dev=inputs(z,32,'dev','9a92ea8876f800b6d2d4c65f994777d6e4356da6561e6ad2cdc952288c260e53')
    moments=list(map(stats,zip(*train)))
    centered=[[f(f(v-m)/s) for v,(m,s)in zip(row,moments)]for row in dev]
    def gram(X):
        scale=max(v.as_integer_ratio()[1] for row in X for v in row)
        q=[[int(v*scale)for v in row]for row in X]
        T=list(zip(*q))
        return [[F(sum(u*v for u,v in zip(col,row)),scale*scale)for row in T]for col in T]
    def invert(G):
        n=len(G)
        rows=[g+[F(i==j)for j in range(n)]for i,g in enumerate(G)]
        for i in range(n):
            p=rows[i][i];check(p>0)
            row=rows[i]=[v/p for v in rows[i]]
            for j in range(n):
                if j==i:continue
                w=rows[j];rows[j]=[a-w[i]*b for a,b in zip(w,row)]
        return [r[n:] for r in rows]
    G=gram(centered);I=invert(G);aff=invert(gram([r+[1.] for r in dev]))
    norm2=lambda A:sum(x*x for line in A for x in line)
    trace=lambda A:sum(line[i]for i,line in enumerate(A))
    lower_sq=1/trace(I)
    check(lower_sq>F(1))
    fits=reports(ids,root,3956)
    check(len(fits)==2)
    full_ranks=[];peak=0.
    for p in fits:
        keys=p['internal_sender_input_keys']
        check(keys['shape']==[384,9] and keys['machine_eps32_rank']==9)
        w=keys['singular_values'];check(len(w)==9 and min(w)>0)
        for a,b in ((trace(G),sum(t**2 for t in w)),(norm2(G),sum(t**4 for t in w)),(trace(I),sum(1/t**2 for t in w))):
            peak=max(peak,abs(float(a)-b)/b)
        check(len(p['seeds'])==3)
        group=[]
        for s in p['seeds'].values():
            check(s['edit_anchor_shape']==[[80,20],[32,20]]and s['exact']['weight_change_norm']==0)
            h=s['span'];check(h['null_dimensions']['exact']==0 and h['null_dimensions']['weak']==17)
            group.append(h['machine_eps32_rank'])
        full_ranks.append(sorted(group))
    check(full_ranks[0]==full_ranks[1] and peak<1e-6)
    return dict(raw_augmented_rank=len(aff),sender_rank=len(I),sender_rows=len(centered),
        min_singular_lower_bound=math.sqrt(float(lower_sq)),certified_gt_one=True,
        relative_spectral_moment_difference=peak,reported_final_fp32_ranks=full_ranks,
        reported_exact_nullity=0,reported_weak_nullity=17,
        raw_inputs_scope='archived numeric train/dev features, no labels or media')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--receipt',action='store_true')
    a=p.parse_args();ids=json.loads(a.index.read_text())
    out=replay(ids,a.cache,a.receipt)
    out.update(extra_report(ids,a.cache))
    print(json.dumps(out,sort_keys=True,indent=1))
