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

REFS=[["P10224","c2904517b1f9fbdb7a742d1d2042109a703cf1ac",393216,"83ada659e6ec94b61d1a3a24b605597ccfc7224ac1e089016473ef5d9a683b03"],["P10225","244a9b9bdf5e1f2eea78541aee5cbb2fd5f9a5fa",393216,"b70cd36d9f731391920c1ae383670c4610749e48b4f14632a9d25064efbc7c68"],["P10226","c22a3842ee43717827832731ed353a243772e5f2",393216,"ba7bee7ab259b6fad355928b37a1cd8a6a0f4c325a6f8450f73afa33114fa454"],["P10227","7314d003c2a4bf2330006b1664dd8423a836b8fa",393216,"06e9dc9422cc7d7f2a87f91ed88660fc6a746c279a4760935d015b2d922f07aa"],["P10228","547026faca6e8f5da3fad5f5f09a280ac188395a",393216,"a5a3bd1ff8f94c104095e0a70f9082a4a7e20d8ab0e234f4b0e920a61e466e2f"],["P10229","234601be41007432228f6bb48640fbbfe35257a8",393216,"4a0e23b4e01413b40cc129a592eb71365b9e42da7111a8789aa0408ef66b5381"],["P10230","1c1b0e1715e1a176accb4016bf68bed4b6c46fbd",393216,"65015db773a060bdf6e770727f444a6338ff7854f15974f7fe0232961fca14ec"],["P10231","0a49dbf557a13e578748cd4a0a842febe488d0d3",393216,"c8880801d1fda727d0fbbfdc9f7e61a4371a14242254cb37d8b4f346ccdf988d"],["P10232","cdf52db2672214c741e5862600dc4b647dde092c",393216,"f40c398cbebc7329df98a43302a3cc74e51cb4f3897f20ff7367746f755ee4f6"],["P10233","2d091acd0ba10dbdd01753195e272ae13d4433de",393216,"2ba6b734f8d6c772837202f65df9a5154d65d4efe896a64b0a5226dc6a2c610a"],["P10234","67010a4005059320198fe43e5bcc1ffa1aa7a489",393216,"50465a33f5aacf03ab7290f1e1f1d3f045e99b4752018303259cd53afa6487c1"],["P10235","cebbd2997a21ca3243b20f857a583e8c7bb96f2b",393216,"806c9feb90ee316cada14843cee0c8ae776f239bca61301ec25880a00723eeb3"],["P10236","95ea0bae85158902602e282aa6d1fe4489b4b5be",393216,"282377e1756840bb309cb3c5cc4dc586d162840cb1a1ec0aec927cc7bc92f3d4"],["P10237","0e73b59fdb9c012bfdf86b093c32523ef404ee87",393216,"1adcd720f9c1f86b8c9ba9843f2f7b50d7918aa5b36a42b4552976ae33c07ea7"],["P10238","ab30a1ad31c6a442019abfa751173327013a7cbd",393216,"3e0ea3e72241842c607dc0732ea30c4037a255b305dadde279eddbedbf8018a0"],["P10239","24959334181270aec45c8d630882f53d3a59edcf",393216,"f6da4cf9210ed4233056f490258b1995327c462738a57de8968eff14664de33f"],["P10240","c72fa702697421747f106bd6f69775645f921b06",393216,"f7eda12c0e9fbaaef2c47efe7e3a3222c2d9f2ea10932093bdf98cdffcfc517b"],["P10241","6605ecaf5e5651f1dce3598f89caf118821276d0",289908,"2deaf8f16a08a1d1a2be0d8cedc93d2a5112087a5de9b02ccb937f7be0a7bd16"],["P10242","e189c9812c98d6563951e56462633ccef1be1593",393216,"ffb150d307ea5bdb1fe27887cc5e550583aa6ce19519ddfb55e454c9f022f00a"],["P10243","e0c53f3c5e2c0c92a82bddb7e3d6d03e81f43c5f",393216,"5fa6784ac80ae539e76eed3eefd1e63d23b864942fcce167a12254fb5d4fac06"],["P10244","99a1e9ef7f27365a9fcaf6413f2e638220384db0",393216,"26d9c97dd86c974bf14ca536e174017fab7f045bd1bdcc1bf4adf93b5b57be34"],["P10245","bd8cabf78ba732d366ad3f70aa8f2287becfa1fe",393216,"6cfb36108e527ea2e3b3ed75c2c5ef9c44ca30ab66eb715d91a5a59bede6ee03"],["P10246","b448185868147a6521d6678cf308f0f0dec131b7",393216,"b27395d9d0119f11c564a2f4d0e1ce8236e14de58d87c15c53bd5892e213386a"],["P10247","3e0980c49fd445031111761096a14aa981c93c7b",393216,"68a4adf8e4c0c18942ae2b1930ee984c1dbcb1bed492e37880b260e2e8ce30ae"],["P10248","5f676593c43bf19e165a4da4f6bc2dc5f248bd4d",393216,"ff5ec838ef939e9a3ccf69c086ca1a08f9c81926976f86deea29cf6c9ac1a68e"],["P10249","ac9d3f8036480337d2a2af8e886f325ddb16863c",393216,"c568e0b0efd9dc5566ad344037cb370333593202ac17e264ad7b4b1b7e275b07"],["P10250","52fa1825aae9e79d291e1e3a590604e74c6199c1",393216,"b937d84a01aee19539bfa3c38f4a8b82b162a4439176ba81fd5e805ac88fd39c"],["P10251","2386bba9ff90e5307e69379df09172f5f1faaaf6",393216,"d38ddde990cfed7978c012c892c6350910fd393470789e4ad32baeb3e8498370"],["P10252","5fc1a862b0f9b1b15f9a9c67efaa409e027fc1a1",393216,"007689ebe33b5fd1ac27871178dbc200f0ddc03d64bf74fea855dd99d34a23d6"],["P10253","fbe506c23fe866bba183ed4629c6d8e3cfed9c6e",393216,"5f46217aed367c4ad6dc8966dfb3887fc0b130eb3de019df908b9559a328b81b"],["P10254","47bd736f3defb8f1477e550bcf21df5044ef0e48",393216,"04a2c5e506645cdf2054ef9c320f9afb4230fe73ddd886e33f17013254e96a0f"],["P10255","25deebb6b6ab27a076af570bec8d4fa58e30254c",393216,"6330ea1f6732178eb2ec7bd002d9f8549a12295ba85b7b0a7f6911eb98f7b6a7"],["P10256","dc4b65d6a9cfcec2ad2d2016b79eeb04b00b5df8",393216,"7f2c580d5019c3de9b57df6174d80974d7b7a0e18903ef53ce0617b408f248d5"],["P10257","0ef50bc27d6d95304f1d92c1b9d8aa05c318d833",10624,"d2e2662e113519164227f76a29876a3a654d9bc915e2acdbea4bc72fdecb2eca"],["P8218","28285525d6ac377ab4135a3dc983774d6543fd3d",1048576,"03630d58f41e75ea2c87c1d15242d3a05914b5f93424f981ec2f7235fea26c3e"],["P8219","4f3fd5da15c9d9d145594f2de2d05c9d14b08739",1048576,"eca69092416f4d8f2c9678cca00ec8c41c3fcc8de5035ef3b8941233e9962aaa"],["P8220","926049c9c53dd733a504e7b69bd64100f11da217",1048576,"8d1747ed68cdbeb72240e6127c96e2df1e9c23c8c0c1ca1b8992be33fe553928"],["P8221","30defc14b4192de525f55c77b6d4436a24f6be9e",1048576,"1c22ebaa738b2f3f88d98c37d5a30580d153fe292db040e89294e82dc38345a5"],["P8222","556d61e857ff8f9c176e7b2a6a5a17d29ae1fa77",1048576,"0efeffcfc1e20c8d9016b3ca37a0a058fddfb1eea2562d6a325521f52018f5b6"],["P8223","3a219f88d6784a9604bb4edda4eb8673fb6e44eb",1048576,"517f58db90ec66b8c1d9198bc7984c5b5bca7e557f04e3bd5fea3976880ef7df"],["P8224","a60793e6aef543b55e581ae41be297f9c32e97f1",1048576,"535b41a7516d89f69bafc3a87354efd3caf36b5c0ee4b8473e5f54e8c31c0f47"],["P8225","495bc3535c909481faeb3282ab4defeecad36f43",1048576,"ed232d793bd65686242850779ac2353429dd6305b7b176bb53586b0e58fdd237"],["P8226","acd436dc9b0617ea954a7c85af73ab32cab580db",1048576,"6fcfb8a142c9e44a1ce23377af01faeee0f64c35e1dbcffd37f96d4286e1e436"],["P8227","cb0e07be5a2d0f0bbc5f429b525117c4acd983e7",1048576,"a498494e65d69513639a3123bcf91735d96ec848a38602ec3d8277c36f017b14"],["P8228","5f192ffcdedb1bcf6dadcc2f9309072e00cc654c",1048576,"400451908841fca13fff9520d57ebdb5e4513d2905e530bae6b890a4faa45622"],["P8229","efe9923a6dccb8ec04ecbae50294e537e9528d46",1048576,"afd76c1346dc6f8b971f10a76978f91b57819f694a80eb83885c71ce0ad42e54"],["P8230","41ef9de90bd27a2efe400d3b2a176b8d2413235d",1048576,"c2df3e7cd79a9abe90e75114b7b6fef3435a748911b43c56d8c5e2fb1d8d1f75"],["P8231","36dc10c6924843e742de94254c1066e0e38ab1b1",1048576,"e032ab6f5266ccd25be5f25e66e1a0bbbb1531e38432ae5f6e1d2b311925d2b1"],["P8232","c3414dcf9033a874153701e0a991d4541428205f",1048576,"c7114e3721605484a853863b8d14a84418d6ae84589e36ab32d0078ba7cf3609"],["P8233","532bd49b695b092fc2233706454acc3fa20bc476",1048576,"ca7f3244b6cb83f097402ea7a99904e20477fce1b29790aa91c767c7548b1e79"],["P8234","2e3da4fc61dfbe23332b2a61d7e0919a1307fbd5",1048576,"fb12b448b68d9d819b29a7a9ae0ce737b803d4f572216a36498f19404803f9eb"],["P8235","6b79d72572dd46e923cc73c0847785f7bde0e3ba",1026048,"9b9ea6a0f4ba5cbb1b127692b09cf1e0b89e0eb3a933560fefe0ba8e4a887b33"],["R12492","7fc828c7b07871f9b3d11cf9693334ca302a6588",5891,"004451dfe256a4344fb2fa9c895354f935c76d74e0220fb7f77138b835193fbd"],["R12493","8736a03a2e4e29363fb04e10eccc42a46131251e",5892,"fe2f584f88f10fafec8dbea20a1d91124434927902d4958ed59ac5278f819e42"],["R12494","162f04fec885c4fdfffa7eb79179b8eb91145fe9",2236,"d8bd4863636aca5a6ae75308adc5c3960636bdb986dcf39b1249f1d0a5deb297"],["R12500","14322a87362da55f627eedffd18d60c3abc3e75b",1912,"8d345d3098b2f0ad5db0641529ed7697c943232856209224eb2d496691f40d1f"],["R12501","c02bed858f7f0acfa35d5de1b0889bba9c5b648e",1914,"65bda3c1e964bfb90dc23ae46f6e540f64b0230e4d9ad56b0739706d8d2140f8"],["R12502","bf564bad6473d30eb6bf6d146d2a68a7f4f68d35",1914,"8031ca3ed46dc3d5b72689f2f2fe9447bfd182dcd4b71b0fc196f67cf62cc95a"],["R12503","d9e1f61fa9911a9fd630b4eae85ee59d9b31a1d9",1903,"55058438a39097163761b368814eced509f879c9b4b0ca3f7d63412d3ad3c7b3"],["R12508","6921505b43afe8a699dbc2aa9a471c0f3268ec40",890,"77a73b28c0a9ba2da3485123fc72fb6ba3709afe9e2bd08bc5f8da351a5caf23"],["R12509","c59b76afc62c03f21efb9ba4007d152dca4af5d7",66,"b6182c201fe86dad410a398054ba57d17391c0485e3c4302d3e5a99ca2e6e079"],["R12526","c17ea6cb8be019ba000874153dc85c348899e833",1911,"e4ae83954351ba2e7d64695d331ad4ad207a8504ef542a80a2333a74131bfa9d"],["R12527","f76669af9fdf0a5c9ebe3995f5494993c8690dab",1912,"b3e11f684a6650bd4bc543136683d3ca396cca8624f8ea1775d38b7f3703a3a4"],["R12528","8be2840f1178780afea17c6baa861dff33302a8c",1914,"55dabc5c0889223fe5049f2c2b49639e4d57dc2a177343814a31b27384bdab37"],["R12529","0171048513dc4b5e35536e4a52446cb5b8a629f6",1914,"a7f9fdca8cb821f875839b59de3cbc75bc87336197e290b0fd028787b91e3134"],["R12530","f6dc48cbe29a47d15f364d741c023902c3e04153",1904,"37f204f0fd8d028e1378252bc1c3e1006810602adeebf6484bb3d6581937e140"],["R12567","fe32163fdc7915dec160b79be777a070f1a9efcd",206292,"37f7678c127dde7bbc75f98e8dc6627b4969ba9667638b4b3f9b0a7060502dff"],["R12568","8789b6f67cb2943bb074d74887b0718023c7bd6a",863,"9f22c5b8501bf154b8a99f6f8d94e5d9e9932755fd7e65f72529e1b3b998c4f5"],["R12569","2fa55a3340850941467b84c1d87123859a015643",114,"98b98979711debd48096c90daa9153580d8ab7446262951b999052cd4b5fa126"],["R12570","5a9ca36b2e9cf56dbfeb6febdc50c35c6f005e0c",672,"8a70e6ecfa1b9c29304966eeefdfa3ecfb3b6b6b01a5457200430ac695ff17a8"],["R12571","1a50813ee74d9ecc6a5e5409853338e8d24e1a0c",675,"a24e53945ce54533a7f9c8ea7e9d3dd6fadee772bd10eec4a9d46a1cab768fb5"],["R12572","395c3af9b16eaf1b24289fb5493847305c474fbd",969,"1a9be5c46c459baa85bf0391160efd99ac1f3551aa1e233d25e9cd053b6f4961"],["R12573","3a115dcb480af7f60e21a749a446fc25e10f8f4e",2739,"13a942d85932eab3b7e6252477b96b4dcd6be220f09e96c6c1399671b1ed37cf"],["R12574","f55ade6b99fcceeaf5cdcf588e2f6a4380153330",1903,"3ae29cdb06d1ca421c95deb70fd315f1ac38fd515b5c09b8666403c06be58ebc"],["R12584","853ec7c0e65a2a987f6594329698f24072d1cd44",675,"861350e17ce1465fec29529cd1e291586e26902994a68e63b9f7c3623b037e85"],["R12585","2fe6bd87defa8be662a4190c1447d7bf157bb9d7",114,"813a9d586cf13a797b7dfdc30d9a64bb75f24e504191a5bf160a761c4a3bd2e9"],["R12586","60aa39520ee2d9d6e0a42e478590f4c9bd0e2a6c",675,"7c2a6173bd42a26e54a3e1490c0136508d20fd623ad4513cc8a83d5139feb895"],["R12587","6550d703ab8ffc470f691a98ea979e018cf4f107",675,"3b12d8f8721472a1ef734fc8a3a951b580890f12e6a33bfa68a44a024289a97a"],["R12596","dd7ec9cb3f87f18bd0a7074aa052a53f53a98fb9",1905,"9c262fa1600baa0a0e6b0978ba880d05be0103b357b9fefaf1366d23c4fa6a50"],["R12597","234793d77ba6f28a211e33b36d064f0718c58666",1899,"5e7c27a9fd65540c805e2890dcaee27c4a73ef37fbe9816072d316960054784c"],["R12598","c50904ca09829c5941fb12079863bf1654c7d370",1905,"9f16d74ed32d9eb3f31f05a4e9f67b2aa4036b3052ff189a8d966f0d4e68e9a8"],["R12599","c1b3fed1b96c843ba795704a6fb66175812ca427",1939,"38128351f0f50efa2516289e5aabd29a66776bee86ad331f7866e8f3059dc70d"],["R12600","a702bb0cade90f844a842a2d4471a4f13220d010",874,"67e1c9fefdefe146ba7a1a40bb76f27620d749d3c300f88f4da8d14d6d22b1ea"],["R12601","1fbc2002d52598eedcdd2eb2182c34bcdc87c4e9",116,"dd19c4be065933f9353e175ca6d737c69deb01be32df99ba1405b5d36d72c68a"],["R12602","1db5bb2817afacd58050782e8de91ae1d253c4a2",672,"ee68bba75b5e68e95469541114ff9750cc26f6266779f36b8ff446097040c44e"],["R12603","cd9a477550c9a97330c14a9a32d71ab21acff662",675,"97c53d3a2199a46f725df2f41e71053b8406bb9b834d84ff52a88844d80c30df"],["R12604","a902fc88281bf75fcbafec0b783035d0797e6af8",672,"54dbd3c6eff31f7e2e8105d6e852b4972f2e1218342af27abf1c3ec6e067ef3a"],["R12605","12a2a4aadccafa1032ca6ea2d4e286e72ab2916e",676,"57df629e89b823784b9e78baf09dd2af5d3b2d619470b809a08e82a1051ee003"],["R12606","bb486c465190653dcc35af480d23147ccdce76ee",977,"5edaa56616bbbf86613d307b81be62f36e433b94640bd4acb5103bdf27c7410a"],["R12607","8e9329f783dd299ee49ec0c761740a9d1a5f7444",1903,"1d140455294d0279ad41537a45eca84e78fd9d1a7848f0f243e9caec7e5a0921"],["R12611","ee426e2551d3d15842a962d8976c5f17d4cbf48c",2995,"946bf372cb8a3ed7def2c237cadf4f8a206bc37b1c4a4275627ec8bcb74a2550"],["R12612","054f81a72a387718983ffeff778248cd0520a162",858,"fcaa5d512415a947f6cc2269c9c37dde8f2516ac010b6f87302e43904264f6fa"],["R12613","0200d5a49e44eb6caf73b797c36c5e6a994d232b",863,"58ccea0fedc9bc97120d6c85593860f6d42a3cd71bb0dbdc87600773c6d7403c"],["R12614","76a18742d039f73c8b247e8a25f465269953a1b5",672,"6546fb5c8909c803154ffc091da28e091f7e029ac5008dc62755b71bd3ba8dfc"],["R12615","4a865e92d55f817a7e50a0592877e192ee09ce37",675,"a73907aceb98ef00f4a746f6ce33e9f229567ddb963226afd3256f9c5a62c96b"],["R12616","f49bcdac580fc6d9bc460a7a25cae084cee85c57",969,"42b9709ba12376d1412ed0f3dcc9d85935d06cad31107177c22a4ad4a939d733"],["R12617","ff54657f49f2de97c3d3d25b40ece814aa8a4f77",675,"e20b8c71824c62be89204cbcfe98a1780d57f6c3f54152b3d6fc75db06aa60f7"],["R12618","27f173a4c781cb2194ad83e2657375f137581e0c",2739,"402a708c493e8c4d58bacc7d8f37e9789642a869c6d2525a37ab979a40bab9c6"],["R12619","c4431815896021b48c7e52dd6e07c0aed96b5646",2736,"e9d190b3e745545a1ef02873569c6d42b8c42c0f633d49f2eb433fa3508a0a87"],["R12620","a318d47f73814cd5c6d3074d05c85236383bce3b",1903,"7339432697c3ed7c93619bd8ac577477cbe2a05306fb0e29370c24468b97e262"],["R12621","6523e9b41a547f372d7c966dcdb379069277c602",1897,"4659e7f867043c88bf0b3bbca46a41240e2de9da6a89376a2647fb4515598469"],["R12632","bd7a035df337a393f794f9bb080d091f6e7b04e6",675,"10b6f2ae418ef4784b4713a76a24a874b608744fa3a2bce597481579cfd025a2"],["R12633","5b5aad98e9ab2c5165520f36cd86603e3ae8fa2e",675,"a54142c5e8e8822e048ee038e1e952991fbc26bda03c189b195c945b1144079e"],["R12634","cb70be2c07a6e8e1853acb56488eddd0fbe45b0d",675,"d2055d6074d7cb4968e39fbaa348a01cbe84bdafa3e827aa6516ce14c6ad150c"],["R12643","dae70d907d0c59254d95042bda6c82987ede70ff",1905,"2785f66bfa1278d8ececa8e295fef2197e1f0f54a27b334196d9d3f09040e1eb"],["R12644","51d9e81afab88284dd498bb5c36c7825cef6b8c7",1899,"45ba8c167f6f98ea6b9066f07614ab0e88aea182cdf5d5910f80c1a915db6739"],["R12645","bbb3c1619ab72ceec49525f7a3d6b10ec36e9bc3",1905,"e1b1444f75d5f21a9f859446bde9ac7ea5e1cd4c8718d402dca8ff3485f496ce"],["R12646","0bcebe1e0d3e00913e763d1675b76b32f9c43686",1963,"9ab8164122714fd7316c9633a8e69ba37ce7876d7ec701e56b58199aded5998b"],["R12647","10c386f85e0ea4fda15176ddf04d189dbe1d3939",874,"9b9d2841a6d47288288259025b68d073fbf78794238845ad8d31d22cefc47e43"],["R12648","8579107389dd4f4c54fc2a598eae1e197e4a6236",672,"2a7320d017f09e19d9952f0df76b0757b3acbd581352f6141b60911ea6de8acd"],["R12649","405ebbbc34f1b0424088680bfb3d796db35b74c7",675,"73eb0ace10e579b72eb573d9268988484855265e68e28c2d3035bf60a09c37b3"],["R12650","7912c909555ce104ece2209523dc2c61716a5e45",672,"d54beb5347cc9372a842f2fa0ca9cc620158db8047a733b59010dfdd3df1c554"],["R12651","318729930a0f8fda7fc8bb812c3415bc9faa0853",676,"001102597b35fae39565cca01a3fe16ba92f40ce7fae5c75dfdfd209cc731cd5"],["R12652","8fce27bc04260660a2af4defd5a82f39fa482d5e",977,"80be24c4bd71510e94869914fc9d153f4c9e09bf3c893b7d7e7505d9b8e05222"],["R12653","c5ef233c95480f9003defd5ac7b2f598295a4381",1902,"9c15d9af586f476efc75f4e8587496361082c146f41ae67132f56ca256eec5a2"],["R12656","b84c06f9f342f6c9378ac9e09ef55c4721b5814f",3109,"002bf8651f518efeadf48dfc1d038eb012cb4666ed17fe008056146d3d1d37fb"],["R12657","731dbf7b4836c138bbf1fbf728f62049f49078e8",900,"47d45cce448780a7541d15d40a7d1aab3b71ea1f381017b0fd336cbf7143e011"],["R12658","9f4573de178d95bc1b03c1da11c9f4b542d47f33",905,"cb78318e0db201e0eff38cd3863bd869f761b04012a1c93ce8abdcbbba25afa5"],["R12659","8b9bf4712d213513ad0eecef8ffbbbf15d8dc1d8",714,"1938e73e4c76d6ebce0d904972c91138c7e14e6f486346e4671af88bac355fb9"],["R12660","15805e76a570c0dc3ca6abb739833eebff9afd87",717,"4a15f74efca1e52d02b24af326f48421a44e7292ded4640855b95815e0d47266"],["R12661","218bcd89c482284256fb31756b943d9b1f9ae318",1011,"3467402600e342ade4029a09a8eea9e7154576f8dc3a92e3e28dba5b0717553a"],["R12662","15362fa45309b5ad894e1d4103209f39c3400a68",717,"00f00f56bd802f3c2b36eb5923a7871b3cb82737ba8116c191c959dbc8070e36"],["R12663","36687bd91ffc12f9b5115a461cd6169f96e04d06",2795,"9f85b7a3397f436aca79b7cb853b7ee806d0c105fe054ccc60cb8a7d3accc907"],["R12664","a1328f17fe9f5a9f384188952e396c0f42cf7d1b",2793,"7a84a15e6372eda498d4a54f6735cd09b074dfdf38512a3670cc36917074a429"],["R12665","9086d6b024564a7863f383bc9534a5f27089c281",1926,"9e485c9ec372d8848c6d4db935081e1f1153e9fbe4132454a6c09c0e4cdc8a42"],["R12666","c35bfed6bf0730e8378bd05d7cc65b7d6e709596",1921,"7e566c843cfe8d656e62aba151489f9914f1d4aeff5c9861d528424301573caf"],["R12668","62c34d845b4b256e72a49e03017a46842e41f19f",3093,"6df1be663bd9ba0cd5924010624f1057642bdc8cc3d64d742de6862be79e7496"],["R12669","8c3a218c054e8bfc2bb1e126ea34815614fe486a",899,"d91983979dc06bd31e2345117705a18d867b3ef00781f930620b5271cfbb79ab"],["R12670","7999830f4eff0d4417538e61ff1a7c71a1287ac5",894,"fe204d78cf77ca56be9fd22df24f9354033544808c7cbdde435487807925da33"],["R12671","fc15ca7aee8ab8fcc1d60450ce21761ffb5648a8",708,"bc659e30034fdcd7fd7559783a00dd722cf3ca8e6fc61b3660f944d5a86f3caa"],["R12672","6e86a09a81c5313f404fcfa48b906ba8ecd6944a",711,"947fd951d7487c8d9d7e33faffd61b1fe56bf04c07c1586072a1f7a3e3fae6cc"],["R12673","0c410b5b693e12ba004a00f8ff5735a4188753ee",1005,"822ca52b810858c783c0e70f0a03834bca142a6fc68d68f562a195416abfe910"],["R12674","eadcbed7f746516b6f182f30875a8f546678460e",711,"37b3abb8ecd2c8ffcc654616e595622a810965bdb47c33408c6c7051bbbe9af2"],["R12675","5b5997dc1183c4a305d3f9da0fa0756e1f9583f3",2788,"f3385c0fd3196a81fa0b03ae277b86ae4167be23bd08899f421be5b1c3b11a3e"],["R12676","a82536c9faf52d6472b6b087a16ef9382dc44559",2785,"3d30aaf3c453a27ffb1e622ecb6b45cb05eb2514484da40df9c1317292f846fa"],["R12677","405ecf74971ed383fb1cbc4d177af9f1d686e46c",1923,"3d2bf021016aa9e1b7e44188a2a44e707dc0e170e2d22a88d2d44f3696d595b7"],["R12678","e4ee6f1a43e557baedccdfc359ca4e555c5aa8f0",1917,"6c3e0c4039d074ffc337253d17789213eebcde16c26a6fb464731dbc2eeee64f"],["R12689","e91c2da2e3b15c0d2643ac67ceecafbbc25b19d2",681,"1355fb0157c216a4b252075ad4bb9da88f0ee28d5329e9571749a00d518ae15e"],["R12690","d970720d3e0bab1fc4ac5701a581b33afadffa82",681,"a612e6cf3aac76dbd3f4e3b9915c771cb2cd5a9de88df5cd6b559555bff08f11"],["R12691","eb6dbc5c5350eace045adaf5ed03e3c7666da107",681,"3432498e65cdf221ebe1e6ff263895f6f77515d6624d2b1890f4e4c6b8d4cca2"],["R12700","4d3efbe23d242e2a265349a3b5ba6c7d98f0815c",1905,"6fd05fc0c86915a65bce58265a8d0d28ae3b3161285d97cf9cc34e09d838d0ae"],["R12701","371ffc88bc7aaa68ee069b04e892f6513ebb55d1",1899,"1bd840fbb69525a66b88cc66c989dd7a5d383e4e6c31fa6c35997e6e33271f60"],["R12702","2fac3ed35a1568ec1ea0a42f538225b123e7f0ec",1905,"a21df813d032effdc48dd5fb9f00c1b54938301057db8cacb6e6020a5156898b"],["R12703","214db07defc4c258025b881c8779ad57e6ba8864",1972,"23baa3d93fa4e9c9b5aaa77deee2e55cbd2c909b7b4ea20f45f927d9b0a9fada"],["R12704","e92bc653152b44f44092aeba92ae822138f9ca52",880,"1d5e6cd6691444ffde7ec29ee0bfab6232c6a37a57b7fdf0b153c96066bef31c"],["R12705","8afe51e111ec1eb4b197d1e025e29136cdbdaf11",678,"37b7d7df30b03f5d92a9d94e8ee78b59dc9e3a7c91e619061c8a37b2697a48a4"],["R12706","396149f2c422ca7f1b6b05998c687fb8ebbaf25e",681,"0b2f1d56c1a84465e35b0694fc3e176825543cd01706e4e1d5080b1033eee405"],["R12707","3623833736795f5d1086fcc4bb90431657a5529b",678,"4809d6e08f688cd0fc4f274e6138aeaafd117950341e589f6acb775b53f66c1d"],["R12708","7eff4cb0767ea7d5cc8ddd52dbd8c52d31e0b7c8",682,"542abd0ddc0e6531ce3ee8104785473009313d7f0085f53f007b92a44d82db22"],["R12709","a90488e64b0bf2bf63c76e87707c456e5788ae55",983,"11e42cc60302543e63a76ed9b80c512c5b27db5ba50efe1b5cbbdc4d7ba28c78"],["R12710","d716f579a34aad73108a7ec6218a6ad1d256ab65",1903,"d4b1f82f19ca2a6ab6765982e140875af583c6e8bda0262791062bad9720ac95"],["x21p0","066dd9453ef551e87bf58ce53689208927fad76f",3977,"6e3efbb952506f85f1f7896ce9bf73e15d9e49718904b8e64ad5e94de981ffa7"],["x22a2","835932df3b8db867ed2ae9bc5e3b811e8c241eae",7456,"c2353dd16440b50bb70aef8102219bc458adff864d9e23c1e0957274e16e6f8b"],["x22a3","c0b9441f7bbda03b82524e299b76dc0ded64dc1d",4650,"b2237b4f50643088e6d822dc4cfe30f4ad5eabadf8447160ca122ba6526a829b"],["x22a4","4d8a349fb6a2683072c0eef0d37b10d29df78616",3359,"48e6d9dffba085d22e9ed7e10ea60cc2be67239753ef50193c2758b796595af5"],["x22a5","5915e9630fa100ac011bc2c543a241de2370ea74",18705,"fd4843d6b5b2821df33392b745428ea4709cc26d0683b7e127ec15f68d21f402"],["x22a6","1f35c0d9e8b6dbf62dac5b337732135fbd641dc1",4081,"b9676a7eeded75a36ca5423d51749274555252c2dceda87fad10e5ab94999fba"],["x22b0","a8d6c3a5b1dbbea42f8f10ec1e656577f73ad314",8746,"21c3028a0367e781308199afbb6c97c5354d07011c4d53a14c9e709751c54d66"],["x22b1","412273bb28531fa8571bf9910afeb8d54ad8164a",9554,"d54b34be54ca85a015e99a268d4e33a356cbfe9206952df3cf96a0a7c3ca3caf"],["x22b2","e9c7156a7849b2cbb300c0a93df78ab080358fc9",30539,"69b7235666f7aeb43bf032c278c2ef09b53c68dfe00b0ef3fd13a80d07d8f196"],["x22b3","12affb668e568cd2512cad2dfe8005e272e0a578",187115,"2a5745b989b76f31eb98040705667fa02a42b72f9bcd7d4404448fd55cf2aff9"],["x22b4","e726dbb7f466262c837878e7048d44df4f2b145b",307,"2354dc7893e7535aeaccf01f596cea8a61619d4c813a2513c381885da8cdb559"],["x22b5","166978476d97d5175bf790c706a32023ee8a0611",1630,"22acae132a6cc3a2bc6f5582c1fc7cb2b73ffb4f74c37453480fe0c1600f0399"],["x22b6","0fde53bcdf5da1b05568da74d5f11e1a1236752d",24707,"1e26b84a751bec3b1f12d84a9e6297e3fce79a53dd0996bd66c0af1a723ed909"],["x22b7","17481a1fa87c997568b1ff8846eacf477967716f",2500,"c13fcde943c9e61750adb974545f55c25260be734b84359f4586352a6620b670"],["x22b8","98bed4ed9464323ec9c20e202cb63e03bd486b12",495,"07c555cdd40f9e1542380b1edbbeab2e4aca1dd21f67cdfcedc09bf4eb9517cc"],["x22c0","bcdff90e981e716229017c342ee8fd986cd4502e",4351,"be96fe24d65c2e8e3227ca8ad4af4e1fea13be356f8308ee6c4225059327698b"],["x22c1","25d9575230413768f0c18d900b9b844c1b18f8fb",2845,"6c18d83c1af13259c8b95d48c5e20cbe610096ad050c644a98f457114d5ed1f6"],["x22c2","1042bd331d6877d9551249cb932ead5392236d8c",190397,"9ba147cd0db3737833907ce3e6b35c28ecdf157b4cb1513acb305e87d3233520"],["x22c3","dff86022ba37824cc73ceffb6a1647aa195a368e",12474,"c7f9e3443c9403cc0603c9bae32434323d59fcc89c4166fd7f62c547192580e1"],["x22c4","7e4ce617d40cd206a1fbe938119671e80e3aa383",3175,"4e05b2ba2fe4b5443bc7aa73c259894d0f47b505527a052515dec0eb6a8f4f7a"],["x22c5","46e6e83eca3bc7865cb6ead2f8511ba4ea000dae",3688,"18c4459318c8b3fd16948a0511c54bd455ecfc58a18fe837418643273e4f436f"],["x22c6","e187c513d2e1d0fee717ccf9040bf7968b948109",328738,"45fdc943c0484c36313199c6ab67c2f5e2c10ce02ef63eae52605ec1daa9620e"]]
COUNT=151
GROUPS=[["P8218","P8219","P8220","P8221","P8222","P8223","P8224","P8225","P8226","P8227","P8228","P8229","P8230","P8231","P8232","P8233","P8234","P8235"],["P10242","P10243","P10244","P10245","P10246","P10247","P10248","P10249","P10250","P10251","P10252","P10253","P10254","P10255","P10256","P10257"],["P10224","P10225","P10226","P10227","P10228","P10229","P10230","P10231","P10232","P10233","P10234","P10235","P10236","P10237","P10238","P10239","P10240","P10241"]]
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
    check(bits.bit_length()<=len(ordered) and previous["covered"]==41993)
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

import ctypes,sys,tempfile
def build(deps,src,work,name,source):
    check(sha(src.read_bytes())==source)
    sys.path.insert(0,str(deps.resolve()))
    from hepta import hia_agent_assembly as assembler
    from hepta import hia_program_native as compiler
    program=assembler.assemble_program(src.read_text('ascii'))
    machine=compiler.emit_program_machine(program,foreign_buffer_exports=((name,1<<20),))
    check(machine.implementation_sha256=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991')
    dll=work/(name+'.so')
    second=work/(name+'_second.so')
    for path in (dll,second):
        compiler.compile_program_machine(machine,program=program,output=path,linker='ld')
    check(dll.read_bytes()==second.read_bytes())
    frozen=dict(core=program.sha256,object=machine.sha256,compiler=machine.implementation_sha256,
                elf=sha(dll.read_bytes()),bytes=dll.stat().st_size,rebuilt_twice=True)
    return frozen,dll

SRC='059a09b2adb6374bf946dcff207529252a90a890b845bcb7e27b953f0f00d2a2'
FROZEN={"core":"4993b70b51149357ffce28dc0a21948e1bd1a53cdc2676f83f4c80d02794f0cc","object":"8a7df5e1071b7ab96abb1d5ad4e8d2f69915af82a62f9fbfe0ee811d2095bc71","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"69f7e0f7334807c9c22db7ae148fb864fba4fb24337dc2a062c827257e17e961","bytes":26008,"rebuilt_twice":True}
Q=1<<40
SHIFT=4*Q

def vector(t,shape,dtype):
    f=io.BytesIO(t)
    check(np.lib.format.read_magic(f)==(1,0))
    n,fortran,d=np.lib.format.read_array_header_1_0(f,max_header_size=512)
    check(n==shape and d.str==dtype and len(t)-f.tell()==math.prod(shape)*d.itemsize)
    a=np.frombuffer(f.read(),dtype=d).reshape(shape,order='F' if fortran else 'C')
    check(np.isfinite(a).all())
    return a.astype(np.float64,copy=False)

def reference(y):
    if min(y)<0 or max(y)>8*Q:return 1,None
    b=sorted(y,reverse=True)
    if b[0]-b[1]<2 or b[-1]>SHIFT-(1<<23):return 2,None
    # Delete all nonpositive coordinates of the current projection, then repeat.
    c=b
    while True:
        k=len(c)
        t=sum(c)-Q
        s=[i for i in c if i*k>t]
        if len(s)==k:break
        c=s
    result=tuple(max(0,i*k-t) for i in y)
    check(sum(result)==k*Q)
    return 0,(*result,k*Q)

def native(dll):
    fn=ctypes.CDLL(str(dll.resolve())).simplex10
    fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
    fn.restype=ctypes.c_uint64
    stats=Counter()
    def apply(y,n=80,m=88):
        raw=struct.pack("<10Q",*y)+bytes(8)
        src=ctypes.create_string_buffer(raw,len(raw))
        init=b"\x7e"*96
        out=ctypes.create_string_buffer(init,len(init))
        rc=fn(src,n,out,m)
        expected,v=(1,None) if (n,m)!=(80,88) else reference(y)
        check(src.raw==raw and rc==expected and out.raw[-8:]==init[-8:])
        if v is None:check(out.raw==init)
        else:check(struct.unpack("<11Q",out.raw[:88])==v)
        stats[str(rc)]+=1
        return v
    base=[SHIFT+Q,SHIFT-(1<<23)]+[SHIFT]*8
    for i,j in [(72,88),(80,80),(88,88),(80,96)]:
        apply(base,i,j)
    for d in (-1,0,1):
        for t in ((1<<23)-1,1<<23,(1<<23)+1):
            for gap in (0,1,2,3,Q):
                y=[SHIFT+gap,SHIFT,SHIFT-t]+[SHIFT-(Q//2)+d]*7
                apply(y)
    for j in range(10):
        for edge in (0,1,SHIFT,8*Q-1,8*Q,8*Q+1,2**64-1):
            t=base.copy()
            t[j]=edge
            apply(t)
    import random
    rng=random.Random(819)
    for _ in range(1024):
        apply([rng.randrange(8*Q+1)for _ in range(10)])
    before=dict(stats)
    stats.clear()
    return apply,stats,before

def project(rows,apply,correct):
    check(rows.shape[1]==10 and np.max(np.abs(rows))<=4)
    q=np.rint(rows*Q).astype(np.int64)+SHIFT
    native_rows=[apply(tuple(map(int,v)))for v in q]
    active=np.array([s is not None for s in native_rows])
    y=rows.copy()
    selected=np.array([s for s in native_rows if s is not None],dtype=np.float64)
    check(len(selected)>0)
    y[active]=selected[:,:10]/selected[:,10,None]
    check((y[active]>=0).all()and np.max(np.abs(y[active].sum(1)-1))<1e-14)
    check(np.array_equal(rows.argmax(1),y.argmax(1)))
    # For each example, range of all-label squared losses. Endpoints remain
    # valid for every probability distribution, and do not query class labels.
    a=rows-y
    shift=((rows+y)*a).sum(1)
    lower=shift-2*a.max(1)
    upper=shift-2*a.min(1)
    check(np.all(lower[active]>0)and np.all(lower[~active]==0))
    # The upstream Brier uses softmax(5 x), never the raw unbounded score.
    # For comparison keep that baseline on bypassed rows. Fix the reported
    # top-1 count, but use no class identities. The resulting interval is
    # sharp among assignments respecting that count separately in this block.
    soft=np.exp((rows-rows.max(1)[:,None])*5)
    soft/=soft.sum(1)[:,None]
    z=y.copy()
    z[~active]=soft[~active]
    change=((soft+z)*(soft-z)).sum(1)[:,None]-2*(soft-z)
    idx=np.arange(len(rows)),rows.argmax(1)
    yes=change[idx].copy()
    change[idx]=np.inf
    wrong_min=change.min(1)
    change[idx]=-np.inf
    wrong_max=change.max(1)
    soft_lower=float((wrong_min.sum()+np.sort(yes-wrong_min)[:correct].sum())/len(rows))
    soft_upper=float((wrong_max.sum()+np.sort(yes-wrong_max)[::-1][:correct].sum())/len(rows))
    check(soft_lower<=soft_upper+1e-12)
    return dict(soft_min=soft_lower,soft_max=soft_upper,rows=len(rows),outside=int(((rows<0)|(rows>1)).any(1).sum()),replaced=int(active.sum()),
                unmodified=int((~active).sum()),top1_changes=0,
                min_strict_improvement=float(lower[active].min()),
                mean_min=float(lower.mean()),mean_max=float(upper.mean()),
                mean_squared_change=float((a*a).sum(1).mean()),active_coordinates=Counter(map(str,np.count_nonzero(y[active],axis=1))))
MSRC='4ea3c4c2aad46e06578a94fba4a44d8410815e65551408fd2acf628ac82d35a9'
MFROZEN={"core":"472dcee9e8a08a957c23dff213a5e9783ce6edd26d9c28af9cf10ee80a9b3dbd","object":"d006500a5ddf53eec35a7545942fe8b22178cb2ea760313b541dd0d07572adf8","compiler":"9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991","elf":"4e619d19c29592cb76f3227cf8c2baf8521f8e87328015ab8c1522e0953012f8","bytes":26000,"rebuilt_twice":True}

def mean_native(dll):
    fn=ctypes.CDLL(str(dll.resolve())).mean3
    fn.argtypes=[ctypes.c_void_p,ctypes.c_uint64,ctypes.c_void_p,ctypes.c_uint64]
    fn.restype=ctypes.c_uint64
    stats=Counter()
    def issue(values,n=248,m=88):
        raw=struct.pack("<31Q",*values)+bytes(8)
        src=ctypes.create_string_buffer(raw,len(raw))
        init=b"\x7f"*96
        out=ctypes.create_string_buffer(init,len(init))
        rc=fn(src,n,out,m)
        check(src.raw==raw and out.raw[-8:]==init[-8:])
        d=values[0]
        expected=(n,m)==(248,88) and d in (Q,3*Q) and all(sum(values[i:i+10])==d for i in (1,11,21))
        check(rc==int(not expected))
        stats[str(rc)]+=1
        if not expected:
            check(out.raw==init)
            return None
        z=struct.unpack("<11Q",out.raw[:88])
        check(z[:10]==tuple(values[i]+values[10+i]+values[20+i]for i in range(1,11))and z[10]==3*d==sum(z[:10]))
        return z[:10]
    for d in (Q,3*Q):
        v=[d]+([d]+[0]*9)*3
        issue(v)
        for i in range(31):
            for r in (2**64-1,v[i]+1):
                x=v.copy()
                x[i]=r
                issue(x)
        for n,m in ((240,88),(256,88),(248,80),(248,96)):issue(v,n,m)
    before=dict(stats)
    stats.clear()
    def batch(a,d):
        check(a.shape[0]==3 and a.shape[-1]==10 and (a>=0).all() and (a.sum(2)==d).all())
        x=a.transpose(1,0,2).reshape(-1,30).tolist()
        return np.asarray([issue([d,*v])for v in x],dtype=np.int64)
    return batch,stats,before

def normalize(v):
    # Round the supplied binary64 probabilities, enforcing the exact integer sum.
    ideal=Q*v
    y=np.floor(ideal).astype(np.int64)
    remainders=Q-y.sum(1)
    check(((0<=remainders)&(remainders<=10)).all())
    order=np.argsort(-(ideal-y),kind='stable')
    y[np.arange(len(y))[:,None],order]+=(np.arange(10)[None,:]<remainders[:,None])
    check((y>=0).all() and (y.sum(1)==Q).all() and np.abs(y/Q-v).max()<=1/Q)
    return y

def fixed_mixture(inputs,brier,actual,den):
    p=np.mean(inputs,axis=0)
    dispersion=float(((inputs-p)**2).sum(2).mean())
    published=float(np.mean(brier))
    q=actual/den
    error=float(np.max(np.abs(p-q)))
    check(error<=2/Q and np.max(np.abs(p.sum(1)-1))<1e-12)
    result=published-dispersion
    check(result>=-1e-12)
    return dict(member_count=len(inputs),windows=len(p),published_member_mean=published,
                published_best_member=min(brier),variance=dispersion,derived_mixture=result,
                best_member_less_mixture=min(brier)-result,
                max_coordinate_error=error,quantized_difference_bound=9/Q,
                quantized_argmax_changes=int((p.argmax(1)!=q.argmax(1)).sum()))

def mixture(logs,batch,d):
    check(b"from verify import diagnostic"in d['x22c5'] and b"reference.npz"in d['x22c4'])
    output={}
    first={}
    for (arm,group),entries in logs.items():
        p,h=zip(*entries,strict=True)
        arr=np.stack(p)
        check(len(arr)==3)
        num=batch(np.stack([normalize(v)for v in p]),Q)
        first[arm,group]=num
        output.setdefault(arm,{})[group]=fixed_mixture(arr,h,num,3*Q)
    # Equal weights across the three original edits and the three seeds.
    # Include the gradient upstreams as comparisons only.
    for budget in (3,15,45):
        arms=[f'{name}_{budget}'for name in ('direct','bp','lora')]
        for group in (['new','old','reserve']if budget==45 else ['new','old']):
            merged=batch(np.stack([first[a,group]for a in arms]),3*Q)
            entries=[v for a in arms for v in logs[a,group]]
            p,h=zip(*entries,strict=True)
            output.setdefault('all_'+str(budget),{})[group]=fixed_mixture(np.stack(p),h,merged,9*Q)
    return output

def recover(d):
    output=[]
    specs=[]
    refs={r[0]:r for r in REFS}
    for g,key in zip(GROUPS,['x21p0','x22a6','x22a5'],strict=True):
        meta=parse(d[key])
        for label,m in zip(g,meta['parts'],strict=True):
            check(len(d[label])==m.get('size',m.get('bytes')) and sha(d[label])==m['sha256'])
            if 'git_blob'in m:check(refs[label][1]==m['git_blob'])
        x=b''.join(d[i]for i in g)
        check(sha(x)==meta.get('tar_sha256',meta.get('archive_sha256')))
        files=dict(members(x))
        if key=='x21p0':
            check(len(x)==meta['bytes'] and files['index.json']==d['x22a3'])
            check({a:[len(b),sha(b)]for a,b in files.items()if a!='index.json'}==parse(d['x22a3']))
        else:
            check({a:sha(b)for a,b in files.items()}==meta['members'])
        specs.append(dict(sha256=sha(x),bytes=len(x),parts=len(g),members=len(files)))
        output.append(files)
    return specs,output

def transitions(d):
    refs=REFS[52:COUNT]
    counts=[]
    match=Counter()
    for key in ['x22b2','x22b3']:
        known={(v['bytes'],v['sha256'])for v in parse(d[key])['files']}
        hits=[i for i,_,n,h in refs if (n,h)in known]
        counts.append(len(hits))
        match.update(hits)
    check(len(match)==len(refs)and max(match.values())==1)
    records=[parse(d[r[0]])for r in refs]
    pairs={}
    reqs=Counter()
    for v in records:
        if 'bridge_response'not in v:continue
        a,b=v['bridge_request'],v['bridge_response']
        check(all(a[k]==b[k]for k in ('generation','input_digest','encoder_digest','request_id')))
        check(b['provider_revision']==a['expected_revision']+1 and len(b['feature_vector_q24'])==9)
        check(v['dispatch_at_micros']-v['admitted_at_micros']==v['host_queue_age_micros']>=0)
        key=sha(canonical(a))
        response=sha(canonical(b))
        check(pairs.setdefault(key,response)==response)
        reqs[key]+=1
    check(len(set(pairs.values()))==len(pairs))
    evidence=[v['body']['result']for v in records if 'body'in v and 'result'in v['body']]
    for r in evidence:
        check(r['physical_calls']==1 and not any(r[k]for k in
            ('product_calibration_qualified','production_adoption','native_allocation_coverage_complete')))
    check(all(v['effect_authority']=='none'for v in records if 'effect_authority'in v))
    a=parse(d['x22b4'])
    check(a['passed'] and a['total_journal_events']==a['initialization_events']+a['encoded_model_events'])
    check(sum(a['encode_counts'].values())==a['encoded_model_events']==a['expected_encoded_model_events'])
    b=parse(d['x22b5'])
    c=b['event_counts']
    check(b['passed'] and b['total_events']==sum(c.values())==sum(v['event_count']for v in b['scopes']))
    check(c['encode']==sum(v['physical_events']for v in b['scopes']))
    check(c['initialize']==len(b['scopes'])and sum(v['revision']for v in b['scopes'])+len(b['scopes'])==b['total_events'])
    check(all(v['revision']+1==v['event_count']for v in b['scopes']))
    return dict(verified_refs_v2_v3=counts,pairs=sum(reqs.values()),unique_request_responses=len(pairs),
                repetition_histogram=Counter(map(str,reqs.values())),reported_single_call_nonproduction=len(evidence),
                upstream_v2_events=a['total_journal_events'],upstream_v3_events=b['total_events'],
                upstream_v3_by_type=c,none_authority=sum('effect_authority'in v for v in records))

def comparison(x,y):
    return dict(rows=len(x),top1_different=int((x.argmax(1)!=y.argmax(1)).sum()),
                max_component=float(np.abs(x-y).max()),mean_absolute=float(np.abs(x-y).mean()))

def sequential(files,d):
    report=parse(d['x22c2'])
    check(sha(d['x22c2'])==parse(d['x22b8'])['terminal_sha256'])
    check(b"both_pass" in d['x22c3'] and b"slack(m,p)>=0"in d['x22c3'])
    development=parse(d['x22c6'])
    check(sha(d['x22c6'])==parse(d['x22b8'])['development_seal_sha256']==report['selection_sha256'])
    check(sha(d['x22c3'])==development['source_sha256']and report['gains']==development['gains'])
    events=development['evidence']
    rows=report['rows']
    check(len(rows)==252)
    seeds=(137,311,557)
    arms=sorted(report['gains'])
    heads={}
    scores={}
    cohort=set()
    for seed in seeds:
        for a in arms:
            key=(seed,a)
            check(sha(files[f'{a}-{seed}.npz'])==events[f'{a}-{seed}']['states_sha256'])
            model=dict(members(files[f'{a}-{seed}.npz']))
            heads[key]=np.stack([vector(model[f's{i}.npy'],(96,256),'<f4')for i in range(6)])
            logits=dict(members(files[f'logits-{a}-{seed}.npz']))
            cohort.add((sha(logits['ids.npy']),sha(logits['y.npy'])))
            scores[key]=vector(logits['scores.npy'],(1311,72),'<f4')
        w=heads[seed,'parent']
        check((w==w[0]).all())
    check(len(cohort)==1)
    output={}
    for a in arms:
        drift=[]
        opt=[]
        for g in (0.25,0.50,0.75,1.0):
            slack=[events[f'{a}-{seed}']['stages'][i]['dev_candidates'][str(g)]['slack']
                for seed in seeds for i in range(6)]
            opt.append((sum(v>=0 for v in slack),float(np.median(slack)),min(slack),-g))
        selected=-max(opt)[-1]
        check(selected==report['gains'][a])
        for seed in seeds:
            x=heads[seed,a]-heads[seed,'parent']
            singular=np.linalg.svd(x[-1],compute_uv=False)
            drift.append(dict(delta_norms=[round(float(np.linalg.norm(t)),9)for t in x],
                       relative_final=round(float(np.linalg.norm(x[-1])/np.linalg.norm(heads[seed,'parent'][-1])),9),
                       numerical_rank_at_1e_5=int((singular>singular[0]*1e-5).sum())))
        def stack(arm):return np.concatenate([scores[seed,arm]for seed in seeds])
        profiles={}
        for profile in ('unit','dev_gain'):
            held=[]
            jointly=[]
            fails=Counter()
            ceased=0
            previous=set()
            for i in range(6):
                good=set()
                joint=set()
                for seed in seeds:
                    row=rows[f'{seed}/{a}/{i}/{profile}']
                    scale=selected if profile=='dev_gain'else 1.0
                    gate=events[f'{a}-{seed}']['stages'][i]['dev_candidates'][str(scale)]['slack']
                    check(row['dev_pass']==(gate>=0))
                    p,m=row['parent'],row['metrics']
                    check(p==rows[f'{seed}/parent/{i}/{profile}']['metrics'])
                    g=dict(current=p['current']['nll']-m['current']['nll']-.10,
                        protected_nll=.10+p['protected']['nll']-m['protected']['nll'],
                        protected_top1=.02+m['protected']['top1']-p['protected']['top1'])
                    if i:g['past']=p['past']['nll']-m['past']['nll']-.05
                    slack=min(g.values())
                    check(abs(slack-row['held_slack'])<1e-12 and (row['dev_pass']and slack>=0)==row['both_pass'])
                    if slack>=0:good.add(seed)
                    if row['both_pass']:joint.add(seed)
                    if i==5:
                        check([m[k]['n'] for k in ('current','past','protected')]==[96,640,575])
                        fails.update(k for k,v in g.items()if v<0)
                        if not row['dev_pass']:fails['development']+=1
                held.append(len(good))
                jointly.append(len(joint))
                ceased+=len(previous-joint)
                previous=joint
            means={k:mean(rows[f'{s}/{a}/5/{profile}']['metrics'][k]['nll']for s in seeds)
                   for k in ('current','past','protected')}
            m=report['summary'][profile+'/'+a]
            check(m['both_gate_seed_count_by_stage']==jointly and all(abs(m['last_nll'][k]-v)<1e-10 for k,v in means.items()))
            profiles[profile]=dict(held=held,joint=jointly,lost_at_immediate_next_stage=ceased,
                final_failures=dict(fails),final_nll=means)
        output[a]=dict(weights=drift,development_scale=selected,development_passes_by_scale=[o[0]for o in opt],reported_metrics_rechecked=profiles,
                       terminal_vs_parent=comparison(stack(a),stack('parent')),
                       terminal_vs_beta=comparison(stack(a),stack('beta')))
    return dict(rows_rechecked=len(rows),seeds=list(seeds),terminal_scores=sum(x.size for x in scores.values()),
        same_opaque_order=True,stages=6,head_matrices=126,arms=output)
def aggregate(runs):
    n=sum(v['rows']for v in runs)
    out={k:sum(v[k]for v in runs)for k in ('rows','outside','replaced','unmodified','top1_changes')}
    for k in ('mean_min','mean_max','mean_squared_change','soft_min','soft_max'):
        out[k]=sum(v[k]*v['rows']for v in runs)/n
    out['min_strict_improvement']=min(v['min_strict_improvement']for v in runs)
    out['support']=sum((v['active_coordinates']for v in runs),Counter())
    return out

def audio(reserve,primary,d,apply,batch):
    check(b"soft=np.exp((z-z.max(1)[:,None])*5)" in d['x22c0'] and b"new_brier" in d['x22c1'])
    a=parse(primary['RESULTS.json'])
    b=parse(reserve['SUMMARY.json'])
    check(a['seal_sha256']==sha(primary['SEAL.json']))
    m=parse(d['x22b6'])['arms']
    pre=parse(d['x22b7'])
    check(pre['summary_sha256']==sha(reserve['SUMMARY.json']))
    for f,h in b['prediction_hashes'].items():check(sha(reserve[f+'.npz'])==h)
    seeds=(271,577,911)
    arms=sorted(m)
    output={}
    logs=defaultdict(list)
    allrows=defaultdict(list)
    alignment=set()
    snapshots={}
    head={}
    matrices={}
    for seed in seeds:
        h=primary[f'models/parent_{seed}.npz']
        head[seed]=sha(h)
        matrices[seed]=vector(dict(members(h))['W.npy'],(12,12),'<f8')
    for k in arms:
        method,clock=k.split('_')
        reports=m[k]
        ranks=[]
        norms=[]
        counters=Counter()
        top=defaultdict(list)
        local=defaultdict(list)
        acc=defaultdict(list)
        for j,seed in enumerate(seeds):
            code=f'{method}_{seed}_{clock}'
            prefix=f'cold/{code}'
            proof=parse(primary[prefix+'.json'])
            raw=primary[prefix+'.npz']
            check(proof['pred_sha256']==sha(raw)and proof['parent_sha256']==head[seed])
            t=dict(members(raw))
            alignment.add(tuple(sha(t[q]) for q in sorted(t)if not q.endswith('scores.npy')))
            if method=='keep':
                delta=np.zeros((12,12))
            else:
                z=vector(primary[f'models/{code}.npy'],(12,12),'<f8')
                delta=z-matrices[seed]
            ranks.append(int(np.linalg.matrix_rank(delta,tol=1e-8)))
            norms.append(round(float(np.linalg.norm(delta)),10))
            for group,n in (('new',1440),('old',300),('reserve',4800)):
                if group=='reserve':
                    if clock not in ('0','45'):continue
                    p=b['per_model'][code]['new']
                    body=reserve[code+'.npz']
                    v=vector(dict(members(body))['scores.npy'],(n,10),'<f8')
                else:
                    p=a['per_model'][code][group]
                    check(abs(p['accuracy']-reports[group+'_seed_accuracy'][j])<1e-12)
                    v=vector(t[group+'_scores.npy'],(n,10),'<f8')
                correct=round(p['accuracy']*n)
                check(abs(correct-n*p['accuracy'])<1e-9)
                acc[group].append(correct/n)
                counters[group]+=v.size
                top[group].append(v.argmax(1))
                prob=np.exp((v-v.max(1)[:,None])*5)
                prob/=prob.sum(1)[:,None]
                logs[k,group].append((prob,p['brier']))
                audit=project(v,apply,correct)
                local[group].append(audit)
                allrows[group].append(audit)
        check(ranks==reports['hidden_change_ranks'],k)
        for group in ('old','new'):
            check(abs(mean(acc[group])-reports[group+'_accuracy'])<1e-12)
            check(abs(mean(a['per_model'][f'{method}_{s}_{clock}'][group]['brier']for s in seeds)-reports[group+'_brier'])<1e-12)
        if method!='keep':
            qualified=[acc['new'][j]-m['keep_0']['new_seed_accuracy'][j]>=.02-1e-12 and
                       acc['old'][j]-m['keep_0']['old_seed_accuracy'][j]>=-.02-1e-12 for j in range(3)]
            check(qualified==reports['passes_both_by_parent'])
        else:qualified=[]
        snapshots[k]={group:np.concatenate(values)for group,values in top.items()}
        output[k]=dict(ranks=ranks,norm=norms,passed_gates=qualified,
            reported_accuracy={group:mean(v)for group,v in acc.items()},
            projection={group:aggregate(v)for group,v in local.items()})
    check(len(alignment)==1)
    for c in ['bp','lora','wrong','keep']:
        key=c+('_0' if c=='keep'else '_45')
        diff=(output['direct_45']['reported_accuracy']['reserve']-output[key]['reported_accuracy']['reserve'])*100
        check(abs(diff-pre['checked']['direct_minus_'+c]['delta_pp'])<1e-10)
    for k,v in snapshots.items():
        output[k]['flips_vs_keep']={g:int((q!=snapshots['keep_0'][g]).sum())for g,q in v.items()}
        output[k]['flips_vs_direct45']={g:int((q!=snapshots['direct_45'][g]).sum())for g,q in v.items()}
    totals={k:aggregate(v)for k,v in allrows.items()}
    check(10*(totals['new']['rows']+totals['old']['rows'])==a['total_class_scores'])
    check(10*totals['reserve']['rows']==pre['score_entries']==b['total_class_scores'])
    return dict(fusion=mixture(logs,batch,d),summary=totals,seeds=list(seeds),arms=output,
                primary_opaque_order_checks=39,reserve_prediction_hashes=len(b['prediction_hashes']))

def run():
    p=argparse.ArgumentParser()
    for name in ('cache','deps','previous','ledger'):p.add_argument(name,type=Path)
    args=p.parse_args()
    report=roll(parse(args.previous.read_text()),parse(args.ledger.read_text()))
    d={r[0]:content(args.cache,r)for r in REFS}
    specs,(beta,reserve,primary)=recover(d)
    report.update(refs=REFS,bytes_new=sum(v[2]for v in REFS[:COUNT]),archives=specs,
        bridge=transitions(d),sequential=sequential(beta,d))
    with tempfile.TemporaryDirectory()as x:
        pin,dll=build(args.deps,Path(__file__).with_name("simplex10.hepta"),Path(x),"simplex10",SRC)
        check(pin==FROZEN)
        fn,stat,before=native(dll)
        pin2,dll2=build(args.deps,Path(__file__).with_name("mean3.hepta"),Path(x),"mean3",MSRC)
        check(pin2==MFROZEN)
        batch,stat2,before2=mean_native(dll2)
        experiment=audio(reserve,primary,d,fn,batch)
        check(stat2=={'0':56640})
        report['mixture_native']=dict(compiler=pin2,source_sha256=MSRC,controls=before2,issued=dict(stat2))
        check(sum(stat.values())==139860)
        report.update(native=dict(compiler=pin,source_sha256=SRC,controls=before,issued=dict(stat)),audio=experiment)
    print(canonical(report).decode())

if __name__=='__main__':run()
