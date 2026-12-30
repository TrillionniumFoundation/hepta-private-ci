"""Streaming identity and length audit of outer Git objects. No archive execution."""
from pathlib import Path
import hashlib,json,argparse,re,collections
SERIES=[["content",8961,8994],["episodes",8996,9085],["training_archive",9086,9105],["transport",9110,9127]]
ROWS=json.loads('''[["P8961",376112,"2f98ba2f8f7dd6c41cd46dead1ddbd7a862f3c413ea4f3142e11e650178540fc"],["P8962",259463,"19f80fd3ebe61f87fa0679710758735366687cba438ad4dbde6d45f6cd8e0a97"],["P8963",399797,"51d473e466c3c31b46cc72ef70a9c93cb9930025b9acab81f5ba7f1cf07151e6"],["P8964",317878,"d9587a33e85c89307be9c901667c1eb74a22a3487ddf0383dea77d0bb4e1f76a"],["P8965",333689,"bafbd4cbe17757872ebfab6814d8a94eb341557c03e4916490feee56434e65a1"],["P8966",343253,"3129a92cdee5a6ba659239a2150c3fc3cd7527ddce6de9cb3cfbde91375c9d1e"],["P8967",283991,"89e0691f5b253a628756854118d82f573874946fd6ec5056d9bb98f7b5e0d2de"],["P8968",288002,"b35c97bac794db32c5d2729d4e0b9eef729491ba54b8e8b0f523f908fc1ad253"],["P8969",302196,"c73f841ef7f40900f3f151b37fc98a636801a80d992095c8075c1c920ce98a20"],["P8970",293691,"f01c8dc669334d3e99c58ada0f0bc7843106d14c80f8b0a522fc506a7ff682fd"],["P8971",310513,"960ea370a52c8fda6ebb023eedf8328a10fd9d971953a6a72edfaf4a86dc8d28"],["P8972",293038,"d1cfb78e36f0755210b338b7404a53b95da6b5abdcaac88abfff5392280b3745"],["P8973",286544,"bc1ca6e2fae19cfc33a24012af4e7d3f6ab860ea9ba804dab7a689c2d9eb630a"],["P8974",286040,"8db382a50e43ca810a5ee63e5e924175029d7c5c7c5158252dd5e01db2486c2f"],["P8975",310012,"7f3759ece29abc943b799b811236bec3ac49adc37fc6c235eb3f3ee01b6200fe"],["P8976",309304,"a8504817ab1c85b676d36498e372c9705fffe92ceed6311d87d0037fc5de449f"],["P8977",234189,"641da87086db368857d31cdf7eecfe1ec764b217678f8ea728feca63ccc43656"],["P8978",216041,"548d999048c4cf3c68117df4746c0b67c35b73b3e0d4283bbdce74806bb9a706"],["P8979",184866,"4fbac634b63319930fd81fc27439f46641bd9467647e9839d08f2dd232a0a331"],["P8980",239396,"a53347aab998f714e65fdb62bd5f19d907abeb61a92d8e50bac0aca1b7720b6f"],["P8981",349400,"67fc00d94b8d95081583a20c45ada6017b4ee878be0ccd80760e66492e433be4"],["P8982",359943,"1bc6119b9d99df9478d1cb95559f6e20b6a95ebe02b8a322aec90d9fda23ab7a"],["P8983",202568,"e5d5f52755445f2b1c60037731f57070b66cae91196a07b2d9fd1fb68ba8c57b"],["P8984",205322,"90b4429ba0044416cd01a6909227639225b5993a04fec3f6624c3ea232c5072b"],["P8985",384061,"4c6ede123ef43ff262305382b39c8e916545db8e7904853ebc793e9f781fa5fa"],["P8986",183445,"d0ce820387225ca8570ec400293529095f727841a8e9cfef08306ecade21d581"],["P8987",219332,"3c0d78d2877dc8abcee9895f98aa8d5b9b1c2d891d98e535a4a62dc4f81d854b"],["P8988",364455,"acbc19cd69ada19876abc1ad8839da50bbe4354e60c6942eb8ca41563a0d4a06"],["P8989",381100,"d66ee95d30cca609c83a2deaff256f4d0948dc9f586b40d05a22790e36852075"],["P8990",386365,"c07fd33f11283297f9841daa695e14c0ac9222a03610742d9924a850cebdeb93"],["P8991",394362,"ff3fc0a91ab1ab43d1dd5af866586122021cf45a3fdaa068718ffead870577c6"],["P8992",351034,"30b6dd296b5740d35f7e62b552048e6a5d3f22bf83af2530d263df2a661a73ba"],["P8993",344479,"6ae42a331be292950273374f1feb6cc6171a5a16f5e2b48c0b700ca7eee9bad3"],["P8994",389384,"701bb50a3dea9a989ce1ca8254062e95e225c60a82188e8aa93da13d2f8f9ae8"],["P8996",81178,"93f3a81d81b7adc415e437012c37b777027d992c2422dd4a18071a9bf4401eb2"],["P8997",221835,"65128b5b96813a1851e6ef7fd35193b7180c92a5bfb0dfa8544508d985c6701d"],["P8998",249109,"c73a1cde42de8058ffbd6cde9ce99a60f4313770ec38be427c1a6d8822ed46e8"],["P8999",237048,"b87d50872f610a96e885e9c92c1a0d0b2a077b31e15026196af5990eb97685aa"],["P9000",285326,"ee36bde2e885e071a08d9a5976b5b02f30f9c46329a90d85dfe5599fb24c4135"],["P9001",284094,"a6b49dd8ff7325ba3a35eba8998a167fb321ef3970f2fe2a8ccf8f056fc7d382"],["P9002",274064,"1cc1a848ae51e0b400c92919f4ba904e6052564b9ab87fc94478791b4bcc4380"],["P9003",333784,"5947d04a2a59bbb14ebd21cdf4ac968fe7f8efecc929d23898a16e592d2f8a36"],["P9004",331076,"690d36fdef1282732f77be5cb00845617f368927be14ca58822f44346b32ecd1"],["P9005",66346,"1f881d2c7fecfea5a36a27d8457b6c0ab20dfabc3969b987b0f1d0098d18e733"],["P9006",376482,"6a001496be94601ba1dc1e96459616f9db82a36dd28261b2802abe9b3082e56e"],["P9007",288928,"d18992866ecf8701a0d2cb39ab2ce587807fcd211926ce9bc63b7f82d7ed8407"],["P9008",303266,"3ab286679417ed54886295035ded30f3d04108f9c30ac121e0ae6b117e603742"],["P9009",319803,"28d80ac1d0dbbcbbded4554b56b1e59f0f4be31e934b5a475d5064d99a37d8ee"],["P9010",272333,"c2b5ba409383f5f6f8c9520bd6e899bbe93011317e60d92e01f3a29a8d909e70"],["P9011",269969,"d333851dc925a870364139e4a9636567a041c70873a2c98daf81d71ec1793001"],["P9012",297404,"f1568e0e1a2c748e91750b6c4ec799be65077f8abea95a23667f9399ce78cbc4"],["P9013",140081,"75fda892ed97054ec43685398a3d55d4b48dcda0bff6c0d001ba2153b0727390"],["P9014",82670,"1289604d615c331cc6647f9aa23c241eae35507b03782890fb089199810b0ec0"],["P9015",152248,"15b7a5918b58ccc2004d548d46ed8ae582b22633c03587bc3901672d280171cf"],["P9016",299699,"3444b9499889dbfe1434eeca319c5cd8e9285ffb58c499d15d046b7548217e46"],["P9017",292778,"388044575294cceb4c0c4294b156f916e9e61d83a18067a929fda836907d0d7a"],["P9018",303374,"b2d9ba07c2b990ffe6bc5999d17ac5412c17e9eb7ba26785474ac36e26756f48"],["P9019",268443,"4702c5390238af69c51a51018c4e6b747d4af3372358577acb94ce66c47cefc2"],["P9020",269394,"013c85d362e74d53f211eb88cb6ba75df1096c72c5e4370af1c0bbe467a066c7"],["P9021",278505,"5059bec87040e680cb3867598e287f6b96ee3090b4949b4dac5f0a5e3bbceee0"],["P9022",381189,"16c2a05f9c5a9f89149a4f0bf5cad1342d5fcd9cafd871e398bb9211bca3f11f"],["P9023",68303,"ddc12859c3ce43c32b95e2c7dc74eee9787d990b1ecb5452f4d7ee9aadcb474a"],["P9024",321731,"bc1bba62a2327d344679e9a124b472d4a31fe6b2fa6e68867af7c8348d885c0d"],["P9025",342821,"7c651e677450717c971cffd102d31489840164526ec7cf93079c9f1ac0495834"],["P9026",298615,"6bcb4c5face506d0d4b54601c779b3a2c229426f30917c2f6f82e1fbb3604d1a"],["P9027",286103,"2396116bba583718e56e83522d4e5bf42033d608a10929be9a6328e02525a0d4"],["P9028",264361,"c37350cd139cd813a6e8f298fcbe6fc53d2e908ffd535f6241a0bb4489aa8064"],["P9029",281504,"a4e7dbaf2a650b9ff30aecdfa6e18137eb70b05f4cd18dce1174233e94b9a6ec"],["P9030",310913,"8ed49cd549362ad4fe26e2ca24b6dd72eec24c836e9e200dcc65ec55ef298070"],["P9031",120625,"0284c5ce78fff750c0bf8079ba57ac97e6b7e122ef3a793b720c447c7bfa371f"],["P9032",85622,"183b3492fff5ff632e911c901f1bc6e6cf151ddf368bee4eb7e585b13fb022e1"],["P9033",150253,"7eff0dca742b7513f979a46b0d839b7cc2db2d0d2523c4377a0e593f2c8ecdf3"],["P9034",252374,"2642fe6391e0258b1147066675ff5266855814f5ac390565ca956e5a49a7df36"],["P9035",291745,"ad05e7ab6e763e66779eed4a6992cc3f87cd536943206f3f6ceb785e8c1b3c5d"],["P9036",288981,"810f2d9ba4c19c59f131d0eb794759d05ccf5d5b9165c99742cb7a78535a9617"],["P9037",287267,"f598e8f2b0d88abfc9b10051f2fcf191d97a691a842103f6a1c74a28845c9df6"],["P9038",266524,"899a15277ebb95e17f103d29adaa809cf58c352aeda6f3f2401c14a1fc9f3951"],["P9039",301933,"dc5ba75c11faa3db949496c2c947c47a165cb70b16c761fd06ba1082f653e056"],["P9040",420467,"a0814953cd9ed6d765302b3b8ca014d6b2ec4efef0718d499cbf78f71384548a"],["P9041",68312,"ffca5882666f50f3b1b55238916b7c552303321c807a2762ebf78b593c6a7a09"],["P9042",351450,"9d561690acdc1ac908d35ed6f891076acd39037f5a3f0b45e19044e19c85f2e9"],["P9043",327807,"13463ddd9d0428b6ae8058e939745019d5c20bcf75699aad8782925291954d99"],["P9044",298774,"58693496da9c1a13fa85e681431f38fae31dd6cb0287e6f78ae81317e1f4b4e1"],["P9045",266813,"f4d6fa986c7fc1c9f3de0549b8cbe8c9856b79b7b8834578a9e6f1afffdd75a9"],["P9046",311973,"db6e9d5a258d155984706db8734fb229aaf843808e5e06078d43bf19d4c491a0"],["P9047",275409,"6ab5e6258f0d68b65de959dd727e90cd04f840f2f53cbadae996f285aa7a5fc2"],["P9048",275787,"5ad8e809888b8ca33c66124db563fbaef90b5d57ceec7286454897e688da44f7"],["P9049",65619,"91d5153bc8dfcb66b838953e6253cf52fb10ab22b3f5dc90ebf6e66b8bc33629"],["P9050",79621,"e4e5d825cb9c71e1456beba5b2b8f279d5604abf65d013f7c35b3611a77dec81"],["P9051",196068,"2b6a192288299f5e579573956f21a9e84a79495473be9d32029fb5ca9e8098a3"],["P9052",329035,"2899c4208f7d08ae04fecbe48b0b9478424353601baa766b52d85715c72759e3"],["P9053",250846,"b28f956acb778f876a66266f65303d7baaabeb75ab38cca096a5c0d07ee55e10"],["P9054",298622,"bc160a32bb0298de6e32a905b8ca2a605a62398543c0a13063d80fc75e125592"],["P9055",264839,"a8a57f5f429cb2ad4c6fdbe74dcbf39f2ea01bb1afda31aa898952855bc31052"],["P9056",264386,"b1d744899d88d6323164fc781fa0de9a892faa9483f08883d3e5797714a53b8c"],["P9057",291521,"ceee600467667c7cbbc201c2cd7a3e3a71c7b94a0227b4229a408a504acc5de9"],["P9058",367837,"67bc33c90b41ed5e7a4233ccb84a0cdb498658ae7a9fc4cdaebc69a03153953b"],["P9059",66653,"20dbaa91d935adbb24dab221f5e696b9711e6322c2d81514766b782497bea729"],["P9060",342347,"cf86e6744b8474b770034f552fccad7ccca23cc152d8c4bad29549dd016c2f92"],["P9061",303386,"d04d7c7e0805fae8960d20c4665dec91456db857582f61ff55ad12e0003b9b15"],["P9062",275559,"c5630bbbc8286354fc1737814a75f5c0fdd50ea051cec342480f0246973455a1"],["P9063",281392,"094cd1da1d3bdcf69aa9908daf914372c7973d524191bdc01904d69898999c0f"],["P9064",323690,"3b897af7aeb0055b5d384e54302fe38bbc642144c183d744722d96a07594fafd"],["P9065",322225,"36dace2da82d08a15e3ef591ff888a899305f3e4d74b1d2833bc07e0db887808"],["P9066",281911,"bac403e4f361dbe7f186020dd5d7274df1c6dcaf1e161088b63206f07fdb0ca1"],["P9067",202157,"48236960208d8edb39dc89ee1fe084c36861880988a27663b84a2c88d22ff9fc"],["P9068",80197,"8a090b9968f268fe55e6af7dafb58e1de3a7e8e31b3bb35ff57619b8a116b4e2"],["P9069",227042,"1f4ecef0696a5f63b84d7757e004fd928b2a1d5e586d073a4b1e9f5af8545c6a"],["P9070",223629,"b0491ee1bce1003ac83eaa8890c27848808c3ceb82101150e8b91d28283dd5dd"],["P9071",286950,"8de3c44a453f719ee9e9334ca03482dff04423822d37771cb755620e1df66ae9"],["P9072",282083,"21b6292dee0a1a245d788d965d8ff8f356a95bee4123406c9395ca06047e9c05"],["P9073",348512,"5dcb483908384a9479c7af997e993064f870963f4e9b2f52960a4b57b54ade5b"],["P9074",269028,"f7bffcb7b30afdbb570eaacac853a4ce4fb4ee2bce78bb5347d1d42414d82b62"],["P9075",257637,"56c8a501ac41ad14047b3b46c148311f563e33402b0fb834ca2ee170eca542df"],["P9076",340971,"5337960b75b4a8e26adb430d1d764f50e1f39114103e984cfbd4493ccdb2bec5"],["P9077",68126,"f3369b5a56235ccc928cb30391fb222b5b53d8b07325daeffffb609244201f6f"],["P9078",392734,"2e3808bee4f9ca539f0fb7243b05be219e3b3fdb55c3a62ff6a7f850278aaf38"],["P9079",303762,"711ae763b5d0b61ad2870d45f221dd9c7b771710a4ef3f4ec6f3b87580f7ad9e"],["P9080",268717,"4c3951359709fd45fe2a7ab625da1de75beded635aed1ded2eff7119daa0e3db"],["P9081",287427,"c9ad6ae56f48845faf2225f2ca24048127ebebd32831b4b1ef93564e6fcf3d44"],["P9082",291448,"2ac6abad83470d8544cefdd47b56fae597b431135929215b44b1dadc934f2ade"],["P9083",309659,"22e6f013b9a9da94b1cda163fcca147a58f6c0a2891ee911a2743754b03640ec"],["P9084",265181,"fa82b6183116c77948e1ae1770a59fff2067100f74c2fcee3311282531cea3ea"],["P9085",68134,"528d212efe487f6b65143d5aef0c0a6790dc720d14f4529c4506487fb880ebce"],["P9086",126686,"67d7770236de8879d1b0bd1985a8f015b90591acfb3a947571f7ff99fbbb3f4a"],["P9087",132368,"d2960fc08b0ff95d5e31f8a96ebf30354d7a6c640fc890cbf285475bdc19d574"],["P9088",138673,"6416bcf69f0fd273038e23d5ea099a0f2e2f9fd2537f911941264b98976db778"],["P9089",129529,"130b93084045e62bd4fb425af768132afc307c86853e17debd55996324b872ca"],["P9090",131130,"fd00cee70cbdbe323b57c27863ca6842c56acb7b8fd566d34b295a58dd090f9b"],["P9091",440424,"336e4bb5221285545623d373639e50fea613320f20862d398de223921dbe749f"],["P9092",445768,"2b3207f841c7750bf50995215ddcba743f8caefac706a491061d03c4c62afe01"],["P9093",456058,"eea6f7dac7d9d55a039a0e44f9e511b72e6456d41a0e70f3e0c085c6ea983af7"],["P9094",438856,"c6decfa31d163b461531f003f7f5c71bb419cd524b0aa0f528008ce496a32a1a"],["P9095",441912,"dc3afaf3723c9b7ec8b0d6fb2e7bf69bbafe6346d1ffe59d814b97f27d8398af"],["P9096",126707,"ce3a626618402195714b07ea54d31827a8f2204dc7fe3586d70e7b09beb03eca"],["P9097",132799,"7afb83a96824e9456c5daa2fef94c57c86d4b43326a202de529b9624a064a233"],["P9098",130033,"cd58a9b098540cec0a2fbf31a88abda820b5135004091365a72245373aed96b3"],["P9099",132895,"8a556811d0aa262a0bdf5a8f11ee7989326f7592afb3d6276a1a4a45d1c0877a"],["P9100",131060,"bc3786428751c9ee745664a0d9317f4211959cae132e5fcfe204d452493d2678"],["P9101",435491,"2156ed0446060bbaaf3e5b96e269c187d14fe37dc20a9764cfbf84086c787ab4"],["P9102",444384,"a555e4a87418a39b3ad22426b902384ac756d5da00ca406c2e3afd4fdcad37c1"],["P9103",442604,"82f120311b3a239de919a6274d17c34e31e6106eb4353b759e23553f10bd8d1f"],["P9104",445949,"4812e5bd62f1de22901b66718631509d609c1ab749fd498caa5a63f82dec7881"],["P9105",439816,"e0d8edba4d28d50e8987b1dfd74c3da8e05c4da86e33b0224258193c6520d91e"],["P9110",317149,"2a304dc34253c3e6b8d20a3ab8fda9e85845b04a59780565370b83969b168fbd"],["P9111",252791,"04d50d95fcfe647ea4f4879e6b35630b86ee3ca89a085743af27f8d54bb661bc"],["P9112",310471,"6a9b26a8b2169ca7f005dd4c211d2f1741adfd6376d5e02a79dc4a878978b0c3"],["P9113",307498,"358db7b0c4ae6c21dc5406505c2f968235da7ecf846914895992e1cd2f312be6"],["P9114",165083,"61e00bd1adf42987d7d5be6d434f6d8bfe391c0e58b455e10ef27b46188cb376"],["P9125",400000,"519e59303137830b259f0bb0f3ca4feb6729cc99450d8d349160a656e29c84f3"],["P9126",400000,"f34db5b544b72726da7efb3d524bc2766d79f35e7d83d8e2c04fc61281bf940c"],["P9127",243501,"7a1514c079003bb20d73ff7e2b0ba601adf8fc267dba2c0e6133128ad13948aa"]]''')
FINGERPRINT='36e949282515e2df1874f720628bb61831f14801e61783790d8a970ceb26ae2e'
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



import io,tarfile,zlib,struct,base64,statistics,math,tempfile,ctypes,sys
ARMS=['grid','ordinary_value','analytic_value','analytic_constant']
ACTIONS=['STOP','SKIP','READ','FIRE']
SEEDS=[81031,81037,81043,81049,81057]
def digest(b):return hashlib.sha256(b).hexdigest()
def gun(data,limit=16<<20):
    z=zlib.decompressobj(31);b=z.decompress(data,limit)
    check(z.eof and not z.unconsumed_tail and not z.unused_data)
    return b
def from_cache(ids,root):
    records={};cr=[];fit=[];members=inflated=0
    for key,n,sha in ROWS:
        k=int(key[1:])
        if k>9105:continue
        wire=(root/ids[key]).read_bytes()
        check(len(wire)==n and digest(wire)==sha)
        data=gun(wire);inflated+=len(data)
        if 9091<=k<=9095 or 9101<=k<=9105:
            f=json.loads(data)['fits'];a=f['analytic'];b=f['ordinary']
            fit.append([k,a['seed'],a['cpu_seconds'],b['cpu_seconds'],a['active_parameters'],b['active_parameters']])
            continue
        with tarfile.open(mode='r:',fileobj=io.BytesIO(data))as tf:
            for i,m in enumerate(tf):
                members+=1
                check(i<10000)
                if not m.isreg():continue
                if k<8996 and m.name.endswith('_RESULT.json'):
                    check(m.size<16384)
                    v=json.loads(tf.extractfile(m).read())
                    cr.append([v['seed'],v['task'],v['condition'],v['kind'],v['stream_metrics']['accuracy'],v['task_utility'],
                               v['net_utility_declared_cpu_price'],v['mean_reads'],v['batch_stream_probability_error']])
                    continue
                parsed=re.fullmatch(r'runs/(test|ood)_seed([0-9]+)_([0-9]+)_(analytic_value|ordinary_value|analytic_constant|grid)/receipt\.json\.gz',m.name)
                if not parsed:continue
                check(0<m.size<50000)
                split,seed,num,arm=parsed.groups()
                name=(split,int(seed),int(num),arm)
                check(name not in records)
                x=json.loads(gun(tf.extractfile(m).read(),262144))
                t=x['evaluation'];s=t['score'];raw=x['raw']
                u=raw['payload']['receipts']
                check(s['label_access_after_terminal']and raw['returncode']==0)
                check(0<len(u)<=24 and len(u)==t['decisions']==len(t['action_sequence'])==len(t['detail']))
                a=[0]*4;reg=err=0.;q=bytearray()
                for e,h,mv in zip(u,t['detail'],t['action_sequence']):
                    control=ACTIONS.index(e['action']);legal=e['legal'];y=e['q'];z=h['fitted_q']
                    check(e['action']==mv and legal[0]and legal[control]and y[0]==0 and len(y)==len(z)==len(legal)==4)
                    valid=[l for l in range(4)if legal[l]]
                    mask=sum(1<<l for l in valid)
                    check(all(math.isfinite(t)for t in y+z))
                    a[control]+=1
                    err=max(err,max(abs(y[l]-z[l])for l in valid))
                    diff=max(z[l]for l in valid)-z[control];reg+=diff
                    check(abs(diff-h['fitted_regret'])<1e-12)
                    q.extend(struct.pack('<BB3d',mask,control,*(y[l]if legal[l]else 0. for l in (1,2,3))))
                check(abs(err-t['max_target_q_error'])<1e-12 and abs(reg-t['regret'])<1e-12)
                check(abs(s['utility']-(s['reward']-s['query_cost']-s['latency_cost']))<1e-12)
                check(all(a[l]==t['counts'][act]for l,act in enumerate(ACTIONS)))
                records[name]=struct.pack('<5dBB',s['utility'],raw['runtime_cpu_seconds'],reg,err,t['native_q_error'],a[2],len(u))+q
    check(len(records)==2560)
    stream=b''.join(records[(split,seed,num,arm)]for split in ('test','ood')for seed in SEEDS for num in range(64)for arm in ARMS)
    return stream,cr,fit,members,inflated

def build(deps,src,work):
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    check(digest(src.read_bytes())=='39d4bba982aa7f92ed83d38bd14b68d0ddb15f2212629e82670e0ab41f255a82')
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=(('check_order24',1<<20),('check_order48',1<<20),('check_order40',1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    files=[]
    for name in ('one.so','two.so'):
        out=work/name
        compiler.compile_program_machine(machine,program=program,output=out,linker='ld')
        files.append(out)
    check(files[0].read_bytes()==files[1].read_bytes())
    info=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
              elf=digest(files[0].read_bytes()),bytes=files[0].stat().st_size,rebuilt_twice=True)
    return info,files[0]

EXPECTED={"core": "7009c2540598dfb4b07b5c4c0b31e5d8fa63d363945709b4d62d3770a4e5bdf0", "object": "6afa9dffbb662b65a661db5e3c402aa68a56fd44833cce40d6e2b93350ec717a", "compiler": "9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991", "elf": "68522dc7497593bc05a95b41b6bf32abe7213b6991df74f8f76af3c7ed692b7a", "bytes": 22072, "rebuilt_twice": True}

def kernel(so):
    check(digest(so.read_bytes())==EXPECTED['elf'])
    lib=ctypes.CDLL(str(so.resolve()))
    fns={24:lib.check_order24,40:lib.check_order40,48:lib.check_order48}
    for f in fns.values():
        f.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
        f.restype=ctypes.c_uint64
    def run(p,u):
        b=struct.pack('<4q',*u)
        ib=ctypes.create_string_buffer(b);ob=ctypes.create_string_buffer(8)
        check(fns[p](ib,32,ob,8)==0 and ib.raw[:-1]==b)
        return struct.unpack('<q',ob.raw)[0]
    return run

def ordered(mask,x):
    i=0
    for j in range(1,4):
        if mask>>j&1 and x[j]>x[i]+1e-12:i=j
    return i
def classify(p,u):
    mask,*raw=u
    if not (1<=mask<=15 and mask&1)or max(map(abs,raw))>4<<p:return 5
    lo,hi={24:(0,2),40:(1,3),48:(281,283)}[p]
    pos=0;q=[0]+raw
    for j in range(1,4):
        if not mask>>j&1:continue
        d=q[j]-q[pos]
        if d>=hi:pos=j
        elif d>=lo:return 4
    return pos

class Test:
    def __init__(self,native):
        self.native=native
        self.h=hashlib.sha256();self.total=0;self.impossible=collections.Counter();self.seen=collections.Counter()
    def probe(self,p,u):
        answer=classify(p,u)
        if self.native:check(self.native(p,u)==answer)
        self.h.update(struct.pack('<B4qB',p,*u,answer));self.total+=1
        return answer
    def action(self,mask,x,target,domain):
        check(1<=mask<=15 and mask&1 and x[0]==0 and max(map(abs,x))<=4 and ordered(mask,x)==target)
        ans=[]
        c=self.seen;c[domain+'_decisions']+=1
        for p in (24,40,48):
            q=[round(v*(1<<p))for v in x]
            value=self.probe(p,[mask]+q[1:]);ans.append(value)
            check(value in (target,4))
            c[domain+'_defer_'+str(p)]+=int(value==4)
            c[domain+'_naive_miss_'+str(p)]+=int(ordered(mask,[v/(1<<p)for v in q])!=target)
        c[domain+'_promoted_resolved']+=int(ans[0]==4 and ans[1]!=4)
        c[domain+'_all_abstained']+=int(ans==[4,4,4])
        c[domain+'_accepted_errors']+=int(any(v not in (4,target)for v in ans))
        if domain=='historic'and ans[0]==4:
            for p in range(41):
                scale=1<<p
                q=[round(v*scale)for v in x]
                hi=max(q[k]for k in range(4)if mask>>k&1)
                tied=[k for k in range(1,4)if mask>>k&1 and q[k]==hi]
                if len(tied)<2:continue
                a,b=tied[:2]
                y=list(x);y[a]=(q[a]-.375)/scale;y[b]=(q[b]+.375)/scale
                check([round(v*scale)for v in y]==q and max(map(abs,y))<=4)
                if ordered(mask,y)!=target:self.impossible[p]+=1
    def stress(self):
        for p in (24,40,48):
            vals=range(-2,4)if p==24 else range(-1,5)if p==40 else range(279,285)
            for mask in range(1,16,2):
                for d in vals:
                    for step in (-1,0,1):
                        for base in (0.,.25,1.5,3.75):
                            for j in (1,2,3):
                                x=[0.,base,base,base]
                                w=base+d/(1<<p)
                                x[j]=math.nextafter(w,math.inf if step>0 else -math.inf)if step else w
                                self.action(mask,x,ordered(mask,x),'stress')
            for u in ([0,0,0,0],[17,0,0,0],[2,0,0,0],[1,(4<<p)+1,0,0],[3,-(4<<p)-1,0,0],[-1,0,0,0]):
                check(self.probe(p,u)==5)
        eps=1e-12
        chain=(0.,.75*eps,1.5*eps,0.)
        check(ordered(7,chain)==2 and next(j for j,v in enumerate(chain[:3])if v+eps>=max(chain))==1)
        self.action(7,chain,2,'chain')
        for val in (eps,math.nextafter(eps,math.inf)):
            self.action(3,[0.,val,0.,0.],int(val>eps),'straddle')
        check(self.seen['straddle_all_abstained']==2)
        check(all(self.impossible[n]>0 for n in range(40))and not self.impossible[40])
        return dict(self.seen,calls=self.total,trace_sha256=self.h.hexdigest(),constructed_alias_witnesses_0_to_40=[self.impossible[n]for n in range(41)])


mean=statistics.mean
def band(vals):
    check(len(vals)==5)
    mu=mean(vals);half=3.960786482770174*statistics.stdev(vals)/math.sqrt(5)
    return [mu,mu-half,mu+half]

def controller(stream,fit,trial):
    cost={seed:a-b for k,seed,a,b,n,m in fit if k>=9101 and n==m==1718}
    check(set(cost)==set(SEEDS))
    offset=0
    def get(fmt):
        nonlocal offset
        row=struct.unpack_from(fmt,stream,offset)
        offset+=struct.calcsize(fmt)
        return row
    out={}
    for split in ('test','ood'):
        records={};allrows=collections.defaultdict(list)
        for s in SEEDS:
            for i in range(64):
                cols={}
                for arm in ARMS:
                    u,cpu,reg,err,native,reads,n=get('<5dBB')
                    check(0<n<=24)
                    act=[]
                    for _ in range(n):
                        mask,target,skip,read,fire=get('<BB3d')
                        trial.action(mask,(0.,skip,read,fire),target,'historic')
                        act.append(target)
                    check(act.count(2)==reads)
                    row=dict(utility=u,cpu=cpu,regret=reg,target_error=err,native_error=native,
                        reads=reads,decisions=n,actions=act)
                    allrows[arm].append(row);cols[arm]=row
                records[(s,i)]=cols
        groups={}
        for arm,rows in allrows.items():
            check(len(rows)==320)
            groups[arm]=dict(mean_utility=mean(r['utility']for r in rows),mean_cpu=mean(r['cpu']for r in rows),
                mean_reads=mean(r['reads']for r in rows),max_target_error=max(r['target_error']for r in rows),
                max_native_error=max(r['native_error']for r in rows),
                regret_per_decision=sum(r['regret']for r in rows)/sum(r['decisions']for r in rows),
                total_decisions=sum(r['decisions']for r in rows))
        pairs={}
        for other in ('analytic_constant','ordinary_value','grid'):
            changes=gains=losses=0;deltas=[];priced=[];regret=[]
            for s in SEEDS:
                d=[];p=[];q=[]
                for i in range(64):
                    r=records[(s,i)];x,y=r['analytic_value'],r[other]
                    diff=x['utility']-y['utility']
                    changes+=int(x['actions']!=y['actions']);gains+=int(diff>1e-12);losses+=int(diff< -1e-12)
                    d.append(diff);p.append(diff-.01*(x['cpu']-y['cpu']+cost[s]/1000))
                    q.append(x['regret']-y['regret'])
                deltas.append(mean(d));priced.append(mean(p));regret.append(mean(q))
            pairs[other]=dict(trajectory_changes=changes,gain=gains,loss=losses,utility=band(deltas),
                visited_regret=band(regret),priced=band(priced)if other=='ordinary_value'else None)
        out[split]=dict(groups=groups,analytic_minus=pairs)
    check(offset==len(stream))
    return out

def content(cr):
    check(len(cr)==150 and len({tuple(v[:4])for v in cr})==150)
    table=collections.defaultdict(dict)
    for seed,task,cond,arm,acc,u,net,reads,err in cr:
        check(len(task)<28 and len(cond)<15 and 0<=acc<=1 and math.isfinite(u+net+reads+err))
        table[(task,cond,arm)][seed]=(acc,u,net,reads,err)
    out={};contrasts=allwins=positive=0
    for (task,cond,arm),cells in sorted(table.items()):
        check(len(cells)==5)
        z=dict(accuracy=mean(v[0]for v in cells.values()),utility=mean(v[1]for v in cells.values()),
            net=mean(v[2]for v in cells.values()),reads=mean(v[3]for v in cells.values()),
            batch_peak=max(v[4]for v in cells.values()))
        if arm!='analytic_dual':
            a=table[(task,cond,'analytic_dual')]
            check(set(a)==set(cells))
            delta=[a[k][2]-cells[k][2]for k in cells]
            z['dual_minus_net']=mean(delta)
            z['dual_better_fit_count']=sum(v>0 for v in delta)
            contrasts+=1;allwins+=int(min(delta)>0);positive+=int(mean(delta)>0)
        out.setdefault(task+'_'+cond,{})[arm]=z
    check(len(out)==6 and contrasts==24)
    return dict(per_condition=out,comparisons=contrasts,positive_mean=positive,all_five_better=allwins)

STREAM='70a8f62ab620bac5b43b0aa0dba0e8cb15635c924bb2ce0a1323401fc0e308a1'
def measurements(b,cr,fit,native):
    check(len(b)==500562 and digest(b)==STREAM)
    trials=Test(native)
    x=controller(b,fit,trials)
    c=content(cr)
    return dict(controller=x,content=c,decisions=trials.stress(),wire_sha256=STREAM)
def compact(cr,fit):
    def stable(row):
        return [float(x)if type(x)in (int,float)else x for x in row]
    return json.dumps([list(map(stable,sorted(cr))),list(map(stable,sorted(fit)))],separators=(',',':')).encode()
def main():
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--receipt',action='store_true')
    p.add_argument('--compiler',type=Path)
    p.add_argument('--source',type=Path,default=Path(__file__).with_name('ordered_action.hepta'))
    a=p.parse_args();mapping=json.loads(a.index.read_text());ids={k:mapping[k]for k,_,_ in ROWS}
    out=replay(ids,a.cache,a.receipt)
    if a.receipt:
        f=a.cache/'ordered_action_input.json'
        check(not f.is_symlink()and f.stat().st_size<750000)
        z=json.loads(f.read_text());b=base64.b64decode(z['wire'],validate=True)
        cr=z['cr'];fit=z['fit']
    else:
        b,cr,fit,members,inflated=from_cache(ids,a.cache)
        check(members==46560 and inflated==124394346)
    check(digest(compact(cr,fit))=='e9ee1f3a10400d8f658d97c72d4810b5507a068edc5df8138019939cd842a5b5')
    if a.compiler:
        with tempfile.TemporaryDirectory(prefix='ordered_',dir=a.source.parent)as tmp:
            info,so=build(a.compiler,a.source,Path(tmp));check(info==EXPECTED)
            out.update(measurements(b,cr,fit,kernel(so)));out['build']=info
    else:out.update(measurements(b,cr,fit,None))
    out.update(outer_tar_members=46560,expanded_bytes_selected_streams=124394346,derived_table_sha256=digest(compact(cr,fit)))
    print(json.dumps(out,sort_keys=True,indent=1))
if __name__=='__main__':main()
