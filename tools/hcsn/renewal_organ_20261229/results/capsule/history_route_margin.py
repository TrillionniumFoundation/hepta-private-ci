"""Aggregate checks on Git objects only. Never unpack into files or import historical code."""
import argparse,base64,csv,hashlib,io,json,lzma,math,re,struct,tarfile,zipfile,zlib
from pathlib import Path,PurePosixPath
from collections import Counter
def check(ok,message="verification"):
    if not ok:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
CAP=96<<20
def decode(x):
    if x.startswith(b"\x1f\x8b"):
        d=zlib.decompressobj(31)
        out=d.decompress(x,CAP)
        check(d.eof and not d.unused_data and not d.unconsumed_tail)
        return out
    if x.startswith(b"\xfd7zXZ\0"):
        d=lzma.LZMADecompressor(memlimit=CAP)
        out=d.decompress(x,max_length=CAP)
        check(d.eof and not d.unused_data)
        return out
    raise ValueError("unknown frame")
def members(x):
    consumed=n=0
    seen=set()
    def take(name,size):
        nonlocal consumed,n
        n+=1
        consumed+=size
        check(0<=size<=CAP and consumed<=CAP and n<=12000)
        p=PurePosixPath(name)
        check(not p.is_absolute() and ".."not in p.parts and "\\" not in name and len(name)<4096 and name not in seen)
        seen.add(name)
    if x.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(x))as z:
            for row in z.infolist():
                if row.is_dir():continue
                take(row.filename,row.file_size)
                check(row.compress_type in (0,8) and not row.flag_bits & 1)
                with z.open(row) as f:y=f.read(row.file_size+1)
                check(len(y)==row.file_size and row.CRC==zlib.crc32(y))
                yield row.filename,y
    else:
        with tarfile.open(fileobj=io.BytesIO(x),mode="r:")as t:
            for row in t:
                if row.isdir():continue
                check(row.isfile()and not row.sparse)
                take(row.name,row.size)
                y=t.extractfile(row).read(row.size+1)
                check(len(y)==row.size)
                yield row.name,y
def content(root,ref):
    code,oid,n,digest=ref
    b=(root/oid).read_bytes()
    check(len(b)==n and sha(b)==digest and hashlib.sha1(("blob %d\0"%n).encode()+b).hexdigest()==oid,code)
    return b

REFS=[["B2717","0f484da2d90745b6d453938b2832026e32334b19",1192,"a926c462760fae912729e6aff40b359e3a0ed151192944416663f2bc4ecdd999"],["B3212","122f67aababcfabf0a6ea78d8b2d8ce5f566cc78",136713,"45170a061be703cd8c551c08465d08facf4c0ce4f04484b0704f4a3e6860b908"],["B4392","191e881bbda6322f83c283494e15f45596e6670a",4079,"80ea127e6e26bc7d659020b14ffbc0c17b4655badc6642d5aae3f193aae040f1"],["B4836","1b9646d60573dd9521543ed18a478294566c2a84",6722,"895669ea14ed6686bde760c9952beb71b9d586207f921849169a6b9e1afecd2f"],["B6508","24ed05628a820fd8c203cb5521f5057f0cc64071",8385,"f5e03df1f04a569f42c4bac9f3725a36f737b4b448d925abbee82c173f3c36c5"],["B7734","2c2ceca4a69fa6e62dd21aecff8bff70b2bcad7c",6841,"81ece5ef0c6125304b22883cfbe33d2e013a2cbce4d9b724ca0e9544612b220b"],["B7750","2c484bb929d8c96f02c88ac4650e4de647e0d95e",4109,"14ab0ae41bba835858ef274fc1f420f726d96fcf27515f50ecf70277ea22f139"],["B7829","2cb65cfbc402b96db86556f4795fd5c024727630",19682,"8077a8507ed0ac3e823b6dea05f7a530c85f19245892e7284fb58c03342536fc"],["B9773","37c75c0fbba720ce62fa95e95eec0d752fcab297",4109,"51bc173560db40d7dbd9b38d581fe6e04e545fb1fd939629853ccb53e5233410"],["B11259","405cc32b22f7c85e89df4209e25a78a1b08a5275",3299,"e64dfc230135a914c75d71c8ace946965658394476a2763a706c7487aca38a86"],["B11494","41cd39dc6cdf328644f42374bc96d15cde218b1b",9155,"6aa2ff1ecc1a3597e00b590ba6b7a9e2a58d14ca9c9ef3a0ec2f19a903a56918"],["B13908","4fa0fe7e7503d4fbc7c401977c8fa3a036443090",1444,"fce23188117dfd7d3bbe7a7b96b0e487e8ef2ac6abf3181fc0de02df05587a73"],["B16929","60f81bed124fa2fb040f94f2684fb8fcd77c3453",8567,"3ace8d52bdf1c987263566349081d69a5cc2c197eddcfb6c8d603730468b1e10"],["B20371","74ec7e1c20c6da1d8fa9927879a06e918bab864d",6595,"256a606f433eae58e9f2c4daf0acb368144f2da76054f89e3b7f997241f43c80"],["B20551","7604d4547d7ebf1b6fe9765748a2faacae229049",25916,"9e0561e85e4df6b18ea21f3830e7b3d7cd5c0c04cc0f6577c328e2d3d00782d6"],["B26002","947a7caea42bc9eefe62f28881cd1dcf1fe0a674",4184,"a4d4b1b2b1d5dafcbbbbfaec258ff7df4c40bcc71b30d2a19953045435d1f0a0"],["B26044","94ad0f13d8f6b37e394e5ec5ba2d50a262507dc0",985,"2d5e6aa8ff81f70836f27eb11196b03580fd6919a6c95a9d8b2145073363d304"],["B26661","988c4c7a0d6dda53d21cae727cb1720103082996",11847,"c2d2e76e75853c52a31372f1fa8eb9310232ea44b84a3afd63f053b20aa263cf"],["B29382","a7d96860f56d5c2e3319c5bb39ecdaea66440309",986,"ed47072302cd60b29e0653383e5d98cf189ba3929f310dd1a305854bfe4bef8e"],["B29769","aa24baa2b4dffcd6477012b02c663ed3ed280881",33810,"e8495e32d1412aa7f7a333d98268e8aef0b8b018d537e618c8c77d25ba2b8417"],["B31237","b29696d001907712d8362786c411a1204e6bc68c",2868,"c2d7e68cf676db770f01c3ef5c38adc14c049975c301c997afa2271ffe30a9ae"],["B32315","b8ea379f1bcddf94684155b1931dd459705fad93",13489,"9b1cc1ea8ecaf2503af0d4a556d978bcf42ab06d37949a6e9b8a5b5bb70d07e5"],["B33863","c1bba8df791a827fd7d5c02a48e5d7122d5d0183",26877,"625a57af4af4471a6003f2cddceba68b5dccc3d68fd3c04a39d0a156188508fd"],["B35485","cadd57cc8bb368e155d1c7ad9657cbd116f3980a",5023,"19c03cc7d3434a89566edbbb4eb5d768ae53688784ad9658c35646fd01e68864"],["B37863","d84110f1b593995a321ba067680fffe0f7829d21",315,"e1420f071b4da483f578b3fef7bbc4e3da1defa0c63567a7f0f3619894316f40"],["B40417","e6bfad016c0c0c3eecf1d8835b1614b59e9dddfb",7671,"2edb507405d3aaf2f1fa83be994c0b4b9c55fc0881029ba23460443dfaa42a74"],["B43717","f9f3fa288391f51dd5262980cb3b29408a8d82a6",983,"bc832b153b886736777a77afe7650850397ed1ba0b83735593094b1dda202f0f"],["B6441","248f48775048f79151816b57dd1ae463c38fd79f",4563,"2a1f909614edf8f79cd7c66048914f42e3d61933360ce9180c376f7ed11a2767"],["B6690","262381312b0e1ea4c6643ce87dda6b260ebfcc69",3059964,"7b7a392a9e750503f28767be8e0d71a8380d1dd2b868a5273a16f79c0af3bb4e"],["B7073","285cca373bc3b617f763942dde2934ac05cb874c",1039,"5424254c81493c0f22b6174e29be6784050ff2090715a155654abcdd0ae8b2e0"],["B12998","4a5c4877dae61e0b6921c82566b9b6645d0cbabe",54269,"dc42e571d748328f4585aa3848ac2c81e674b33cadf8bab9ee7433f6aef9b439"],["B17739","659f8ac2bab05485f9e3b2be28d7a1161b33446e",220309,"3c8cc1d1189817777adaf831884386271a4161f1cae418bf3cdf0eb193af65fc"],["B23433","8630414c98971f4fefabc6d094491f091f61b22a",4476,"b70233bf3d383300ee7c62687ee4336c80ba31d8c2b2fc69f679ae21c5628007"],["B31918","b68ef43ce88cd957e5e0f622dcf6bfd98b52c06c",72604,"c74ae69666a2bf58a8147071dd9aa9fd67e00397966640d937634b0f05a16fd2"],["B31998","b712226e2fe61b39c2e0a749a06dacc58579eb2d",43223,"8b1dac34a5ef7dc2a1ee77e114b99fcca2ec223782cb0bb0b0ac9752fda60e8f"],["B35906","cd61a44406a0b1026614a1a93ca4e35182c4e813",53496,"b4118d5458e2c9b6e3494611129a09604d0449d39c5750628c96a8d044bc760a"],["B38786","ddad17e2f91be3aa693198658f64efed3fb7c815",106638,"53efc16c711a1097353ab3f2013d0ff921ca501e762e0598135d742e67b429f5"],["B38808","ddbf7ce2b7822a9abafb682194d46acc69a1cc3e",180763,"efc652f8f0207ba4c9cc42531c11610229d7c03b934d4f852fd2add5c1e20b7c"],["B42202","f0ff23b12098a16ef3f6f81d2e5743d9d25500df",98894,"ad0a57b252f4874404afdb5ff0e3be2c1b42c423fd82f7d6f1b529b4d9e40a56"],["B8599","310b11aa33dd07a6d6a195b302669836e600854e",4089,"218e7eac2c218717ce639482171a35dd760e8ca6fbc50be975a79023886ab667"],["B10331","3b0a47d5fb8e2730237c10243e34861053cb8bdc",4800,"b1c27152f6b5d9a0578ce64106f8f74a538be9ba5f437b568a870040622c05c8"],["B5334","1e67cde7332f99e896e1c6c87b0c47c66d17b796",3887,"999faae6f115f385eba5da0a0c67e72870c881db279a9c97a29111843e24b814"],["B10409","3b6ef81652657c04a5a9bf37612b77c779875610",33810,"043edf6542c5532c946952560d7725ffaa7a36d62522c2594e46f18c748118ee"],["B13627","4e08a6da8dea9ba0bd4a904e8fe0357b7cc789bb",2308,"39118f5848933cf50adb5892c43fff9b8b954fc9639cfe4f873b831e4b18e1b2"],["B2690","0f2aaa3783fe9a8c6c81c974cedd1001e921c73f",6128,"b2aa0385dcd65799a7c564b81c985968c6c8870778d22f018f61b1bae9316eb9"],["B26765","9930b02eb5e6ea3876bd555d7ee979faa65216ea",940,"38d87db0f42eb18e171c9945b1eec4c54a3a5762f6044bcbde10bf4794f191a5"],["B4358","18e59d144363de3fdc61075c835f3064f79948c3",81936,"4c24ce9f83ec22782be708a0d5635ec70684fb295d63030afdd9bfc3ff83f9e4"],["B14517","533b17b5dad8abd8f6c6ceca4785bc3b81c3f048",65552,"65c1a5e6575d1a8d4bbe021e3ebb24d02603a2b7ad8f0ed68386af02de43a6e2"],["B28441","a27c084a43cef3c7611165d6e7581dd2ded7aca5",32784,"d21f08c2449d806bead30914c6085cba740aa73a0595e0362115d991edc6b504"],["B29327","a7938f6f4c42c3bc91f4e232f87e4ccfd89186c9",32784,"63243505ea14be61f4f3f1d8d3addf32fe40beb0ac6a5129c2ed19f6c994773c"],["B35747","cc5bcc8b4bc033365e479669fc481f991cf825dc",81936,"19bb301f41dbf8d20a65ecc7a3b90bba449bdec1c69d35c5ec73f8a287a92417"],["B38933","de65b2ccf407d6d1ffe2016860957369e01e58f4",65552,"05d4fb8b9bf2dd31a5f628073e6272f6a76f5ad9cbec5cfc21c3aa4d26159883"],["B14902","556ad0b25e3ebdf47cd5ba9f0bcb6bb473ad77b5",3234,"81ebcad6734179e5eb03f647de12ea1cccc36f9eeaa17e151c7d4b2155d7e6ce"],["B27989","9fe7ccb88d3c34a86618372c88f7411f77549d72",3377,"5d1c9aa522a4f0747752617a5092623011a4254176012237be1cd9300e92ff71"],["B12439","472f366152940a566359830a7f14b10a8bda3b0a",1337,"53879ec3c6be2ce88d9e7a25ff3c93db0554bec98aa7d901b10d89e3a94bc73a"]]
COUNT=39
def canonical(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
def unique(pairs):
    out={}
    for k,v in pairs:
        check(k not in out,"duplicate")
        out[k]=v
    return out
def parse(s):
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda v:check(False,"nonfinite"))
def roll(previous,ordered):
    check(ordered==sorted(set(ordered))and len(ordered)==44762)
    def pair(mask):
        old=[x for k,x in enumerate(ordered)if not (mask>>k&1)]
        rem=[x for k,x in enumerate(ordered)if (mask>>k&1)]
        return dict(covered=len(old),remaining=len(rem),covered_ids_sha256=sha(canonical(old)),
                    remaining_ids_sha256=sha(canonical(rem)),remaining_zero_based_ledger_hex=format(mask,"x"))
    bits=int(previous["remaining_zero_based_ledger_hex"],16)
    check(bits.bit_length()<=len(ordered) and previous["covered"]==42238)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))




Q=1<<24
M=(Q+24)//25
def trunc(x):
    return x//Q if x>=0 else -((-x)//Q)

def stable_radius(raw,mask,selected):
    # Exact radius in the integer score domain under a clipped uniform box.
    legal=[j for j in range(4)if mask>>j&1]
    def stable(t):
        lo=[max(-4*Q,x-t)for x in raw]
        hi=[min(4*Q,x+t)for x in raw]
        if selected==4:
            return all(hi[k]-max([0]+[lo[j]for j in legal if j!=k])<M for k in legal)
        return selected in legal and lo[selected]-max([0]+[hi[j]for j in legal if j!=selected])>=M
    if not legal:return None
    a,b=0,8*Q
    check(stable(a) and not stable(b))
    while b>a+1:
        t=(a+b)//2
        if stable(t):a=t
        else:b=t
    check(stable(a) and not stable(a+1))
    return a

def decision(dots,mask):
    check(0<=mask<16)
    raw=[trunc(q)for q in dots]
    check(max(map(abs,raw))<=4*Q)
    legal=[j for j in range(4)if mask>>j&1]
    shifted=[trunc(x if j in legal else x-4*Q*Q)for j,x in enumerate(dots)]
    check(max(map(abs,shifted))<=8*Q)
    check(all(shifted[j]<=0 for j in range(4)if j not in legal))
    pair=sorted([(0,4),(0,4)]+[(raw[j],j)for j in legal],reverse=True)
    v=min(Q,pair[0][0])
    selected=pair[0][1]if pair[0][0]-pair[1][0]>=M else 4
    first,second=sorted(shifted,reverse=True)[:2]
    other=shifted.index(first)if v>=M and first-second>=M else 4
    check(other==selected)
    return dict(raw_q24=raw,routed_q24=shifted,v_q24=v,u_q24=Q-v,selected=selected)

def route(d):
    ref=parse(d[2690])
    foreign=parse(d[2717])
    check(ref["authority"]==foreign["authority"]=="DENY_ALL" and ref["external_actions"]==0)
    check(ref["rows_sha256"]==foreign["regenerated_hia_sha256"]==sha(d[10409]))
    check(foreign["rust_features_hia_sha256"]==sha(d[29769]))
    tables=[]
    for k in (10409,29769):
        y=parse(d[k])
        by_key={(x["size"],x["frame"],x["mask"]):x for x in y}
        check(len(y)==len(by_key)==192)
        tables.append(by_key)
    check(tables[0].keys()==tables[1].keys())
    rows={}
    for meta,k0,k1 in zip(ref["sizes"],[29327,38933,4358],[28441,14517,35747],strict=True):
        name,n=meta["size"],meta["width"]
        check((name,n)in [("0.1B",1024),("0.5B",2048),("1B",2560)])
        x,y=d[k0],d[k1]
        info=foreign["sizes"][name]
        check(meta["fixture_sha256"]==sha(x) and info["sha256"]==sha(y))
        check(len(x)==len(y)==meta["fixture_bytes"]==32*n+16 and x[16*n:]==y[16*n:])
        values=[struct.unpack("<%df"%(8*n+4),b)for b in [x,y]]
        check(all(math.isfinite(q)for z in values for q in z))
        quant=[[round(q*Q)for q in z]for z in values]
        variation=lambda v:sum(a!=b for a,b in zip(*v,strict=True))
        check(variation(values)==info["fp32_diff"] and variation(quant)==info["q24_diff"])
        check(max(abs(a-b)for a,b in zip(*values))==info["max_abs"])
        heads=[quant[0][4*n+(n+1)*i:4*n+(n+1)*(i+1)]for i in range(4)]
        largest=max(sum(map(abs,r[:-1]))for r in heads)
        radii=[];delta=[];uniform=[];identical=0;decisions=Counter()
        for f in range(4):
            dots=[]
            for v in quant:
                frame=v[f*n:(f+1)*n]
                dots.append([w[-1]*Q+sum(a*b for a,b in zip(frame,w[:-1],strict=True))for w in heads])
            raw0,raw1=([trunc(x)for x in t]for t in dots)
            delta.extend(abs(a-b)for a,b in zip(raw0,raw1))
            for mask in range(16):
                a,b=(decision(z,mask)for z in dots)
                for i,z in enumerate([a,b]):
                    check(dict(frame=f,mask=mask,size=name,**z)==tables[i][name,f,mask])
                identical+=int(a==b)
                check(a["selected"]==b["selected"])
                decisions[a["selected"]]+=1
                for row in [a,b]:
                    radius=stable_radius(row["raw_q24"],mask,row["selected"])
                    if radius is None:continue
                    radii.append(radius)
                    room=min(4*Q-abs(s)for s in row["raw_q24"])
                    uniform.append(min(room,radius)*Q//largest)
        check(info["unique_logit_count"]==len(delta)==16 and sum(t>0 for t in delta)==info["logits_different"])
        check(max(delta)==info["max_logit_delta"]<=min(radii))
        check(decisions[4]==meta["abstentions"] and sum(decisions.values())==meta["cases"]==64)
        hidden=max(abs(a-b)for a,b in zip(*quant))
        rows[name]=dict(edit=experiment(heads,quant,n),width=n,cases=64,abstentions=decisions[4],identical_rows=identical,
                        changed_logits=sum(t>0 for t in delta),max_logit_delta=max(delta),
                        score_box_radius=min(radii),checked_nonempty_masks=len(radii),
                        max_row_l1_q24=largest,certified_hidden_radius=min(uniform),
                        observed_hidden_delta=hidden,bound_covers_observed=hidden<=min(uniform))
    check(foreign["decisions_changed"]==0 and foreign["compared"]==192)
    return dict(sizes=rows,margin=M,Q=Q,authority="DENY_ALL",external_actions=0)

def det(t):
    # Fraction-free elimination with exact row swaps.
    a=[list(r)for r in t]
    n=len(t)
    sign=den=1
    for i in range(n-1):
        p=next((k for k in range(i,n)if a[k][i]),None)
        if p is None:return 0
        if p!=i:
            a[p],a[i]=a[i],a[p]
            sign=-sign
        q=a[i][i]
        for k in range(i+1,n):
            for j in range(i+1,n):
                v=q*a[k][j]-a[k][i]*a[i][j]
                check(v%den==0)
                a[k][j]=v//den
        den=q
    return sign*a[-1][-1]

def interpolate(frames,heads):
    from fractions import Fraction
    width=len(frames[0])
    check(len(frames) in (4,6,8) and all(len(x)==width for x in frames))
    cols=list(zip(*frames,strict=True))+[(Q,)*len(frames)]
    change=[[a-u[0]for a in u[1:]]for u in cols[:-1]]
    dot=lambda x,y:sum(a*b for a,b in zip(x,y,strict=True))
    residual=change
    indices=[]
    for _ in range(len(frames)-1):
        j=max(range(width),key=lambda j:dot(residual[j],residual[j]))
        a=residual[j]
        check(dot(a,a)>0)
        indices.append(j)
        u=math.gcd(*a)
        a=[x//u for x in a]
        scale=dot(a,a)
        residual=[[scale*x-c*y for x,y in zip(b,a)]for b in residual for c in [dot(a,b)]]
    basis=[change[k]for k in indices]
    den=det(basis)
    check(den!=0)
    out=[]
    for row in heads:
        y=[trunc(dot(row,t+(Q,)))for t in map(tuple,frames)]
        t=[s*Q+(Q//2 if s>0 else -Q//2 if s<0 else 0)for s in y]
        z=[s-t[0]for s in t[1:]]
        w=[0]*(width+1)
        for r,ix in enumerate(indices):
            h=basis.copy()
            h[r]=z
            w[ix]=round(Fraction(det(h),den))
        w[-1]=round(Fraction(t[0]-dot(w[:-1],frames[0]),Q))
        err=[s-dot(w,u+(Q,))for s,u in zip(t,map(tuple,frames))]
        for iteration in range(12):
            if 2*max(map(abs,err))<Q:break
            def merit(e):return (max(map(abs,e)),sum(v*v for v in e))
            old=merit(err)
            best=(old,None)
            for l,u in enumerate(cols):
                for sign in (-1,1):
                    e=[s-sign*v for s,v in zip(err,u)]
                    if merit(e)<best[0]:best=(merit(e),(e,l,sign))
            if best[1] is None:break
            err,l,sign=best[1]
            w[l]+=sign
        out.append(w)
    return out

def digest(rows):
    return sha(b"".join(struct.pack("<%dq"%len(w),*w) for w in rows))

def apply_interpolation(base,record):
    # Offline candidate only. Caller must authenticate the report separately.
    check(len(base)==4 and len(base[0])in (1025,2049,2561))
    size=len(base[0])
    check(all(len(w)==size for w in base))
    check(digest(base)==record["base_q24_i64le"],"unexpected base")
    code=record["paired_code"]
    check(len(code)==4)
    dense=[[0]*size for _ in range(4)]
    for j,line in enumerate(code):
        prev=-1
        for i,k in line:
            check(type(i)is int and type(k)is int and prev<i<size and 0<abs(k)<2**63)
            dense[j][i]=k
            prev=i
    check(digest(dense)==record["edited_q24_i64le"],"unexpected candidate")
    return dense

def experiment(heads,quant,n):
    buf=[ [t[f*n:(f+1)*n]for f in range(4)] for t in quant]
    sparse=interpolate(buf[0],heads)
    both=interpolate(buf[0]+buf[1],heads)
    def changed(rows):
        l1=max(sum(map(abs,w[:-1]))for w in rows)
        raw=selected=drift=allchanged=outside=0
        gaps=[]
        for i,t in enumerate(buf):
            num=lambda w:[r[-1]*Q+sum(a*b for a,b in zip(r[:-1],x,strict=True))for r in w]
            for x in t:
                before,after=num(heads),num(rows)
                if max(abs(trunc(y))for y in after)>4*Q:
                    outside+=1
                    continue
                raw+=sum(trunc(v)!=trunc(u)for v,u in zip(before,after))
                for mask in range(16):
                    a,b=decision(before,mask),decision(after,mask)
                    selected+=int(a["selected"]!=b["selected"])
                    drift+=int(a["v_q24"]!=b["v_q24"])
                    allchanged+=int(a!=b)
                    if mask:
                        rad=stable_radius(b["raw_q24"],mask,b["selected"])
                        room=min(4*Q-abs(s)for s in b["raw_q24"])
                        gaps.append(min(room,rad)*Q//l1)
        return dict(nonzero=sum(a!=0 for w in rows for a in w),head_l1=l1,
                    raw_changes=raw,choice_changes=selected,magnitude_changes=drift,
                    any_row_change=allchanged,outside_frames=outside,hidden_radius=min(gaps))
    def patch(rows):
        return [[[i,k]for i,k in enumerate(w)if k!=0]for w in rows]
    def holdout(f):
        train=[x for arr in buf for j,x in enumerate(arr)if j!=f]
        rows=interpolate(train,heads)
        check(len(train)==6)
        tested=outside=changes=drift=lost=added=identity=seen_exact=0
        grids={den:[0,0,0,0] for den in (2,4,8,16,32,64)}
        for t in buf:
            for j,x in enumerate(t):
                num=lambda w:[r[-1]*Q+sum(a*b for a,b in zip(r[:-1],x,strict=True))for r in w]
                before,after=num(heads),num(rows)
                if max(abs(trunc(y))for y in after)>4*Q:
                    outside+=int(j==f)*16
                    continue
                for mask in range(16):
                    a,b=decision(before,mask),decision(after,mask)
                    for den,stat in grids.items():
                        # Exact numerator in Q(48+log2(den)), rounded toward zero once.
                        mid=[((s*(den-1)+u)//den if s*(den-1)+u>=0 else -((-(s*(den-1)+u))//den))
                             for s,u in zip(before,after)]
                        val=decision(mid,mask)
                        if j==f:
                            stat[0]+=int(a["selected"]!=val["selected"])
                            stat[1]+=int(a["v_q24"]!=val["v_q24"])
                            stat[2]+=int(a!=val)
                        else:
                            stat[3]+=int(a!=val)
                    if j!=f:
                        seen_exact+=int(a==b)
                        continue
                    tested+=1
                    changes+=int(a["selected"]!=b["selected"])
                    drift+=int(a["v_q24"]!=b["v_q24"])
                    identity+=int(a==b)
                    lost+=int(a["selected"]!=4 and b["selected"]==4)
                    added+=int(a["selected"]==4 and b["selected"]!=4)
        check(tested+outside==32)
        return dict(denominators=grids,calibration_identical=seen_exact,states=tested,outside=outside,choice_changes=changes,
                    magnitude_changes=drift,all_identical=identity,offer_removed=lost,offer_added=added)
    paired=changed(both)
    check(paired["any_row_change"]==paired["outside_frames"]==0)
    code=patch(both)
    local=[r[:]for r in heads]
    before=digest(local)
    proof=dict(paired_code=code,base_q24_i64le=before,edited_q24_i64le=digest(both))
    local=apply_interpolation(local,proof)
    check(local==both and digest(local)!=before)
    after=digest(local)
    check(digest(heads)==before)
    import copy
    corrupt=copy.deepcopy(proof)
    corrupt["paired_code"][0][0][1]+=1
    for rejected,meta in [(local,proof),(heads,corrupt)]:
        try:apply_interpolation(rejected,meta)
        except ValueError:pass
        else:raise ValueError("invalid change accepted")
    local=heads
    check(before==digest(local))
    return dict(paired=paired,sparse=changed(sparse),doubled=changed([[2*k for k in w]for w in heads]),
                paired_code=code,base_q24_i64le=before,edited_q24_i64le=after,
                rejected_wrong_base_and_payload=True,restore_from_held_base=True,leave_one_frame_out=[holdout(f)for f in range(4)])

def archive(data):
    raw=decode(data)if data.startswith((b"\x1f\x8b",b"\xfd7zXZ"))else data
    out={}
    for n,b in members(raw):
        key=PurePosixPath(n).name
        check(key not in out,"duplicate basename")
        out[key]=b
    return out

def archive_checks(d):
    out={}
    for j in [17739,23433,31998,38786,38808,42202]:
        raw=decode(d[j])if d[j].startswith(b"\x1f\x8b")else d[j]
        index=[(n,len(z),sha(z))for n,z in members(raw)]
        out[j]=dict(files=len(index),bytes=sum(t[1]for t in index),index_sha256=sha(canonical(index)))
    data=archive(d[31918])
    import numpy.lib.format as fmt
    cnt=0
    for name,b in data.items():
        f=io.BytesIO(b)
        check(name.endswith(".npy") and fmt.read_magic(f)==(1,0))
        shape,order,dtype=fmt.read_array_header_1_0(f,max_header_size=4096)
        check(not dtype.hasobject and math.prod(shape)*dtype.itemsize==len(b)-f.tell())
        cnt+=1
    check(cnt==9)
    return dict(archives=out,numpy_headers=cnt)

def coordinate_check(d):
    f=archive(d[6690])
    for key,v in parse(f["ARTIFACTS.json"]).items():
        check(len(f[key])==v["bytes"] and sha(f[key])==v["sha256"])
    r=parse(f["RESULT.json"])
    a,b=(f[k+"-COORDINATES.jsonl"]for k in ("CANDIDATE","ORACLE"))
    check(a==b)
    keys=set()
    for line in io.BytesIO(a):
        x=parse(line)
        check(set(x)=={"key","fp64_le"} and isinstance(x["key"],list))
        k=canonical(x["key"])
        check(k not in keys)
        keys.add(k)
        check(re.fullmatch("[0-9a-f]{16}",x["fp64_le"]))
        check(math.isfinite(struct.unpack("<d",bytes.fromhex(x["fp64_le"]))[0]))
    n=len(keys)
    check(n==401278==r["comparison"]["coordinates"]==r["comparison"]["bitwise_equal"])
    check(all(r[k][k+"_coordinates"]==n for k in ("candidate","oracle")))
    check(r["calls"]["optimizer_updates"]==0 and not r["qualification"] and not r["all_closed"])
    return dict(bitwise_coordinates=n,coordinate_bytes=len(a),unique_coordinates=n,aggregate_sha256=sha(a),
                capsules=len(r["capsules"]),qualification=False,optimizer_updates=0)

def math_checks(d):
    f=archive(d[12998])
    check(f["NUMERICAL_RESULT_V1.json"]==f["RESULT.json"])
    z=parse(f["RESULT.json"])
    ns=[x for y in z["checks"]for x in y["checks"].values()]
    measured=[x for x in ns if "limit"in x]
    check(len(ns)==z["numerical_gate_count"]==30 and all(x["passed"]for x in ns))
    check(all(math.isfinite(x["value"]) and x["value"]<=x["limit"]for x in measured))
    check(z["labels_used_for_derivative_check"] and not z["checkpoint_modified"])
    check(not z["training_executed"]and not z["task_quality_scored"])
    sealed=parse(decode(d[35906]))
    t=sealed["transition_table"]
    check(t["delta_grid_rows"]==6145 and t["delta_grid_step"]==1/4096)
    check((t["delta_grid_rows"]-1)*t["delta_grid_step"]==2*t["extrapolation_limit"])
    count=failed=coeffs=0
    results={}
    for split,methods in sealed["selection"].items():
        check(split in "ABC")
        results[split]={}
        for model,rec in methods.items():
            check(model in ("literal","smooth","zero","lif","glm","rate"))
            candidates=rec["candidates"]
            order=sorted(range(len(candidates)),key=lambda i:candidates[i]["dev_logloss"])
            i=rec["candidate"]
            check(i==order[0])
            for v in candidates:
                e=v["fit"]
                check(len(e["mean"])==len(e["sd"])==len(e["coef"])-1)
                check(all(math.isfinite(w)for w in e["coef"]+e["mean"]+e["sd"]+[v["dev_logloss"]]))
                count+=1
                coeffs+=len(e["coef"])
                failed+=int(not e["success"])
            k=next(j for j in order if candidates[j]["fit"]["success"])
            results[split][model]=dict(selected=i,fit_success=candidates[i]["fit"]["success"],
                selected_logloss=candidates[i]["dev_logloss"],first_successful=k,successful_logloss=candidates[k]["dev_logloss"])
    return dict(derivative_gates=len(ns),measured=len(measured),task_scored=False,derivative_labels=True,
                candidates=count,coefficients=coeffs,fit_unsuccessful=failed,selection=results)

def owner(d):
    physical={}
    for j in (26044,29382,43717):
        x=parse(d[j])
        check(math.prod(x["states_shape"])==x["words"]and x["passed"] and not x["physical_states_stored"])
        check(x["frames_matching"]==x["intents_matching"]==x["prefixes_matching"]==list(range(1,17)))
        physical[x["size"]]=x["words"]
    r=parse(d[26002])
    check(not any(r[k]for k in ("whole_domain_rollback_detection","physical_host_power_cut",
        "original_rust_process_started_in_this_test","authority")))
    check(r["entire_old_snapshot"]=="linked")
    check(len(r["interrupted"])==9 and all(q["signal_exit"]==-9 for q in r["interrupted"]))
    check(len(r["negative"])==17 and all(v=="unconfirmed"for k,v in r["negative"]))
    check(len(r["simultaneous"])==3 and all(q["entrants"]==5 and q["winners"]==1 and q["conflicts"]==4
        for q in r["simultaneous"]))
    t=parse(d[31237])
    check(t["baseline"]["counterexample"]is None and len(t["mutants"])==3)
    check(all(k["counterexample"] for k in t["mutants"]))
    m=parse(d[20371])
    check(m["cases"]==20 and m["fresh_executions"]==60 and m["ordinary_cases"]==16)
    stats={}
    for k,x in m["methods"].items():
        check(k in ("fast_kkt","scalar_dual","slsqp"))
        check(x["statuses"]==dict(already_feasible=1,infeasible=1,maximum_corner=2,qualified=16))
        stats[k]=dict(end_to_end=x["all_end_to_end_seconds"],solver=x["all_solver_seconds"])
    return dict(words=physical,matched_frames_each=16,physical_stored=False,whole_domain_detection=False,
        interrupt_points=9,modeled_single_winner_batches=3,negative=17,ordering_mutants_with_counterexamples=3,
        power_cut=False,authority=False,independent_solver_seconds=stats)

def structural(d):
    keys=[3212,4392,4836,6508,7734,7750,9773,11259,13908,16929,40417,6441,7073,13627,26765]
    for k in keys:check(isinstance(parse(d[k]),dict))
    lines=0
    for k in (11494,32315):
        for line in io.BytesIO(d[k]):
            check(isinstance(parse(line),dict))
            lines+=1
    texts=[7829,20551,26661,33863,35485,37863,5334,8599,10331,12439,14902,27989]
    for k in texts:check(len(d[k].decode("utf-8"))>0)
    return dict(json_objects=len(keys),jsonl_rows=lines,texts=len(texts))
def run():
    a=argparse.ArgumentParser()
    for k in ("data","ledger","previous"):a.add_argument(k,type=Path)
    args=a.parse_args()
    report=roll(parse(args.previous.read_bytes()),parse(args.ledger.read_bytes()))
    d={int(r[0][1:]):content(args.data,r)for r in REFS}
    report.update(refs=REFS,bytes_new=sum(v[2]for v in REFS[:COUNT]),route=route(d),structural=structural(d),owner=owner(d),math=math_checks(d),archives=archive_checks(d),coordinates=coordinate_check(d))
    print(canonical(report).decode())
if __name__=="__main__":run()
