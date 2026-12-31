"""Aggregate static archive checks and an independent binary64 column extension."""
import argparse,ctypes,hashlib,json,struct,sys,tempfile
from pathlib import Path
def sha(raw):return hashlib.sha256(raw).hexdigest()

def build(deps,src,work):
    check(sha(src.read_bytes())==SRC)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('append28',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/'once.so'
    second=work/'twice.so'
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='e92b6665d86fe824fbc730c133f2decf01b7cd119274433ac941768becde0071'
FROZEN={"core":"2e16e84cd03f4df1627a9c4e835a810431e8ca497ccb2fc0002f3a2ff049c1c7","object":"d55d1237e3570c052dcd3377d3af8ed1ff607c95203023bc0c2e0fde2e244200","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"e139ab6f20416bf01b4a2b247a200249c8ee94f40c373a3f574122ca3dbcf802","bytes":13712,"rebuilt_twice":True}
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
REFS=[["B10275","3abeb5e5112cc7ae40bfadfb473439f1c6c0fc3a",1912,"6ae11518793fef0b5c02c5504a37e848ed60a172468a0a39c145a81f904b657b"],["B10324","3b00d5a6d8f3fdfd3b1e3345f2b9cc23abc81f34",1674,"a75b8004a5e41ee2d4ff02e6adc5b4afa1441c416580b46073d71ff8b614b35a"],["B18815","6be5a4ea16109412fa39c6acb2e9841616b44266",1331,"7fcb610510cc3ad42cb12227fb5cddf76a05080c5e82ee53b72b8f6f96b9933b"],["B19066","6d3febd3816cb69342f11dea65958442c7cba7a3",2283,"0d79c6797247317b7aa6a1860a59bf54f381d1263a4426fc0f51c4b9fd65516e"],["B19442","6f90056fc4c7f88e42760331c52ebbb09856e2c6",1044,"26a52ca9e49dddf53df08c1990c0fb9345fc4f80e91976356390c1edfe7cc3bd"],["B23929","891d4db99c89ea9db8ae8f5f44e1784785b0e0f9",2096,"01e6120776c431c9160357a6c2297dcb6982e842d774faa797abaa5939f5c913"],["B30989","b126f44e78b1cc302c115b198f0bea1ad0e0841c",992,"ad09ede1a7089b4b37921fd130e78950f6da56dadff335f50247d4cd3b562bd6"],["B40160","e53c75222bc79a3be7a7dd6567e7df0c5bba236f",1532,"b2b427a078cff05365f3b0133fa3402e2dc0cd77e7b12e2091390463347fce27"],["B41625","edc1e5c8eb907c063eb254af645cb8515f7ad308",7704,"45ddb9eda4f1e201766f170f6e227df21052d9ee4394c1bdc2a41b27b2058ca3"],["B5507","1f551e852cd9959816f38ee4a420454683294b3b",4361,"2d75295561c6d6263ce2ea0136526043863dbbe2ad7813ef8bb7131db4df1345"],["P10118","a35d66f64bb9f79bbd2f84d1a8f756f322a0e002",904750,"c78a2991a82534478587c90486017e149e919f8e400202d6fcd062d080354af7"],["P10487","5fe98ddfbdc74ac7bb5ac66af1d30782493dbbf7",603880,"061b1ea5a33e148d130ced15deeec73e55587fac354972902f45f295a53a266e"],["P1217","1e3d677119fc27705284ce0b4291f28fc460f373",40019,"bb1b4452e8b4dbbdedeb4a820993b8810ab994f15bba21b425b87929b7322063"],["P1218","c6291521b6eda606bb37629f0fdc51c76a79d2fa",45283,"6c37f5562dffa22adf490da51e78c4182c7eb172564606dcfaa21e424493bc22"],["P3842","c2c8937d94674fda5ffa587f54a989ad191c95d5",3069960,"ff56c901bd761e032f805055b44c5a72464e9ae2fa7a10bfc9641069b7af7975"],["P3843","36eabd2d0ceb98ee20093541c840dae9a87f7b55",122816,"21a2c516279685586d51e3caa92c7ab374155518d855b001668071af1cec65aa"],["P3845","78744ab6431f076be99019347357a0bb11db4a2d",168410,"fcf6f7ae8cbaef11921ebcb66555f4080e0ae3c66af699730b364bd6b87837b9"],["P3921","fd1c1d295e28cfafd8876efc6348cf0b70332e71",293549,"5613b79369b9b47ce42dac501dfdc3c6a4a0084dd653ced9d80c3e644dcc5819"],["P3922","3ba8f4c4622ca400ed353712bd16bb5c21ba852a",11714,"a159aa40d4f22d8edca5718d5056d6ad2feaf3c01dbe2be27ce19ad5d927e357"],["P3923","3b54628022990d5253c811e2b810993901e8bf30",152650,"92b201cf2f2cf4364aada0c48498e85ca6e7fb1e5f3d5ee5b77ff7667173bec6"],["P3924","739928a7f9bf24b9948c43871cfa90bc1531aa07",59628,"3d38afff014e88b0326d9ecf5853e7752bb26e3b685f745ffcc72fd97e8c8adc"],["P3925","d6c38148067b06e7b55b01760eede2ac51d00944",90757,"def6c62f983c6f1bf128e8ce326c7287ed55348081eb80569fd706b6ee49bc4e"],["P3926","8ae9b3d727f90485f150ffd746ac2b860bc648dc",113356,"ac8ba7ca972d31842d5d5ceb828ddb8c2876f9434b701c94350c41ad86a60cb8"],["P3927","2114276247548836a65120331bb898672b0e03dc",30099,"db9dfafac11f19a75eacf543147668284ac93595356cad2bf20ccba14c7f1c67"],["P3928","4253da22cf654ea22cf47f91956e1b43023fb330",117181,"df1cf030aa0634bde02903b3738a953458fd94fea0010c19509a1f292335650f"],["P3929","30ac340997ce558f4a6cdda19d5b29223010c40f",31389,"5ec1955476f71f40178720e78cae0925bc2d9f6c0368faf86299213c4c94c21f"],["P3930","42263600151d7f25439bdf518a29f511e09c69e5",290443,"d91d3b47f6ba1ef2d7e580be4491ca977243446f8206ae8952ab39b9863c8699"],["P3931","ae2fe27650d534f933529fdf097bd85c9eaf4233",280825,"98230f12f0a2d1b23c293f57070a9918be480be8728f99e03d243b0cee6442ba"],["P3932","4de9561e5b0b45dfa7a5fb9578196850e9e17a3f",6056,"0c6e16f9c5d3bef4c7a3212eb37f6c605a8300b165e2db4aae59a6cce2d45d70"],["P3933","b3074d09adb3ab060a31ec425f212a57c25f36c4",11598,"6d9c79f8e09ce7f6964cc6500128ea27e9e04de4299b539f1f9529f1c27f4c8a"],["P3934","c77a51caedbd3b3577c9a0ee32bf58d6d2d3f0a2",32143,"283f9e9fb265e47ef250611477062770e0d9cb28ad9faa2a859f01848afeaeb6"],["P3935","572c1b5bcc32688b719d1a3808d2164d60e1349f",10271,"2c3cc67d8bb2ac5ed78e5cbf8c438b1538bfb5fb28e3e9145bf475a983ef21e1"],["P3936","03f5d553b59bd39b1f89e7cb7de07ca89d24d01f",17764,"25f79ec2866a5573e988adc2a12f59a52e64be1fb9ae21f7bd911e96e9b4df51"],["P3937","a68133881db0e11de4d09c826a8e83b3f3dcdc83",14236,"b7f1ef49864eac8797175001f393fecfde83d60c9dfd449e474e0b2fda66d51a"],["P3938","378efbc33c2a47b936d8609f47222e3ca63291f0",23397,"cf29e48bbd3c55a9b5db9c765c4770fdb6590cc714204ab4c9b2cb268209480e"],["P3939","8a44985ad364cf60c4ff943194acff225395edff",161748,"3c9ad997f9c9389190e666ed9750ee83d61cba7b44cb85b12f5939412ce615c0"],["P3940","e69eb1b7f63c3e966ebc96e168a29ad2bfff5dce",11204,"d8ff44c48bdf32b2887ecda10eebf6d74287e444d51a5d097f0600b1970ab7ad"],["P3941","7b308e591ad279568a9a61f2b94aa8aaa7899cf7",29846,"ae08d2837551029e43d8e59b5b6aac7aded72bd8642aa70c22ea19ef0a8b562d"],["P3942","c764b699d37aa4380b112032e7868715655a4729",90956,"06641d54f9247656df3655c28f19ae9e7ac36b9a001d805dbddf5847d86287bb"],["P3943","156e601eedd97a7df48915f7269379d70017d00f",91326,"2f22af0718775be4346a1b69e530702c628dda1cf8457c24f7d0264f50627865"],["P3944","3a75b2f9bf63f97ab948a03176709ffdc43afb76",91155,"c2176775a3998fb925b6e4626dfda4623cf68683e2cc3325aac93c358bea8320"],["P3945","7403ba4da6fb92db11733075c58d0e05d3615eab",90622,"990f74bd4f7db67ada016d698851e5d90c32d51b3aec2fe618416958f6d43be9"],["P3946","0810b00edc923aca97c05f156355454c0180991b",26151,"3efff8e987a255d7f28de547bb7d488fcaf1e063539891f355ac4cb48c567fd0"],["P4718","86efa8466b22ddbf90643b7ba3a2be447029068e",435729,"5cc54c4c29a4133027166698cf4e85c1f811eaff7e7f4bbe8c7ed3c7c5722137"],["P4719","445c62a6e9ef5b1a7ee6e5c8862ca548faba5467",18285,"bb6a13cd86a4418923a95fc6928c98f004f6b73659294d662b81a187c5b0e15b"],["P4720","fe08b2eff25d5edcbf01aa054789213790857067",1934,"fe1e41fabd0e6b84c36a8f7747d85818fe83a29c5ec62b9a7c9de3f49ac8e684"],["P5181","8d18694f8be3f10da130622d3564897d1cc35673",493926,"89a7c78a0cf01aba4f1cf15a0672274c8be95c35e18cfd6f74d0c0c87a234ab7"],["P5372","fea6a3a3f36c11160246f2bf557ebc1f245d5d3a",24178,"2aa562327b402745f18418cb72ee74f51ac97c557a481c0daebab5f7a9028cf4"],["P7682","b7b960868838f89730f6e9e2745a294945e5240e",237030,"f7210799cac96535ce3127e7723dd4a49eb94154c63c8c445e1349a143597eb6"],["P7683","76d185deff0bf1d3047e6a6da044164c8335eb67",240244,"b7994d547cb8f6cb78b62e6c01eb5a91c147eb14b744c3bda41f11e413835fdc"],["P7684","0c33b082aa26d44b7c57fe4ebc6cc22db77cac5a",232113,"e1650858c490d569d54a8e9566af094df4e8bf8a147d33c2467e5ff229fa9012"],["P7685","36d8342284dba4ad89094ba90904629393a722e5",211868,"974d92775497ee96848efbfcf246f967bbf0b0493db65d9e0d06e4efd4438831"],["P8176","d1e76e7675e88ee7a02998e80fbc232f1c8dcc65",199907,"8592143975b9f3e9cd08141e68a22bcc859ccae23c14d4c330cc604ee0af21e8"],["P8177","68a97b94f4b7fa374d543253ee33b426a03dde0d",200019,"5db27f377663134f49718da620fb9641ec168399474a493dbeaf15c3b5538cd6"],["P8178","5c23e0cc74f31362d3ae77a84c6ad8faae3614c7",199727,"673045c7ff2a67781c83683e5c7e8a5f8de43a009c0808a9632ce9398e132b62"],["P8179","dc2c82ffeb374444405426f4cbff9340acdd2957",199638,"f85d999d1c64dd746a335cebac6fbd32df9a54373f02afafb15ce2563a8249c6"],["P8180","6365608e176ddaa933a25100da8f35246e950272",194036,"0a6a6326a722139004d3f22645b6152b76b2281fb0fc6658ee94214a9f6b0c8c"],["P8185","677886b20143f5a7276782021b0d827e9b3f3884",205187,"1df6335b30789dff1ef32768aaaefefbafba0c9e94132d35b2934ae1961367fd"],["P8211","5b5f183672711f0e36eec9a036e2499bfeaac8d2",8333,"c98d3808966e6b99a406a96a34583ee3801537702c2e5ddfa2391335d06812bb"],["P8212","2ac7fa3096f2bf5305e184eca2380665678a6018",88005,"edb2a73301caaee2ac109b939f171eb9ce65a725d58699b55072d4caf7ec0b04"],["P8214","32d2941458c8815291f8139f6bff7f87c9035be8",9046,"2093f547ffadc4a4c81ad8397f828d5c15deeeb37c600bbea2348186c150c73f"],["P8414","b8d03b2eaca070363d4208c4653131e4a5bbd35a",145268,"7ddda17c790a5edfaaba1e6e90e364376ea5007d7fe90162c9f67e8e6b42e9f6"],["P8758","835bf940c4449963b9cb9a88b98c0def0ae4fd53",469481,"a7e119f8f8bf27c4cd9a716e2a6c6f7880743756096377c1ff6f3c034c7bc228"],["P8780","9ee7e47622f9ea2057f1c3372d42180ce1e34d29",1026177,"2ae0776e6c36e3748d1462465b9c0b1d2e735e7e772ca03cf34b0ed55b7ead6c"],["P8828","755aa4e08ce19973c58875a60d8139f470d562ac",87149,"21baad840b95174e50c4c0b6ab53cae69af4e513e7ad574c236a9da30b937101"],["P8829","1f8a526add7992b0d1c682140fdae3eb26e23935",1149,"89c003f8048e11a6c8ba317b668e73bb5490271af018f891080367ab2d0b957b"],["P8876","6a431807352f0f89096a0b1c827041d18ebdf9c3",529291,"672fcf9b0b4c7217a8e103fff7c1dc521b5894770e1a97afda72edd7431fd9cf"],["P8880","7c9185c8dd6489f2062e506927cfae3922ecd598",516314,"1aabf826963b5b7bdba04c931dcc8813f9654a2a8be9566b714332a2cfea1c3d"],["P8882","7aa0336274d17e82e8589cd7178b78860d9ce253",435443,"cbbe26f4ea303070617df2b64b83fa79444d65ec9941dad0df6b21342b1c9283"],["P8895","b5068d22cda58289739c4b144449a7316d632603",53950,"2da1182ba5b9f79a8db76a208f857bbc416a5039c5ca91172e2dacccfcf8c5ab"],["P8903","dd6066b511cb34dc4181230f9b5d1f26c8ff50cb",126760,"73453355b417a5bb909145a2092fd7a808d47d839bcc1c2dff945ec5323876ac"],["P9141","6e367c423f19a25627604ce77fd3bd739e2ac0f1",72001,"82c7657e7157e687ee3d38f863038cbddbdf0759e08edb5dc4bedc501ae9c971"],["P9143","846639ebda62c0856b34bc7d1d0eaee874978354",49705,"25fce27683b4d4f39dc845c92d2769a306c57c037a5130c71232faa551a7e115"],["R17097","633e011a7b73bfcfd26aa34ce16b58e8c7e76c78",712,"de70d22608b8fe1fc0651e1e558e229d91368af7855120d3e5935e96f609594a"],["P9142","da66076ba78431ddf03c44790ec10dd5b7230188",67897,"2ce2b6722d72528409516c56aa23ff04427bf24e2109690f77f465ed076de8fa"],["x21p1","ee4d4519733ea69c046c4d91b50f24fddb2c27ba",10306,"7b1dad2475d2e907b4009d868dd0c680beaf2a16bace997597c203587c723023"],["x21p2","d54569de58efc837376c881ff67ec8e0aa58236b",1633,"3c30f2d7341e7ed3ef7fc040e607f9a9294ec27a032aacfdfd692501918be0d2"],["x21p3","61092ff9b07aa36878518cbd8c77518d5a0b9a99",6220,"829d1bbe1f04cb5ea61470c7045bd713e3495bb8c0d51882c1243200e4e7f9de"],["x21p4","a49a26a0e68902cca8eaa0f2d89575959f130342",33664,"b654a26a489dfaccad0e2a479dbca4dd193ca2cd46f3afc8c36028c120bd1799"],["x21dP8903","717ecfcc9acd994d471620812b38d1d19692f560",57650,"ebd62bdcc81fcdb325ea66b684ac7d349cbc29fe412ff52e43571fb679308598"],["x21model","118e1224cea9a7042114b5570ce7d1378a7b9d4e",13765,"40f9c947c8b5c758326756d41c12fd4c53a4411222c4cf124bf24e46ba4741dc"]]
COUNT=75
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
    check(bits.bit_length()<=len(ordered) and previous["covered"]==41918)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))



from statistics import mean
from pathlib import PurePosixPath
from fractions import Fraction as F
from collections import defaultdict
import os
os.environ["OPENBLAS_NUM_THREADS"]="1"
import numpy as np

def archive_checks(cache):
    b=lambda tag:content(cache,next(r for r in REFS if r[0]==tag))
    manifest=parse(b("x21p4"))
    bysha={v["sha256"]:v for v in manifest.values()}
    check(len(bysha)==25)
    checks=Counter()
    results={}
    out={}
    inventory=Counter()
    records=[]
    for r in REFS[:COUNT]:
        tag=r[0]
        raw=content(cache,r)
        if tag.startswith("B"):
            if tag=="B41625":
                check(b"OK"in raw)
            else:
                checks["checksum_files"]+=1
                for line in raw.splitlines():
                    check(re.fullmatch(rb"[0-9a-f]{64}\s+.+",line))
                    checks["checksum_declarations"]+=1
            continue
        if tag.startswith("R"):
            check(parse(raw))
            continue
        if tag=="P9142":continue
        if tag in ("P9141","P9143"):
            if tag=="P9141":raw+=b("P9142")
            raw=base64.b64decode(b"".join(raw.split()),validate=True)
        data=raw if raw.startswith(b"PK")else decode(raw)
        if data.startswith(b"PK")or data[257:262]==b"ustar":
            checks["zip" if data.startswith(b"PK")else "tar"]+=1
            hashes={}
            keep={}
            for name,z in members(data):
                hashes[name]=sha(z)
                checks["regular_files"]+=1
                checks["expanded_bytes"]+=len(z)
                fn=PurePosixPath(name).name
                if tag=="P10118"and fn.endswith(".json"):
                    records.append(parse(z))
                if tag in ("P10487","P8903","P8895"):
                    if fn=="PUBLIC_FILES.json":
                        linked=b("x21p3"if tag=="P10487"else"x21dP8903")
                        check(z==linked)
                        published=parse(z)
                        folder=name[:-len(fn)]
                    if fn.endswith(".npy"):keep.setdefault(fn,[]).append(z)
                    if fn in ("DEVICE_RESULT.json","MODEL_BINDINGS.json","INPUT.json","CONTINUATION_RESULT.json"):
                        keep[fn]=parse(z)
                    if fn=="RESULT.json":
                        x=parse(z)
                        if "production_sources_unchanged" in x or tag=="P8895":keep[fn]=x
                if tag=="P3842"and fn in ("CERTIFICATE_RESULT.json","INDEPENDENT_REPLAY_RESULT.json"):
                    results[fn]=(parse(z),sha(z))
                if tag=="P1217"and fn=="result.json":
                    q=parse(z)
                    out["reported_local_partition_qualified"]=q["qualification_passed"]
                if tag=="P1218"and fn=="result.json":
                    q=parse(z)
                    out["reported_full_loader"]=q["complete_hepta_or_llm_loading"]
            if tag in ("P10487","P8903"):
                check(set(hashes)=={folder+u["path"]for u in published["files"]}|{folder+"PUBLIC_FILES.json"})
                for u in published["files"]:
                    check(hashes[folder+u["path"]]==u["sha256"])
                    checks["listed_public_members"]+=1
                if tag=="P8903":check(not published["contains_private_key_material"])
            if tag in ("P10487","P8903","P8895"):results[tag]=keep
            if 3921<=int(tag[1:])<=3945:
                info=bysha.pop(sha(raw))
                check(info["bytes"]==len(raw) and hashes==info["members"])
                checks["manifest_archives"]+=1
                checks["manifest_members"]+=len(hashes)
            if tag in ("P8211","P8212","P8214"):
                package={x["sha256"]:x for x in parse(b("x21p1"))["packages"].values()}[sha(raw)]
                check(package["bytes"]==len(raw))
                checks["adaptive_manifest_archives"]+=1
            continue
        if tag in ("P7682","P7683","P7684","P7685"):
            for line in data.splitlines():
                x=parse(line)
                check(re.fullmatch("[a-f0-9]{40}",x["git_blob"]) and re.fullmatch("[a-f0-9]{64}",x["sha256"]))
                inventory["legacy_rows"]+=1
                inventory["legacy_identity_claims"]+=int(x["git_identity_matches"])
        elif tag in ("P4718","P4719","P4720","P8758","P8780","P8876","P8882"):
            x=parse(data)
            inventory["structured_indexes"]+=1
            inventory["entries_or_paths"]+=len(x.get("entries",x.get("paths",[])))
        else:
            n=4 if tag=="P5372"else 5 if tag=="P8880"else 6 if tag=="P8185"else 2 if tag in ("P9141","P9143")else 3
            for y in data.splitlines():
                check(len(y.split(b"\t"))==n,tag)
                inventory["tsv_rows"]+=1
    check(not bysha)
    c,h1=results["CERTIFICATE_RESULT.json"]
    v,h2=results["INDEPENDENT_REPLAY_RESULT.json"]
    check(c["network_steps_sha256"]==v["network_steps_sha256"] and v["primary_result_sha256"]==h1)
    check(v["network_steps"]==c["network_steps"]==480 and v["cell_steps"]==c["cell_steps"]==3840)
    out["closed_loop_link"]={k:c[k]for k in ("network_steps","cell_steps","sequences","continuous_pde_discretization_error_proven","all_state_numeric_tubes_at_most_1e_3","all_readout_numeric_errors_at_most_1e_2")}
    check(len(records)==24)
    cores={}
    for k in sorted({x["core"]for x in records}):
        check(k in ("gru","continuous_diagonal_ssm","hx_distribution"))
        group=[x for x in records if x["core"]==k]
        check(len(group)==len({x["seed"]for x in group})==8)
        by_ce=terminal=loss_min=0
        for x in group:
            best=min(x["trace"],key=lambda y:y["posterior_ce"])
            selected=x["selected_validation"]
            if x["selected_update"]==best["update"]:
                check(selected["posterior_ce"]==best["posterior_ce"] and selected["loss"]==best["loss"])
                by_ce+=1
            else:
                check(x["selected_update"]==x["updates"]>x["trace"][-1]["update"] and selected["posterior_ce"]<=best["posterior_ce"])
                terminal+=1
            loss_min+=int(selected["loss"]<=min(u["loss"]for u in x["trace"]))
        cores[k]=dict(recorded_min_ce=by_ce,terminal_better_off_grid=terminal,also_min_loss=loss_min,parameter_count=group[0]["parameter_count"],validation_entries=sum(len(x["trace"]) for x in group),
                mean_selected_loss=mean(x["selected_validation"]["loss"]for x in group),mean_selected_ce=mean(x["selected_validation"]["posterior_ce"]for x in group),
                mean_updates=mean(x["updates"]for x in group),mean_fit_cpu_s=mean(x["fit_cpu_seconds"]for x in group))
    out.update(archives=dict(checks),inventory=dict(inventory),legacy_training=cores)
    return results,out

ACTIONS=("ACT","WAIT","OBSERVE","STOP")
Q=1<<24
def array(raw):
    z=np.load(io.BytesIO(raw),allow_pickle=False,max_header_size=512)
    check(z.shape[:2]==(11,4) and z.dtype==np.dtype("<f8") and np.isfinite(z).all())
    return z
def derive(base):
    # Event coordinates lie in [0,1]. Recurrence validation permits 1e-12 on either side.
    def upper(a,b):
        terms=[F(float(x))-F(float(y)) for x,y in zip(a,b)]
        return terms[0]+sum(max(x,0) for x in terms[1:])+F(1,10**12)*sum(abs(x)for x in terms[6:])
    mats=[base[i] for i in (4,8)]
    def second(s):
        return max(upper(row[j],row[1])+int(j==2)*s for row in mats for j in (0,2,3))
    stale=max(upper(row[j],row[2]) for row in mats for j in (0,1,3))
    guard=F(1,16)
    a=math.ceil((stale+guard)*Q)
    b=math.ceil((second(F(a,Q))+guard)*Q)
    check(F(a-1,Q)<stale+guard<=F(a,Q))
    check(F(b-1,Q)<second(F(a,Q))+guard<=F(b,Q))
    check(stale<2 and second(2)<4)
    return [a,b],dict(old_stale_margin=float(2-stale),old_insufficient_margin=float(4-second(2)),
                   new_stale_margin=float(F(a,Q)-stale),new_insufficient_margin=float(F(b,Q)-second(F(a,Q))),
                   row_drift=float(np.abs(base[4]-base[8]).max()))
def native(base,dll):
    fun=ctypes.CDLL(str(dll.resolve())).append28
    fun.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
    fun.restype=ctypes.c_uint64
    x=base.tobytes()
    src=ctypes.create_string_buffer(x)
    n=len(x)
    m=44*28*8
    for si,so in ((n-8,m),(n,m-8),(n,m+8),(n+8,m)):
        # Allocate full buffers even in the malformed-span controls.
        a=ctypes.create_string_buffer(x+b"\0"*8)
        y=b"\x7f"*(m+8)
        out=ctypes.create_string_buffer(y,len(y))
        check(fun(a,si,out,so)==1 and out.raw==y)
    out=ctypes.create_string_buffer(m)
    check(fun(src,n,out,m)==0 and src.raw[:-1]==x)
    return np.frombuffer(out.raw,dtype="<f8").reshape(11,4,28)

def encode(case):
    b=[.25]*4
    ready=[.5]*4
    memory=[0.]*12
    clock=0.
    for event,meta in zip(case["events"],case["metadata_words"],strict=True):
        x=[event[k] for k in ("risk","evidence","progress","uncertainty","budget")]
        dt=event["dt"]
        check(all(0<=v<=1 for v in x)and 0<=dt<=3600)
        for i,value in enumerate(x[:4]):
            gap=.825-1.65*value
            y=max(gap,0.)
            z=math.exp(-y)
            stop=-math.expm1(-y)
            call=stop**2*(469/2474*(2+z)+2944/11133*(3+2*z+z*z))+640/3711*(y*z**4-stop)
            put=(1+3*y)*math.exp(-3*y)
            hit=(.625+.5*y)*z*z if gap>=0 else 1-.375*math.exp(2*gap)
            lam=.5+hit
            steady=.5/lam
            db,da=math.exp(-.75*dt),math.exp(-lam*dt)
            q=(lam-.75)*dt
            integral=dt*db if q==0 else dt*max(db,da)*(-math.expm1(-abs(q)))/abs(q)
            gain=.1875*hit*integral
            equilibrium=(3*max(0,min(1,call))+9*put+4*hit*steady)/16
            b[i]=db*b[i]+gain*(ready[i]-steady)-math.expm1(-.75*dt)*equilibrium
            ready[i]=da*ready[i]-math.expm1(-lam*dt)*steady
            for j,tau in enumerate((.25,2,16)):
                k=3*i+j
                memory[k]+=(-math.expm1(-dt/tau))*(value-memory[k])
        clock+=dt
        check(len(meta)==7 and all(type(y)is int and 0<=y<2**32 for y in meta))
        stage=meta[0]
        check(stage in (0,1,2))
        stale=stage>=1 and tuple(meta[1:3])>(0x40000000,0)
        insufficient=stage==2 and tuple(meta[5:7])>tuple(meta[3:5])
        yield np.array([1.,*x,*b,*ready,*memory,int(stale),int(insufficient)]),clock
def choose(v,budget):
    return int(np.argmax(v[4])) if budget>0 else 1
def eval_profile(snapshot,device,w,proposed):
    check(snapshot["width"]==device["width"]==w.shape[2])
    check(np.array_equal(w,np.array(snapshot["weights"])))
    width=w.shape[2]
    check(device["gpu_weight_f32_sha256"]==sha(w.astype("<f4").tobytes()))
    check(device["all_output_f32_sha256"]==sha(np.array([x["values"]for x in device["observations"]],"<f4").tobytes()))
    counts=Counter()
    largest=defaultdict(float)
    windows=defaultdict(lambda:defaultdict(Counter))
    complete_inputs=defaultdict(Counter)
    prefix_inputs=defaultdict(Counter)
    rule_inputs=defaultdict(Counter)
    for item,arch in zip(snapshot["cases"],device["observations"],strict=True):
        check(item["name"]==arch["name"] and len(item["reference"])==len(item["events"])==2)
        for t,((features,clock),old,observed) in enumerate(zip(encode(item),item["reference"],arch["values"],strict=True)):
            counts["events"]+=1
            x=features[:width]
            budget=x[5]
            check(budget>0)
            logits=w@x
            base=w[:,:,:26]@x[:26]
            selected=choose(logits,budget)
            plain=choose(base,budget)
            direct=1 if features[27] and width==28 else 2 if features[26]and width>=27 else plain
            y=np.array(observed)
            check(y.shape==(121,)and np.isfinite(y).all()and np.isfinite(x).all())
            check(ACTIONS[selected]==old["action"] and selected==direct==y[116]==y[119] and y[117]==plain)
            check(int(np.argmax(y[44:48]))==selected and int(np.argmax(y[88:92]))==plain)
            zero=not any(features[26:])
            check((y[120]==1)==zero)
            if zero:
                check(y[28:72].astype("<f4").tobytes()==y[72:116].astype("<f4").tobytes())
                counts["zero_support"]+=1
            counts["base_changed"]+=int(selected!=plain)
            for tag,v,u in (("reference_inputs",old["features"],x),("reference_readout",old["heads"],logits),
                          ("gpu_inputs",y[:width],x),("gpu_readout",y[28:72],logits.ravel()),
                          ("gpu_base",y[72:116],base.ravel()),("gpu_clock",y[118],clock)):
                largest[tag]=max(largest[tag],float(np.max(np.abs(v-u))))
            if width==28:
                revised=proposed@features
                check(choose(revised,budget)==selected)
                if zero:check(float(np.max(np.abs(revised-base)))<1.e-13)
                counts["narrow_match"]+=1
                for j in (4,8):
                    check(int(np.argmax(revised[j]))==selected)
            if t==1:
                target=item["expected"]
                counts["correct"]+=int(ACTIONS[selected]==target)
                counts["base_correct"]+=int(ACTIONS[plain]==target)
                counts["cases"]+=1
                frame=tuple(tuple(v[k] for k in ("risk","evidence","progress","uncertainty","budget","dt")) for v in item["events"])
                complete_inputs[frame][target]+=1
                prefix_inputs[tuple(frame)+(int(features[26]),)][target]+=1
                rule_inputs[tuple(frame)+(int(features[26]),int(features[27]))][target]+=1
                for n in range(26,width+1):
                    # Group by bit-identical source features. The independently computed
                    # floating reference may vary slightly with elementary functions.
                    windows[n][tuple(old["features"][:n])][target]+=1
    check(max(largest.values())<3.e-5 and max(largest["reference_inputs"],largest["reference_readout"])<2.e-12)
    check(counts["correct"]==device["target_action_matches"] and counts["cases"]==device["cases"])
    check(counts["events"]==device["raw_events"]==device["same_information_rule_matches"])
    check(counts["zero_support"]==device["old_zero_support_exact_events"])
    limits={n:dict(groups=len(g),conflicting=sum(len(h)>1 for h in g.values()),
                   oracle_correct=sum(max(h.values())for h in g.values()))for n,g in windows.items()}
    pair_formula={key:dict(groups=len(table),conflicts=sum(len(row)>1 for row in table.values()),max_correct=sum(max(row.values())for row in table.values()))for key,table in [("signal_pairs",complete_inputs),("plus_stale",prefix_inputs),("plus_both",rule_inputs)]}
    return dict(width=width,identical_raw_pairs=pair_formula,counts=dict(counts),max_abs=dict(largest),oracle_ceiling=limits)
def study(cache,deps,dest):
    d,summary=archive_checks(cache)
    phone=d["P10487"]
    owner=d["P8903"]
    desktop=d["P8895"]
    expected=d["P10487"]["INPUT.json"]
    receipt=d["P10487"]["DEVICE_RESULT.json"]
    check(expected["event_fields"]==["risk","evidence","progress","uncertainty","budget","dt"])
    check(expected["independent_task_denominator"]["semantic_real_world_tasks"]==0)
    check(receipt["passed"] and receipt["absolute_error_budget"]==3.e-5 and not receipt["training"])
    check(not receipt["input_operations"] and not receipt["optimizer_steps"])
    check("ACTIONS = (\"ACT\", \"WAIT\", \"OBSERVE\", \"STOP\")"in content(cache,REFS[-1]).decode())
    weights=[array(phone[k+".npy"][0])for k in ("original-before","original-after","growth-27","growth-28")]
    a,b,c,d=weights
    check([w.shape[-1]for w in weights]==[26,26,27,28])
    for key,w in zip(["before","after"],weights):
        row=owner["MODEL_BINDINGS.json"][key]
        check(sha(w.tobytes())==row["weights_sha256"] and row["source_model_id"]==expected["profiles"][int(key=="after")]["source_model_id"])
        check(sum(array(raw).tobytes()==w.tobytes() for raw in desktop["weights.npy"])==1)
    check(b.tobytes()==c[:,:,:26].tobytes() and c.tobytes()==d[:,:,:27].tobytes())
    check(np.array_equal(c,array(phone["weights_27.npy"][0])) and np.array_equal(d,array(phone["weights_28.npy"][0])))
    nonzero=np.zeros((11,4,2),dtype="<f8")
    nonzero[[4,8],2,0]=2
    nonzero[[4,8],1,1]=4
    check(np.array_equal(nonzero,d[:,:,26:]))
    coefficients,limits=derive(b)
    with tempfile.TemporaryDirectory()as t:
        pin,dll=build(deps,Path(__file__).with_name("append28.hepta"),Path(t))
        check(pin==FROZEN)
        new=native(b,dll)
        check(new[:,:,:26].tobytes()==b.tobytes())
        nonzero[[4,8],2,0]=coefficients[0]/Q
        nonzero[[4,8],1,1]=coefficients[1]/Q
        check(np.array_equal(nonzero,new[:,:,26:]))
    if dest is not None:
        with dest.open("xb")as h:h.write(new.tobytes())
    replay=[eval_profile(s,p,w,new)for s,p,w in zip(expected["profiles"],receipt["profiles"],weights,strict=True)]
    report=owner["RESULT.json"]
    check(report["passed"] and not report["grants_authority"] and not report["live_agentd_adopted"])
    return dict(static=summary,synthetic=replay,reported_owner={k:report[k]for k in ("cold_continued_partitions","raw_event_transitions","negative_control_count","max_integer_error","grants_authority","live_agentd_adopted")},
                physical=dict(derived_gains_q24=coefficients,limits=limits,old_weights_referenced=4,head_count=11,shape=list(new.shape),
                    observed_direction_changes=int(np.count_nonzero(a-b)),new_bytes=new.nbytes,new_sha256=sha(new.tobytes()),
                    real_semantic_tasks=0,local_devices_invoked=0,pins=FROZEN,source=SRC))
def main():
    p=argparse.ArgumentParser()
    for k in ("cache","deps","previous","ledger"):p.add_argument(k,type=Path)
    p.add_argument("--emit",type=Path)
    a=p.parse_args()
    m=roll(parse(a.previous.read_text()),parse(a.ledger.read_text()))
    result=study(a.cache,a.deps,a.emit)
    print(json.dumps(dict(**m,refs=REFS,bytes_new=sum(x[2]for x in REFS[:COUNT]),audit=result),indent=2))
if __name__=="__main__":main()
