"""Read historical hashes and numerical receipts only. No original code is run."""
import argparse,ast,json,sys,tempfile
from hashlib import sha1,sha256
from collections import Counter
from pathlib import Path
from math import isqrt
sys.path.insert(0,str(Path(__file__).resolve().parent))
from four_guard import Q,R,B,sha,check,score,assess,Verifier,build,PIN

TIP="9aa6cccb65760ae3d9260a7a61d0a7549063c3fd"
REFS=[["B10997","3eb9e44e2c6cab06eecc9aed921150f670415a93",2868,"ecb215b9bc98ba966ad6e860d14a3f1ea4d7edfbc775f5ddd8493419294e2e97"],["B11729","4320f52cad72b630200819be7a74baa8f49992d6",1162,"af54f89ea0e16e939c53b20d83818382e725d40535cdf7d3e9bfc63d806501c9"],["B17887","668c40d5e594c219bde666e4a092f1690c200409",1086,"c8c62e0bc7a3edfa8ad39c222224973fb8338d556dd9e3dff682334db10007cb"],["B18033","6777d62d2d6b503e4e6a369c00d488d2ce28add0",3483,"756ab219eb9216fb797b7039ffb3ac2ba4931262b7381e5b582fa07c2b1661cf"],["B20611","765d6dd4c0ecff6627fdc2ec8b8e1d47736ad32c",3366,"5f4228e13534b0745fbc144e0daa2c0284074d08a9ab7cfd02c086d3008d7c5b"],["B2305","0cd84148fcfb6a456eb70921267ad15e727dd2c4",4144,"e5cdc689a8d00fe9eec14f91410630a67a69e242e8a489092dbc2cd7e8c327e8"],["B23650","876bea27db3cf9ed199546dd7b9805a104f82705",9513,"5000ab4e57eadf1c6f0bb5b7cd31d749de2405494540f2b2f2b0efa64a092d1c"],["B24042","89b81b96a25fa4d0bf0cfd5e1e346e94e15d1316",2301,"7d2b2e380d0001567acfe3f022966d85f45d9d516083eb278a359343a1919b93"],["B25771","932ced676c43216ebab35cc0afb7a83615276d61",1180,"0f37781927561548b47f44cd253e5673f8b9d2d393d25ac3cf26c783f1a00b67"],["B27438","9cecfd31c3def023986224b8d69254b4f8c818fe",1354,"596a4f8f0828faf32367964009a69561286b6095e77e45bd6be3eeb7f0d8d5fb"],["B29905","aae85d789bec500d3befaf0b6764674e57ff931b",3081,"9ecd0aa6dbc6532aca29d492139176cc6a687cfd7079bb34638feedb5d58ffd6"],["B3341","12de684c8a2c4af88eea1f8149f5fe7c6e4ff14b",2251,"dd9d431e91bafbfd89fa5c2c481190d7ec139cd027a02ef462cb4ba53194d149"],["B34316","c4573be40da8c5ae6e12d5ad4ff2d0911da396ed",6462,"f05ffc51aff1132d04e574fbc704ccc2dc895ee42c691989b3a0654390bdee27"],["B44743","ffdee7a6e9d599a5fae8d79001197dea56989265",1387,"3c328e19e233f43e8b7634c31527a1a2ef402ce51ddcc7228a42405e76bedbbe"],["B5148","1d4caa8f8fcf0afa974deba375ffc9676484404c",1603,"d0e17bc3a561f95d729fe3a8ef143e19620cde348361364c0c4419a4c9af7991"],["B6576","2567b1ea1db034bf398b5c11c7596e1f6705f9a8",539,"ce44843e02dc3e40680ce3baf07e42a3e5e76c172a2f31d8598f15d6b66257be"],["B7668","2bdbf026f6d3f80ee0a92ec5596fe5a50ac36b6c",6525,"a4ace089338889bd622cc660dd4c112ad53b218efbc6825a56ec0fcec5713da8"],["B918","051c272dbdb0b50bedea36329d4613c1c20a6d4d",3594,"9a35ba5e31c8ea7a857d23840b19a8ad1aa94cc1249a83a4174195f403600cf9"],["R17002","c18ce52a9b0386aa444d24e6177dbf8912b660cf",2256,"b09a8c28151052243132f27e3ec9c236aab759cbae56d03a10f07f26c28efef2"],["R17003","8960a8be9c700bae59efcf1273e689cad600c1df",716,"0c6fea18da1bd052f465b2bdc17683ed71fbfc3e59e66e1b041e2bf22efc429a"],["R17004","19464f7ca50fe356af2b12adf5176fcd457a476e",2337,"ffd88c33b76df9c3fd69ee765d1747badd92ff61cc0eed0ed96216ad90f5d170"],["R17005","cc075a66cb69a9c99b194f6202f4b786cd85ae77",189,"39a85264e70c4782ea313b4ce5209cbf58636f730b439c254c2499133f85ede6"],["R17006","7b46f74c60f75c99feee4f614ab91f2c43f63a5b",588,"8418f16ea47c3b04b97242fa2e872087ae3e17dce94d87bec603f5a7e3f51048"],["R17007","02491815a3151f65fd192dba7edf9cdafc4af1ec",2256,"e44a8f813a6293448561c965e7fb5e6dc41267751a7d57a290385d8143362690"],["R17008","0fb23e11879287547533aabd25c24a5855dac373",4365,"d89f6003f7751d2cacfb73004933e9e319492a5d4d00b1648af00e82c70c2ea9"],["R17009","abbbf2cbb18e01d2d557f87622ecaa9861e43c2b",5345,"ac0119b67c42b11d5121acfa290fecc336d05dbe6d4b3baa8ea587f981705e1a"],["R17010","0f20444be09c2c6167da2da5629e9803bc7f0130",2344,"31093b3d4a9da4256104d0db3a4f0b6809a8c914e3e231e5a71f68004d658cd5"],["R17011","8a5a0de12bbca77160b6d8b9ab15a80be29d27ca",7992,"e18a3a6fb50447729bcff6d7719c196670dde8160c30ab882a42eb5e534e618b"],["R17013","7af205737021a1db43e687d028106214e6390abd",2982,"c65c1d5c7b52fe63c398fefa3cea3a818cf67727b981e291292e7e6185a424a5"],["R17014","ccb63c68da20905cc09190a592a9550372499d11",583,"02e9470d2359531f91a44711efc12d9df8e40fef4645d8124c3fd53bb40e4852"],["R17015","1ecdecb971e5817c9bd445e9e8c5c6f274aa9bc8",3719,"0821143eef69f9775ce0bc6534ee0659712b5efd5311cefa1c4fe327c57e1a01"],["R17016","07dfb0a41dcbe5b23b21a96efa573f2eaaa77e6d",1175,"aa25b51f4c4d89b30a2f1984f869acb057540303040577dcb045a42efe6ae4a7"],["R17017","cc18addae5700c0cf96eae34f51dd61e081993bf",334,"06edc2c4297e339d01b6e291a3e4266fc20621f6a9ecd4a0a136fecd8c256299"],["R17018","b46ef06aa795b4f50edebb54f41fdf475ce99456",3751,"4321290155a77ac9d6c758b01ed0e70b7b56e437f889560b1e71b438604db72d"],["R17019","71ca6203cc0ead9dd0ec9e11c66a3829ebc7231d",380,"c4c9a8c75de57144c662287f2398c874d989f56e22ea2cf688cb8b135ae3af58"],["R17020","d61b2fdf1e4775ed2827d02cb063b5142a428cae",5021,"6393784470364966c0bb44d1e7dc28875ead1aa4778814daf1728eb39aaa69f5"],["R17021","91cd22b706aee224b6e71f94cdc04dfc49e2d7ef",3143,"e8546e3108b3d4036946dacfc248061ab5d57183bda7f4d579fc553ec8d81b7a"],["R17022","a232af7cc6832b4be60b0cd873e81eb3032b222d",5250,"abda842a6a17c478f4ceedc9c3a13686f76187b5e68979c030e5761818bece22"],["R17023","c3027f07159c5df9be5c063feb2a67d143782e30",3446,"8f50e04480a371c24728ecdfa7ca2c0904b6a3319b8bade92fb50a5d8b0c8ca6"],["R17024","448ce41868252ab5ff927ef19bb73084f9760248",5602,"1c41d79ab26f3dff19c41498b7e88e4cd6def7199384b16e29530c6e865af37c"],["R17025","3b187354360df2d71c972ed3ad50b2e1089af556",3050,"3bd677ca86c096594ec5598eb597793148a110d5ac66519ace6afb3878cb67ac"],["R17027","a46c85ca1f6447f627c238de44b619d3849f8972",1902,"9e62cac13f017a41da500443e8b205387146e790e1d4e24952199a8f015947e4"],["R17028","053e103f0c90aba85a8d99cb9abb9630bdc88b5f",2302,"87fe29d86bc725759b99b012b8c3d6413c22c90d7cafd51f51b9ea0ba0295705"],["R17029","853f374d5af5267e3a6f614348d22dd17ad43671",617,"55ad5a6a3b0ebca1bfb5171c1ee68ca4acc532604d4207381bfdcb2d204c5457"],["R17030","3166d18bbeebcb18973c56be459d64316177a2f8",797,"3358a0d8d2eb8d1635e52d49b71d84b2df6c28201cf2cdf1f323b6c046d1ed20"],["R17031","5ccedd433876de9da2560ff81825d0c7c6cc3615",3542,"93bdf239e545705e64725d19eed5dfa744d0bd93e093a0d4311d18d69ab4d6c3"],["R17032","12589aced44a454f3a085e432e7cb199975ed977",10822,"aaecd0032266f3a97971ea005a0476de3410f764397b29c00ad582c04bef6469"],["R17033","abff9aad3eeb3071b2c3b9779fc9f7a682667360",352,"16ddcb0710ef94066edead3521adc3701db978968142bd4a8756cbea35510c09"],["R17034","7aa2364e7115553990b503ccd1377fa3d148dfb1",311,"f299256d855a522a1049f4e385bc2a6365327ba492878de63207578a23049af6"],["R17036","2707a6468b2695e828e94bd4262bafd908e16265",1327,"8cfa04fed896bc4e4b88535a20c9447b82d419c83a2cf0270d33e83c4c07a6f1"],["R17037","8cab10d62d194be91c43f94649203b9e4888e6f6",378,"303af38a577e0dc85cf61b7cfd27c24fd4be5deb686c19c4a0c789c1344f3f74"],["R17038","6a86b8b8cd1e4a1365f1908fe95f16aaae4cc5f1",378,"de02e42fdaa08ed62ba214802af60e1184ff84e621f95b369b0786fa48860045"],["R17039","a868e3b3192583cd8808da58096ca24f1de41d6c",400,"d8ba38757cad7bf9e0e854e33edaa4eb8078e416d7196d6ad57b0dbffe706cb1"],["R17040","2dcae96412825a3fc49eb354521dc7e2147a83c2",8874,"37c7a1d0939550b37393e4cccabe76bff9324a079abde1aecff81fd61770d1f2"],["R17041","3a02f3f0fc532de6f434aafff974669fe3fe069b",675,"506543074476e18505c9da3a4b90c7878e18b871b02bf85abb6226aae051d570"],["R17042","d330f45faa4b05ab7e24ff3e6d04bb2e565fa7b1",2326,"a7615d6e974cb698b46204f06f0ae287df3e97cc7f6b776add76fb60b1bad8ac"],["R17043","346c85dbdde8aec2ea4606474b088fad8d56c9f9",543,"7c832ba70d81f8faa8a208c906b66ee2781ca4d87255719776c48664820f102b"],["R17047","b93e62e8b189f04e9558e890716e8700b71bef66",2147,"019eb729a29080389764f2959d93c772b39c9456987409c48f6d8a6ef9c7f319"],["R17048","d87375d07921b069cac29e96865c861a86ee859c",373,"d549d902b03df4030face142a71e53113dc7821715aff384743a29feac371b7c"],["R17049","12bb2e8adb5ea636891e8eb4abba505680a9b6c4",7960,"6204f1721c2f553df30689ed54acef5646edd7646e9c745720397c2466536aab"],["R17050","01aaac8678e0b878b9b53e2d545c5f9134c6b79f",1316,"e01662c63a7a1bd091bd0ec76ffefa061bd187128f3634cd12bf32053574288e"],["R17052","c0220993fecd6dcb335d3f7388c0df41d9ed7d4a",606,"9411a2e2b46bcecc0f0ac08c04721d24b52dcfd8e636ae30abe24aa455e58887"],["R17053","5b52693d6b0dd4da747551f7aea9ac5be476de44",2139,"e9536fdf0a1bf41fc643978aa2ecbd27426567b0b9c1eace04f8067d7d70f1cf"],["R17054","4cf0b60c9acddeb6042786ebce2a090eab9fda1e",755,"9eb1b62e3086cdc1503d33d256ecc7c05bb83250ccf53ef8ac7efdadc0da5e73"],["R17056","2f071c97fb061a50ce484990935537db1695be84",2890,"ce3c9d0bc53a0582f519ee9c4a5795f0afbb4bf72538a7a6399566b4532e2ca5"],["R17057","e5f3d9b534c6571b49113c431b7cf54569ac5fb2",1596,"a2182b2c26c313f6efc5a03e01b8cdbbd8087a0bf2738cff8cd17b88f9cc253f"],["R17058","1ddec975fd26d369e009acb5c340899e92d26d97",9270,"339edbcec962dfe1946aa28842bd9927d2fec44b6a7a5d2dc5e60d08d2909f60"],["R17059","aed3b46927ba59e11a0882b686a0af407be44847",17368,"6be262f5af08536d7739a83d4b6ebb95e843cbb784232866d45636d7c3a66c0a"],["R17061","e6394cd7fcf80a3b3af5366b3bdfb087f2cf71fb",2884,"99e6576f88d5d2394649dd539bf9d201f3ec6cb591637be6c8950becb4626d1c"],["R17062","b01a3a0768a1a43d36721ab9207fe69c2247ab1f",15933,"eb932dad3dbdd3a232be3ae53a991428df3e3452f8a3304e3492fa18b819c842"],["R17067","9d6df175f0b190d0e9814bacc89dab8b1cce5bbd",3373,"9ed9428b5410bd9420cf9fff0b099ebe50c5141c97233979277e72d96a7077ce"],["R17068","f06b75ce874b7ba3dd6c5dc3e35dffc06acd5fa7",17609,"9b9e772ee1158393c15b9637228dae741c598c94337dc87ad61e4ef691046789"],["R17070","fcb3735916e45b1f934bbb4867bdb389dc39ba98",1836,"1f5b6b6b478533ec5d06b97dae76df11ff9109d0c61d58e86de7cb854c2e7137"],["R17074","21b1cace45bce73cf1dfe73835350c0a3a4d8fe6",1019,"e4eb2632d8a3255e98d390bcfb4fb7d0e1321f5c4de5b2dcddd616a5a0eb7704"],["R17076","f4955b9b6447b39b07b7d6f303b9c2af12d654a6",3653,"369f771c81d89b428856be49f7957908582e3bf552743f0425dcd315c5f1a7a5"],["R17077","ffd811e26ef767d0c065227227eb39383279171f",23580,"94479f613f0f89f36c70d52b6f2708b2ac397b635520bce1cc6344d218ae875a"],["R17078","9f4b93d71c14467f29532e81fb350332e7d2326e",2705,"9deceb7419fad7627f2d899905a3e0baf0a1a39a6bcf20018305612c66f8a2ca"],["R17079","143f4b7dfb4f68599fa1e4d7b01b346cda3a2fb7",9246,"a0ef6236aa19e06586bb87f9b2f40516c1266d0d54899c825faecbba3d838108"],["R17087","9d530bf59d11ffa23c4d448f890ee8ab3f7631fb",1745,"5454cfee1da33ca230fb17a655c683343bdbf2a70c7581b01659e33be897b999"],["R17088","37a32fb0fe1b081ed3991dea9f98f1193739436b",2019,"dea4a3fed3887aa7f1553fde7694a9278bab8b239d0748c3d36d5b45cf7775e1"],["R17089","839a9b6a3338cb7d63be793de54af75512e01169",4389,"285247d827bd9fa7af8fc4e96e4260e1e7fd02007ebaf367e9c9bf630194dc0b"],["host0","a70758bf1cb9b5d5110f250db719fbae5106bc9b",15120,"ccbf8819d76aac9b25da7ace8f7ad87f70e8f5232c7faade1511ca201b17f1b2"],["host1","7aac1688b98f8420b8af22b3b184e65226cf1409",15120,"9eecd02fe230ae8a250fb90dbb022afd4229e8067447b1cfe61c5f9642e442c0"],["host2","5fe8773478e7b09c02507da18d73afc5c322d688",15118,"c607dbdcd963683e523f1c635684fdc15476527e774dff6d7b1ecdd74ec1a813"],["host3","86995f319ec1467173f9b8483b04c7842695114c",12595,"abed3b7b2e47c95e7b2ec524a5c3e542558e22273ac556d706fcf1f05d52e913"],["host4","c775ab2048c750ac007f8e775aabf90a1a5c92db",1888,"849186960faff7253f2f178bb7d684eaa930313b6cd6a3933538211260ccbb42"],["host5","32691b0ccd2df17103b31d3846a364050c7c2fc4",2702,"6cb7b983303cb365ccf8c24beed3e38ca1a2f43435cc36add3d254ac39a0778b"],["host6","a09eb0e547d9ccd4262eef7fab518b7172f0d854",3277,"ad1221ef55d75a93ddef12ba8c35536262bfe7e3ff793a4d4203ef6a7d6c75eb"],["host7","ef5ed8ab85d839623c618530dad1032f6095e4e4",1786,"d23f93b3cc23902d75a841b4ee765e68b665e82c92fb7681dd41ade366dbd216"],["host8","7c1616588fcc4379cb1464ede8546c8225c5d978",6103,"c4ce0b8c39c9bbf59d971004deac7e0951784d4d1667ceb4a6b3a98d05f75830"],["host9","187a37411194dad897c4cf69f76e005eb739ee34",6103,"057542344117f15dc51b5bba8c5e4299e7dc5cb77bf31cceed09c8b68024bb75"],["host10","5e3c855601d3891f3463a30f8a9bd089facaf960",6089,"e271d1fa1a88d9b6974faba4a3c20e278d1481e1e726b327aeaf3d92704b71d7"],["host11","95d99483f352f11524473026166de8ecf9443141",6297,"984eea923837811e020a84245741f67e08aa387f375ec67d4433eda1f5aa1d3d"],["host12","26fdfe91f869242f82f05890f62cb325b1612f28",6201,"53dc2c6e29927e626959125a95a542899fdecc909b6d2d9530b0baf80b5021b4"],["host13","68ddd33da35d83e2117e1f1b3e28895dbda74c44",5239,"d31d7606bceed33359d3040280678999eaf89b71b093cf860d8e632b077482d7"],["host14","6efcddec27b54b3b7916c8a952751037af13f979",18669,"796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c"],["host15","591d126acfd82fd5c86c9a0a90f07911476b2fa1",4681,"3b5205989bd7760f4e9fa42318f84f93c6cd2ec62dd6b0fff14dc9a13d4cd443"],["host16","b395bface3330403fa2c5fdae96e2b26c490abb7",1791,"2516803bca81ee3c27740418f7f560679cdd2c6a844c45f69c43fdf6229a5d49"],["basis82","43ea83ecffba0b745073553e664aaee910437821",620,"5b8e8e50a2093b2309e78739c3627f56b5b47b0e57e2fe1b4e7ec02be4c68854"],["basis95","fcc9a2be8e08866c016a58890941db6343d68c2f",3664,"d2141d7c0ce1df85bed429ae5b58f93df2783b9f75b26392b283ad1a5f80fefa"],["basis97","f90f13691c5d800dc4597fc2a41c4214928d5cff",5399,"e7794973fdce753a41500b21a52c5b206bf0d0dc04a2f4409762d3722a326acc"],["basis98","3d28c0d035fcfc1b21944d93f5585483638cc6db",2870,"0498a113be31cbf5f7580e6d78cac72b53663086a0d507973981135719836d1d"]]
COUNT=81
SIZES=["0.1B","0.5B","1B"]
LABELS="parent s0 s1 s2 s3 s4 half previous fast slow dual direct one_pause cumulative".split()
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
def inputs(root):
    data={}
    count=Counter()
    for i,(id_,oid,n,dig)in enumerate(REFS):
        a=(root/oid).read_bytes()
        check(len(a)==n and sha(a)==dig and sha1(("blob %d\0"%n).encode()+a).hexdigest()==oid,"source "+id_)
        text=a.decode("utf-8","strict")
        obj=(id_.startswith("R") or (id_.startswith("host") and int(id_[4:])<=10))
        if obj:
            data[id_]=parse(text)
            if i<COUNT:count["json"]+=1
        else:
            check(text.strip() and "\x00" not in text)
            data[id_]=text
            if i<COUNT:
                try:
                    tree=ast.parse(text)
                except (ValueError,SyntaxError):count["other_text_fragments"]+=1
                else:
                    count["python_parseable_fragments"]+=1
                    count["function_nodes"]+=sum(isinstance(u,(ast.FunctionDef,ast.AsyncFunctionDef)) for u in ast.walk(tree))
    count["bytes"]=sum(x[2]for x in REFS[:COUNT])
    check(len(set(x[1]for x in REFS))==len(REFS))
    return data,dict(count)
def roll(previous,ordered):
    check(ordered==sorted(set(ordered))and len(ordered)==44762)
    def pair(mask):
        old=[x for k,x in enumerate(ordered)if not (mask>>k&1)]
        rem=[x for k,x in enumerate(ordered)if (mask>>k&1)]
        return dict(covered=len(old),remaining=len(rem),covered_ids_sha256=sha(canonical(old)),
                    remaining_ids_sha256=sha(canonical(rem)),remaining_zero_based_ledger_hex=format(mask,"x"))
    bits=int(previous["remaining_zero_based_ledger_hex"],16)
    check(bits.bit_length()<=len(ordered) and previous["covered"]==41784)
    check(all(previous[k]==v for k,v in pair(bits).items()),"old mask")
    for i,(_,oid,_,_) in enumerate(REFS):
        at=ordered.index(oid)
        check((bits>>at&1)==int(i<COUNT),"duplicate")
        bits&=~(1<<at)
    return dict(prior=previous["covered"],added=COUNT,**pair(bits))

def encode(raw):
    z=[x*(Q//2) if j<4 else Q//2+x*(Q//4)for j,x in enumerate(raw)]
    return z+[isqrt(Q*Q-x*x)for x in z]
def themes(d):
    r=lambda i:d["R170%02d"%i]
    h=lambda i:d["host%d"%i]
    check(all(r(i)["int02_closed"]is False and r(i)["actual_service_run"]is False for i in (18,20,22,24)))
    check(r(79)["status"]=="open" and not r(79)["real_grants"] and not r(32)["real_user_evidence"])
    check(not r(50)["automatic_adoption"] and not r(50)["ordinary_objective"])
    check(not h(4)["passing_sizes"] and not h(5)["automatic_promotion"] and not h(6)["actual_business_feedback"])
    check(r(57)["source"]==sha(h(16).encode()) and r(70)["score_source"]==sha(d["basis82"].encode()))
    check(r(70)["rows"]==r(78)["rows"][:2])
    check(len(r(78)["rows"])==3 and [x["origin"]for x in r(78)["rows"]]==[31,35,39])
    counts=[sum(u["bits"])for u in r(78)["rows"]]
    check(counts==[1,3,3])
    for i,u in enumerate(r(78)["rows"]):
        z=u["input_q24"][:16]
        raw=[x//(Q//2) if j<4 else (x-Q//2)//(Q//4)for j,x in enumerate(z)]
        check(all(x in (-1,0,1)for x in raw) and encode(raw)==u["input_q24"])
        if i:check([int(x>0)for x in reversed(raw[:4])]==r(78)["rows"][i-1]["bits"])
    check("if i in (0,3,131):prev=None" in d["basis97"] and "axis=-1" in h(14))
    check("j in range(63,572,4)" in d["basis98"] and "signs[j-k]" in d["basis98"])
    check("issue(row)" in d["basis95"] and "options=[s for s in range(5) if score(p,s)==reward]"in d["B918"])
    years=[]
    xx=[]
    for site,u in enumerate(r(87)["rows"]):
        raw=[{"+":1,"-":-1,"0":0}[c]for c in u["directions"]]
        check(len(raw)==528)
        features=[]
        targets=[]
        for i in range(128):
            at=15+4*i
            feats=raw[at-15:at+1][::-1]
            labels=raw[at+1:at+5]
            check(len(feats)==16 and len(labels)==4)
            code=encode(feats)
            if i:
                check(sum(x>0 for x in code[:4])==targets[-1])
            features.append(code)
            targets.append(sum(x>0 for x in labels))
            # Changing every outcome in this horizon and later cannot touch its input.
            changed=raw[:at+1]+[1 if v!=1 else -1 for v in raw[at+1:]]
            check(encode(changed[at-15:at+1][::-1])==code)
        check(sha(canonical(features))==u["input_hash"] and sha(canonical(targets))==u["count_hash"])
        years.append(targets)
        xx.append(features)
    check(len(xx)==2)
    def rec(i,size):
        v=r(i)
        return v if i==53 else v[size]
    margins={}
    for k,size in enumerate(SIZES):
        current=h(k)
        history=h(8+k)
        check(current["size"]==size==history["size"] and current["inputs"]==sha(canonical(xx)))
        check(current["calibration_frames"]==3 and current["plan"]==r(87)["plan"]==h(4)["plan"])
        check(set(current["source"].values())=={sha(h(j).encode())for j in range(11,16)})
        check(current["hia"]==r(57)["artifact"] and len(current["weights"])==6)
        bank=history["bank"]
        check(len(bank)==5)
        for i,b in enumerate(bank):
            check(b["successes"]==i and b["patch_sha256"]==r(57)["sizes"][size]["patches"][i])
            check([b["weights_sha256"],b["seven_heads_sha256"]]==current["weights"][i+1])
        total=0
        for t,job,n in [(49,47,2),(58,56,2),(62,61,2),(68,67,2),(77,76,3)]+([(53,None,1)]if not k else []):
            v=rec(t,size)
            if job:check(v["physical"]==r(job)[size]["details"])
            tr=v["trial"]
            values=tr["numerical"]
            events=values["events"]
            check(v["exit"]==tr["actual_exit"]==tr["exit"]==0 and tr["exact_match"]and not v["qualified"])
            check(values["size"]==size and values["numel"]==current["numel"] and values["bytes"]==4*current["numel"])
            check(values["tensors"]==current["tensors"] and len(events)==n)
            check(all(w["used"]==current["tensors"] and w["generation"]==i+1 for i,w in enumerate(events)))
            total+=n
            if t in (58,62,68,77):
                check(values["hia_sha"]==v["physical"]["hia"]==current["hia"])
                check(values["applied"]==v["physical"]["patch"]==bank[1 if t>=68 else 3]["patch_sha256"])
                check(v["physical"]["assembly"]==r(57)["source"])
            if t in (53,58,62):
                e=rec(49,size)["trial"]["numerical"]["events"]
                check([f["response"]for f in events]==[f["response"]for f in e[:n]])
            if t in (62,68,77):
                rows=tr["cold"]["rows"]
                check(len(rows)==n)
                for j,row in enumerate(rows):
                    check(row["response"]==events[j]["response"] and row["allocated_q32"]==row["value_q32"] and row["residual_q32"]==0)
            if t in (68,77):
                series="R17070" if t==68 else "R17078"
                check(v["physical"]["series"]==sha(canonical(d[series])) or v["physical"]["series"]==next(x[3]for x in REFS if x[0]==series))
                check(values["selected"]==counts[0] and len(values["acknowledged"])==n)
                for j,ev in enumerate(events):
                    ack=values["acknowledged"][j]
                    data=history["rows"][j]
                    check(ev["prompt"]==sha(data["prompt"].encode())and ev["response"]==sha(data["record"].encode()))
                    prompt=parse(data["prompt"][5:])
                    check(set(prompt)=={"input_q24","generation","heads","weights","size"} and prompt["size"]==size)
                    check(prompt["input_q24"]==r(78)["rows"][j]["input_q24"])
                    record=parse(data["record"])
                    if j:check(record["before"]==parse(history["rows"][j-1]["record"])["after"])
                    check([record["weights"],record["heads"]]==current["weights"][2 if j==1 else 0])
                    check(record["weights"]==rows[j]["weights"] and ack["event"]==rows[j]["outcome"])
                    p=record["scores_q24"][8]
                    check(ack["s"]==counts[j] and score(p,counts[j])==rows[j]["value_q32"]==ack["value_q32"])
                    check([s for s in range(5)if score(p,s)==ack["value_q32"]]==[counts[j]])
        records=[parse(u["record"])for u in history["rows"]]
        p=[v["scores_q24"][8]for v in records]
        alt=[v["alternate_q24"]for v in records]
        diff=[score(p[j],s)-score(alt[j],s)for j,s in enumerate(counts)]
        check(diff[0]==0 and diff[1]==h(5)["models"][size]["delta_q32"]<0 and diff[2]>0)
        check(p[2]==h(6)["models"][size]["third_restored_q24"] and score(alt[2],counts[2])==h(6)["models"][size]["third_retained_edit_q32"])
        check(rec(77,size)["trial"]["numerical"]["trigger"]["parent_utility_q32"]==score(alt[1],counts[1]))
        margins[size]=dict(recorded_events=total,numel=current["numel"],tensors=current["tensors"],changed_per_option=[x["changed_f32"]for x in bank],
               second_vs_parent_q32=diff[1],third_vs_retained_q32=diff[2],mean_three_vs_parent=diff[1]/(3*R))
    return years,margins

def worst(scores,reference):
    running=peak=0
    for a,b in zip(scores,reference):
        running=max(0,running+b-a)
        peak=max(peak,running)
    return peak
def blocks(a,b):
    return [sum(a[i:i+16])-sum(b[i:i+16])for i in range(0,128,16)]
def panel(rows,targets,known,verifier):
    check(len(rows)==len(targets)==128)
    records=[]
    last=0
    pause=False
    fast=slow=prev=Q//2
    tally=[0]*6
    budgets=[B]*3
    history=[]
    guards=["direct","cumulative","s2"]
    for i,v in enumerate(rows):
        check(len(v)==6 and all(type(p)is int and 0<=p<=Q for p in v))
        best=max(range(6),key=lambda j:tally[j])
        leader=best if tally[best]-tally[0]>B else 0
        routes=[last,0 if pause else last,leader]
        proposals=[last,leader,3]
        out=v+[Q//2,prev,fast,slow,(fast+slow+1)//2]+[v[k]for k in routes]
        current=[]
        for k,a in enumerate(proposals):
            q,j,b,_,rc=verifier([0,a,budgets[k],0,0,*v])
            check(rc==0 and b==budgets[k] and q==v[j] and q!=Q//2,"ambiguous historical receipt")
            current.append([q,j,a,b])
        # No current label or future input is supplied to the native issue function.
        actual=targets[i]
        points=[score(p,actual)for p in out]
        records.append([out,routes,actual,points])
        check(all(len({score(t,s)for s in range(5)})==5 for t in v))
        for k,(q,j,a,b)in enumerate(current):
            ack=score(q,actual)
            q1,j1,end,recovered,rc=verifier([1,a,b,ack,q,*v])
            check(not rc and recovered==actual and (q,j)==(q1,j1))
            check(end==min(B,b+ack-points[0]))
            current[k].extend([end,ack])
            budgets[k]=end
        history.append(current)
        tally=[a+b for a,b in zip(tally,points[:6])]
        prev=actual*(Q//4)
        fast=(fast+prev+1)//2
        slow=(7*slow+prev+4)//8
        pause=points[11]<points[0]
        last=actual+1
    check(sha(canonical(records))==known["selected_trace"],"original trace")
    series={x:[r[3][k]for r in records]for k,x in enumerate(LABELS)}
    check({k:sum(v)for k,v in series.items()}==known["totals_q32"])
    ref=series["parent"]
    cheap=max(LABELS[6:11],key=lambda k:sum(series[k]))
    check(cheap==known["best_cheap"])
    check({k:blocks(series["cumulative"],series[k])for k in ("parent","dual")}==known["block_deltas_q32"])
    def info(a):
        dp=blocks(a,ref)
        dc=blocks(a,series[cheap])
        dd=blocks(a,series["dual"])
        both=sum(min(x,y)>0 for x,y in zip(dp,dd))
        return dict(mean=sum(a)/(128*R),parent_delta=sum(dp)/(128*R),cheap_delta=sum(dc)/(128*R),
              both_wins=both,site_rule=bool(sum(dp)>0 and sum(dc)>0 and both>=6),
              largest_interval_deficit_q32=worst(a,ref),block_delta_parent_q32=dp,block_delta_best_cheap_q32=dc)
    frozen={k:info(series[k])for k in guards}
    check(frozen["cumulative"]["site_rule"]==known["site_pass"])
    edited={}
    for k,g in enumerate(guards):
        scores=[x[k][5]for x in history]
        v=info(scores)
        check(v["largest_interval_deficit_q32"]<=B)
        v["remapped"]=sum(x[k][1]!=x[k][2]for x in history)
        v["routes"]=[sum(x[k][1]==j for x in history)for j in range(6)]
        v["end_budget"]=budgets[k]
        edited[g]=v
    return dict(best_cheap=cheap,parent=sum(ref)/(128*R),cheap=sum(series[cheap])/(128*R),
                historical=frozen,guard=edited,trace_sha256=sha(canonical(history))),records


def scalar_replay(rows,labels,slopes):
    # Deliberately omit all five directly edited readouts from the approximation.
    def roll(vectors):
        tally=[0]*6
        choices=[]
        budgets=[B]*3
        prev=0
        totals=[0]*3
        for i,v in enumerate(vectors):
            leader=max(range(6),key=lambda j:tally[j])
            if tally[leader]-tally[0]<=B:leader=0
            targets=[prev,leader,3]
            issued=[assess([0,a,b,0,0,*v])for a,b in zip(targets,budgets)]
            choices.append([leader,*[x[1]for x in issued]])
            s=labels[i]
            for j,((q,k,b,_,rc),a)in enumerate(zip(issued,targets)):
                check(not rc)
                ack=score(q,s)
                _,_,budgets[j],n,rc=assess([1,a,b,ack,q,*v])
                check(not rc and n==s)
                totals[j]+=ack
            prev=s+1
            tally=[a+score(x,s)for a,x in zip(tally,v)]
        return choices,totals
    approx=[[p]+[(p-Q//2)//2+b for b in slopes]for p,*_ in rows]
    orig,base=roll(rows)
    reduced,trial=roll(approx)
    return dict(max_abs_child_error_q24=max(abs(x-y)for v,w in zip(rows,approx)for x,y in zip(v,w)),
               route_differences=dict(zip(["leader","direct_guard","cumulative_guard","s2_guard"],
                    [sum(x[j]!=y[j]for x,y in zip(orig,reduced))for j in range(4)])),
               guard_mean_deltas=[(a-b)/(R*128)for a,b in zip(trial,base)])

def analysis(data,verifier):
    h=lambda i:data["host%d"%i]
    labels,receipts=themes(data)
    slopes=[]
    for i in range(5):
        # IEEE-754 binary32 intercept is the value of (4+i)/12, rounded first to f32.
        # Convert the exact dyadic value once more to Q24 with ties-to-even.
        import struct
        z=struct.unpack("<f",struct.pack("<f",(4+i)/12))[0]
        slopes.append(round(Q*z))
    report={}
    for k,size in enumerate(SIZES):
        snap=h(k)
        v=snap["all_scores"]
        check(len(v)==256)
        err=[]
        for row in v:
            residuals=[x-b for x,b in zip(row[1:],slopes)]
            check(len(set(residuals))==1,"nonconstant child span")
            err.append(2*residuals[0]-(row[0]-Q//2))
        panel_results=[]
        joined=[]
        for site,targets in enumerate(labels):
            old=h(3)[size]["site"][site]
            result,records=panel(v[128*site:128*(site+1)],targets,old,verifier)
            result['parent_scalar_replay']=scalar_replay(v[128*site:128*(site+1)],targets,slopes)
            panel_results.append(result)
            joined.extend(records)
        check(h(3)[size]["combined"]["selected_trace"]==sha(canonical(joined)))
        check(h(3)[size]["passed"]==all(q["historical"]["cumulative"]["site_rule"]for q in panel_results))
        delta=[abs(q-w)for row,other in zip(v,h(0)["all_scores"])for q,w in zip(row,other)]
        report[size]=dict(receipts=receipts[size],sites=panel_results,
            residual_2x_q24=[min(err),max(err)],mean_abs_2x_q24=sum(map(abs,err))/len(err),
            max_abs_vs_small_q24=max(delta),mean_abs_vs_small_q24=sum(delta)/len(delta),
            equal_vs_small=sum(x==0 for x in delta))
    return dict(tip=TIP,confirmation="post_hoc_archive_replay",new_raw_model_forwards=0,
                same_windows_across_sizes=True,known_outcomes_per_site=128,sites=2,scales=report,
                upstream_scores_checked=10752,intercepts_q24=slopes,guard_cap_q32=B,guard_native=verifier.totals())
def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ["cache","deps","previous","ledger"]:ap.add_argument(k,type=Path)
    a=ap.parse_args()
    data,counts=inputs(a.cache)
    ids=parse(a.ledger.read_text())
    prev=parse(a.previous.read_text())
    updates=roll(prev,ids)
    with tempfile.TemporaryDirectory()as x:
        dll=build(a.deps,Path(x))
        controls=Verifier(dll).controls()
        result=analysis(data,Verifier(dll))
    check(result==analysis(data,Verifier()),"cross-check")
    print(json.dumps(dict(**updates,new_formats=counts,previous_refs=len(REFS)-COUNT,refs=REFS,
                          pins=PIN,controls=controls,audit=result),indent=2))
if __name__=="__main__":main()
