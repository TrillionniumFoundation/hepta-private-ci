"""Streaming identity and length audit of outer Git objects. No archive execution."""
from pathlib import Path
import hashlib,json,argparse,re,collections
SERIES=[["checkpoint",379,388],["continuation",4702,4714],["n256",5216,5229],["transport",9552,9787]]
ROWS=json.loads('''[["P379",512,"25ba40b7138a1c736dd3d70d23012b0f93a6b4ed0b9a3d51060f3c3e5519681b"],["P380",512,"a0f6618f63454959c2f40b4eca5acedef49867cb0e14e927ba378d161b2dccea"],["P381",711,"6611327f4507185b7d7152611df99db47124ccce908f7931357d7e7d1a70156d"],["P382",908,"d55a01403dce21866de90ced7e5ba613ff7c9ecd62f312dc6fdbfc6285a7daa2"],["P383",909,"7d3c53e8e870383db7042b249ce5f685eeb5ed8c7c773a3b31f4aac497958cc6"],["P384",512,"81a87968ca96c588b9bb2dd83fc458185abe36caa3d66a9d73bbdd6964c0e3fa"],["P385",512,"cc280d5910477d70c3875d502e81c66b5f42d8fee52e0485f405cb705d6feb07"],["P386",711,"f55284d40f89f88c13c974ba17097ff27a67146fcf38af58d96ff3fa690376f6"],["P387",908,"0068a033a1598982429fc168b0d500348d0a3d9026660791404f7edbb08617bb"],["P388",909,"893d9987b2dc596446d25b122b80cf2f773821ea114cb7f7fde9763c3b2f3666"],["P4702",400000,"5fcdbbdd06269bcc63b7cc406c6a447031f8bd9237f74ff3846467cb86bf53f7"],["P4703",400000,"2598a17b6e66c75cd3f95d2e12f098195d5ed396a9a0bd3ea7ab99ede5ed0341"],["P4704",400000,"15391f0265c8440f01204d4cfb2164d0bed491b9f3cd67c6652fa7605dc538e5"],["P4705",400000,"9fcdb0b910f27b68c0aedf4ee77c5111ea6ffb3e8a01178b7f07191468934250"],["P4706",400000,"ed0f6b3037f3acab8fa195e35e508b6e7e00e7d080d5f7fb195679c07f7a3805"],["P4707",400000,"58afa3c2cb1841eb6248cfdd114fdd7ddcfb56770c2b507e0bb34c215266cd7a"],["P4708",400000,"508393b9134b1b6441f90b78c6672116dddb8089bd1b6571b4431d892a568a86"],["P4709",400000,"d682615e058da4f2d447ce7c0fbf99dfc9aaa6379d6f1bd752dc7eb576043d58"],["P4710",400000,"bbc1907b109ab5259c086ac5fe13e6aba479b4268c09513ed0e4e58fbc9b6abb"],["P4711",140,"21d2dd286a905bb669316b60dd78ebb6224462a595d848074ee6a99573b04b0b"],["P4712",400000,"318e1473aa826ff25f63af5e4de560fc7e394560419154f8b9827c3f1b276e70"],["P4713",400000,"c62d40cce9234c202c1c57d55239b6acf9366ce032d4f41050d483736e332788"],["P4714",173766,"ebbc8602bd878e4fa919bdd6ea9a28d2fadbb2b495010afb8a85c30902c420ac"],["P5216",4194304,"acda716a884eeac66a4eb381446cb41a1266c513cf6e171878b5397797d035a2"],["P5217",4194304,"4e5fea6d27d5b49b013a3be43cff91360fc8ee5a5c3afce3187e8e19435de01b"],["P5218",4194304,"5ecd377595fba711824926d55f10e0448b69762553f95ca91e762f362c4856e9"],["P5219",4194304,"d6b689b426621aebf5d6e2a034f252d202e18abc5e11f82f498ed3c9073de86f"],["P5220",4194304,"17f6f203ba7c61833e0dd27984f79def1a54c15c16827218ea6a6fcaa5d6211d"],["P5221",4194304,"bb8c2f2f0b2fcc2135f879bb97d9ddb66103c45426ddfcddf0ce2beeee000113"],["P5222",4194304,"87202461d68163f0e03c8a1de3f51cbc640a235346d6bedc8f9098fa729f694e"],["P5223",4194304,"323b1584ce5a510d1dc9d4b86e29fab0b60f8b216d359ddbe20ff8b4661433bf"],["P5224",4194304,"52105dbfabf0b90c8d47c793823764370ce15fad801f45a50bab649bf916abc5"],["P5225",4194304,"3f7d22dff6ea356b1c50b1870b60581e6a014582ab52fffd8943c1aba4911c09"],["P5226",4194304,"4c0039a0604e29b5c06d4363229cd2b7e7142fa375c273e371fed2acce00da04"],["P5227",4194304,"ade1bd305f522290db02d5e4f065b1999e367e049a52b2ee77dc95102b6efd21"],["P5228",4194304,"c4ca67143667ae0e763be93d14cc123f7569ed9b9ee26ce0ae3e119aac7b534f"],["P5229",1688008,"31d9d080a53cd7cdfa2c8daed996b45df637a175c159adfdbdc55e719c0689f8"],["P9552",5955,"0bba4a15c4055cf509370525dceefd78ed65c4fbfc6536aee68bd34dd9fbec54"],["P9553",450000,"1ca6fdcb9872c8313a4de64ff253d214f2625a32ae112dfc4a968722a812ef72"],["P9554",450000,"c92ce6680e28e2ba81a7cfc813be744bc3a3ac7357c18c17b84ecc314df4e8b9"],["P9555",450000,"9c28c2d72201115b9080e9500a4c4301c4fafb85e2c467fa48f56929975448a5"],["P9556",450000,"b04757cd6b77e559c5334d890244fbed6512da42fca9137ec2252f7c439ce1dc"],["P9557",450000,"86cf6f70c48e10c300e542f16fe11ab0a8f2dbb7696a76e4312ba6f90ce27a66"],["P9558",450000,"81d0243e0ba22264aa32ab57bb5e2ca037d0815ffff5dc60df65abccfb3b12c5"],["P9559",450000,"fcaa3d29bbd5c75d7fef4baac01a5f44e4cff12cdb8259a718fea8f51b1ba7c3"],["P9560",245078,"1ca6156cca1458c084c9b999898c8f50f4206ddca627d7b7fb7248fbe37ffce3"],["P9562",5549,"148c9acfd5dfc78717c3a73d15d29b7293e22ff52a93fbc9408f51d637e50286"],["P9563",450000,"cfc21eef0c616b935ccd1ad9f24335d5076e6a8db445bce4dc66e96c6924da65"],["P9564",450000,"bf2d051b1b0e78a494690bf41fb57b9ad03124889e0f28943119b352f9b74626"],["P9565",450000,"e9f51c0bbe7cb27eda30b91a9867b2cd9c023ea2da3ddfc7be2d7bdc751d6514"],["P9566",450000,"3a0de92684bca283384507391153484a754eb7d381cd32f120ed085794f642a1"],["P9567",450000,"e819bc2d05613a643476eba935af5c441818e4cd0866d7f979ed62e34f6769db"],["P9568",450000,"3d450bba875d134174f8906737587632bcc62b022fa4c91b0a6e0a630f1988f6"],["P9569",450000,"b0047c71d623b42e80a512e54109de0ef3b2844c4525e9126be584036f469f6f"],["P9570",450000,"cb7c7cff3e4e21e7dc6437dbf0df619b6afac01c653a850fc4ac197230a49070"],["P9571",450000,"491c1b44605605d582e873e1850f2f7a4714df10fbfaf0eef10bc48de12bb61f"],["P9572",450000,"6e1a38b1e5d07193699233d9bd4113a37c0428ed48fdcd8c5ef0d8818e0946cc"],["P9573",450000,"f0e440085626b1181be61a53194b9568fd67c1b5d439d6083995868bf46c748a"],["P9574",346096,"4d5c0ca7ff0042e3811bf07b179e98c0c1542de9ed41420ca3444dc15dfad35b"],["P9575",9846,"1379b247ec0b460459360b5f6a2e8c9b715a1a8944074aa7c081b70e8de06a61"],["P9576",450000,"366ad83af9722d070d5af3db4bfee94c31d668cc75bc78fa263be039bebbfd5e"],["P9577",450000,"b8a04f388a7aa19d8fbabbd6b95c5354117bbab3e3fdb0be888380048393e965"],["P9578",450000,"f620fa0ceb77c3157332978072b513419433d13fe50813ceaa6caaa2496471a6"],["P9579",450000,"fa18a6f5d9d63029579f2daecdffb0bdb194f196cadbc0f90754172250e35d48"],["P9580",450000,"32f57a7f89102b3317a48529c05d5518ed1d94d7352e4fe8d3640ff5f03e1b23"],["P9581",450000,"33898c2a1cf5976faa575f2ceefc5322c466c4eeab8bd040a2db2044ae361903"],["P9582",450000,"03385d9a4ccf688021d982799584277c239e175dfebd0768c62e912e98f836e0"],["P9583",450000,"28b33f5a0b565ab8f3088076c6642111b46f3771ce069a3d6625da80e8816e6d"],["P9584",450000,"68d95196720930734d7f3c4318251b336251236ce0a5dccc87d087feddfc1a66"],["P9585",450000,"fdccaaa03b8f4e8adaefae30facd7591a8d94cd078c6d938fb93d2bb2e998cc9"],["P9586",450000,"d3199ae3552e69f7a391f2a66674a3d3018ac68132fac0d88d42a4a24524178e"],["P9587",371778,"2ba0a51aff8162cfd1c6441d4a0f369b0c4edacb7e67b1f9b6beedf3c50d343b"],["P9679",25958,"ef88a5d9d319c0f4eb57e46777e14a91d4020d445c9d8612d4b9e6d0fa16c7b4"],["P9680",141144,"aebc8cabaa98a6362b48e1475707823e3ab634b528ae690d9f416c614127475f"],["P9681",450000,"ed5eb81cb492c1e64376b77d1519e0ba02399b51528de2d75c8b75ad2ebd9454"],["P9682",450000,"5091504125e9166c19fedb38e2321989d6302da5891c5a9075222f87bfe3f352"],["P9683",450000,"465377e6ba20cce8561167d08e3d7b324d4d4d23e3cbe58d1bcdbcbc90c80b4b"],["P9684",450000,"09044bfe4359c0fda3b3d5216637a7ee8c27c0b8e4384a71e18128e3ec9a9229"],["P9685",450000,"afeec7c22e435e5d54f8b8d52598c2edb06555c2185fd6d4b16451eff0e556d2"],["P9686",450000,"e46b043ebfe781242c82c9d6dfdcfc329dfebacc32caae106b1b6bfad960267a"],["P9687",450000,"34a49c8925e376982919147f954479add0dd30e37300738f42454e091fde6d02"],["P9688",450000,"e9ca81681becd750a44f50784dcf9764d94e42c4011a682094b1e6564b09a114"],["P9689",450000,"949ba0972077e776b724facc3a0cb9f98ec769d058f8235654b854c85191cc6e"],["P9690",450000,"45592615d19d1ef402068ad46cee15199e28f33e4e22ec38dadb763542620a4a"],["P9691",450000,"b64f978dcc186379f3567fa8d3344e0968bdd8e16af19d763a12e7109a724ca0"],["P9692",302468,"5d580c87b97b8e564b1ca4d45bc3aad89c91e2c7b0d61a03fa4e2a5a73b74f5e"],["P9694",1395,"ea9229607c0a90b7f44a76f45835c3fed6425b8ab9177e854e5dbc1a9c684735"],["P9695",450000,"32e02c5f537673c4e2f381685ca388435ddcbdd2d45d5f1d8bfb5df3e476ab14"],["P9696",450000,"c7a25017d7bd88a95a951aa4b8ecfcb53489d96f2ccc92567c17f08e5737e099"],["P9697",34076,"a21fb8c32e23e98cc4a316d393d688bba9d3bc34c95ade38f5ddb9643c69dc84"],["P9773",26194,"fcb1908b3910d89f19a85d806f568c5627ccb7d73234d1b1412bf7994b1f1fc4"],["P9774",450000,"2240fb772b60ad22c0877309fac08b2a63910fc26b2fe7d61a216dd68169a38f"],["P9775",450000,"cacecf0dc27d7509d989cd2a777e3e0cec8e7bbb121ce77edf51fddf2c6e15fd"],["P9776",450000,"7ca5fd66472aed0b342c33599071a414e01236d2eb11e2720881ed146ad022dd"],["P9777",450000,"8ea1d821c0af479f62560a6981909218f30549dd958561a226711c7c3c57af08"],["P9778",450000,"6b2dd0efce07dfe4d0f65eaf3908924d8a27695f0909d536a526fa89a6e9e2c3"],["P9779",395989,"125237a560c443cedf2094fa74bfec0ce4823473c8311ba3bc1b21ff336b4d4a"],["P9781",16414,"05a7bc3ea0af9e8c313c3464536d25f1ed8c5e0f49756bb7f607d7670da8a809"],["P9782",450000,"bde75127c46375c75b30af94151d4d81d41483084afbaad7426c0cbf808693ce"],["P9783",450000,"a46d0f880a836e68c338d0c7bbb8e95543643e12c88a1c5267151aad8dd3921e"],["P9784",450000,"a3cd58511eb72cabdd98ffda1ec75d37567a022de003131a5525cb4755ebaf68"],["P9785",450000,"2f25d3a73dc32eee51b7bcdad439770891b45e57ce2bff2cc2cc5fb29cae38d3"],["P9786",450000,"6e74da3f974c25f85d0f6b37512c6a4627e26249874912784576033099885315"],["P9787",19571,"b269c34a17d5ce5f3c4feb9aa2d597c110be6bfbaff688219e1eab2caab207c0"]]''')
FINGERPRINT='79d8c814b536b885912aa1aa677318293e506738bdc3551e8d49500ad77d9f34'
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

def oscillator(rows):
    # A deterministic observation benchmark. h=1,5,20 samples. No solving or fitting.
    stats=[]
    for row in rows:
        y=row['clock'];ts=row['time']
        check(len(y)==len(ts)==4001 and all(abs(v-i/10)<1e-10 for i,v in enumerate(ts)))
        check(all(0<=v<=2 for v in y))
        for bits in (8,12,16):
            u=2**bits
            x=[round(u*v)for v in y]
            smooth=[x[0]]
            for v in x[1:]:
                smooth.append(.5*(v+smooth[-1]))
            for h in (1,5,20):
                err=collections.Counter();bins=collections.defaultdict(dict)
                n=0
                for t in range(4,len(y)-h):
                    target=y[t+h];v=x[t];diff=v-x[t-1];back4=(v-x[t-4])/4
                    ema_delta=v-smooth[t];acc=diff-x[t-1]+x[t-2]
                    values=dict(last=v,velocity=v+h*diff,lag4=v+h*back4,
                                ema_velocity=v+h*ema_delta,
                                quadratic=v+h*diff+(h*(h+1)//2)*acc)
                    for k,q in values.items():
                        err[k]+=abs(min(2,max(0,q/u))-target)
                    for k,key in [('single',v),('event',(v,(ema_delta>0)-(ema_delta<0))),
                                  ('two',(v,x[t-1])),('five',tuple(x[t-4:t+1]))]:
                        a=bins[k].setdefault(key,[target,target,0])
                        a[0]=min(a[0],target);a[1]=max(a[1],target);a[2]+=1
                    n+=1
                lower={k:max(b-a for a,b,c in panel.values())/2 for k,panel in bins.items()}
                check(lower['five']<=lower['two']<=lower['single']and lower['event']<=lower['single'])
                stats.append(dict(gain=row['gain'],bits=bits,horizon=h,samples=n,
                    mae={k:v/n for k,v in err.items()},empirical_minimax_lower=lower,
                    non_singleton_exposures={k:sum(c for _,_,c in panel.values()if c>1)for k,panel in bins.items()}))
    return stats

import zlib
SPLITS=[[4702,4711,3600140,"0052717307f653cdd821fd7dc348b338779b047d4d26fd79d00729907052dbe1"],[4712,4714,973766,"4c7f085704dcf7739a7fa673298dc907e9ba3e8156398b782662b8f975165d9c"]]
def get(ids,root,k):
    oid=ids[k];p=root/oid
    check(re.fullmatch('[a-f0-9]{40}',oid)and not p.is_symlink()and p.is_file()and p.stat().st_size<=6*1024*1024)
    b=p.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid)
    return b
def bindings(ids,root,recorded):
    joins=[]
    for lo,hi,size,expected in SPLITS:
        group=[r for r in ROWS if lo<=int(r[0][1:])<=hi]
        check(len(group)==hi-lo+1 and sum(row[1]for row in group)==size)
        if not recorded:
            h=hashlib.sha256()
            for k,n,d in group:h.update(get(ids,root,k))
            check(h.hexdigest()==expected)
        joins.append(dict(start=lo,end=hi,joined_bytes=size,joined_sha256=expected))
    data=[]
    for j in (9552,9562,9575,9680,9694,9773,9781):
        de=zlib.decompressobj(31);wire=de.decompress(get(ids,root,'P'+str(j)),10*1024*1024)
        check(de.eof and not de.unused_data and not de.unconsumed_tail)
        files=json.loads(wire)['files']
        check(len(set(z['path']for z in files))==len(files))
        check(all(isinstance(z['size'],int)and z['size']>=0 and re.fullmatch('[a-f0-9]{64}',z['sha256'])for z in files))
        data.append(dict(manifest=j,declared_files=len(files),declared_bytes=sum(z['size']for z in files),
                         distinct_declared_hashes=len(set(z['sha256']for z in files))))
    stages=[]
    for j in range(379,389):
        b=get(ids,root,'P'+str(j));v=b.splitlines()
        check(len(v)==13 and v[0]==b'HEPTA-ARTIFACT-CHECKPOINT-V1'and int(v[2])==(j-379)%5)
        check(all(re.fullmatch(rb'[a-f0-9]{64}',x)for x in v[3:10]))
        stages.append(dict(id=j,length=len(b),stage=int(v[2]),other_hash_like_fields=len(re.findall(rb'[a-f0-9]{64}',b' '.join(v[10:])))))
    return dict(joins=joins,internal_manifests=data,checkpoints=stages)
def extra_report(ids,root,recorded):
    a,b,c,d,osc=[json.loads(get(ids,root,'R'+str(i)))for i in (10978,11303,12063,12076,13210)]
    check(a['same_tar_stream_as_gzip'] and a['gzip_identity']['members']==a['members'])
    check(b['bytes']==3875221 and b['sha256']=='8778da5d3facc96d436d5f26d9d3b7d553f1a5f99a99a8bb84d0c88379ef8f83')
    check(c['passed']and d['passed']and not c['scientific_execution_performed']and not d['training_executed'])
    return dict(structure=bindings(ids,root,recorded),
       declarations=dict(xz_members=a['members'],xz_gzip_claim_only=True,
           paired_development_matches_previous_receipt_8775=True,
           v2_executed=c['scientific_execution_performed'],v3_trained=d['training_executed']),
       clock=oscillator(osc))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--receipt',action='store_true')
    a=p.parse_args();ids=json.loads(a.index.read_text())
    out=replay({k:v for k,v in ids.items()if k[0]=='P'},a.cache,a.receipt)
    out.update(extra_report(ids,a.cache,a.receipt))
    print(json.dumps(out,sort_keys=True,indent=1))
