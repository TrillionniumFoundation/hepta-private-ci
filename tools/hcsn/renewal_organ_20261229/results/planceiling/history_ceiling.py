"""Streaming identity and length audit of outer Git objects. No archive execution."""
from pathlib import Path
import hashlib,json,argparse,re,collections
SERIES=[["early",1202,8213],["planner",8909,10140]]
ROWS=json.loads('''[["P1202",276108,"28a57790682e7c594ee38e821f8fd4e359d71550abb4729110a9bf78af2bcc90"],["P1205",19842,"4d7603dc08ff002952dfd242f144423d625ad2ab3c1dc0e5d473e4b1da00b0b7"],["P1247",276381,"e77a17dc86dfc6be2f1e69c3e4be166ad5c04dce1a22a5e224791726248a8717"],["P1248",3443,"2b066c26de577f64e645d968f499fb623fcf755850b0c607c617876da275b013"],["P3951",131972,"4358f818d748ce69fc180ebcc8b228e55d0024ba8eb6432d224a2a52a3d428ce"],["P4042",1717,"bc825c0223ae2e42f2e0ecf8f146afbc1e81508f1f385217eb6491479602ac76"],["P4043",1717,"cb97aab9b67b0df91561292df3c0bfee1cbbe2e6c7a42ab1b6a1d1e2516daa17"],["P4045",2877,"66d3cba912f393d77420feddf8d6e79076eecf264b5bd7edbb76bc1277f0cd6f"],["P4046",2823,"ca367d9909ad4c8186da7426be977cf47567e0fbbf9bc2cf3b0025133d2e9653"],["P4047",2763,"793f12b6a5a8f8e865d1ec078a5e60b8f0178ef58cc8bf9895e07c3de89108a7"],["P4061",110732,"6fff4e8a67f9e1719a46a8830193b819b17c3fba67674aaed2cab72cdefe2cd3"],["P4067",18964,"ce615707b677173cfd9ab8c9cdd80d8486218263860b2c26e3f2b675f78537c5"],["P4072",190884,"d825c262e7320d5e2d33e4a04c9c0587ece394802f57ec54078baba83ae197f3"],["P4074",345902,"2844a1cae589636cbc217e1e90e3f5dceaa9019004a84071e7987d161f617f71"],["P4076",9853,"ce36c608a910b2ba0f570c9f88b88f5334ca21c5bd1e410d24531a6da5a4405b"],["P4182",38099,"43b5a1f76380a2621fd13518937a89e64dd6a0d1633aea9d2ccb3dba07d0e8d5"],["P4193",292708,"ba8c1d6ff29fafc0988fe1c6edc24253096ab30b717a3ec255188a8a7b84c73f"],["P4198",131420,"ab21dc8fecc0ad6b4546d9f7808a14dce588efca76a4144f750da0884de7b0c2"],["P4629",12722,"fded4981013f8755f592d4a5691db234f0838c8bedee4d5e814c1fa1707f034b"],["P4631",43300,"9256ba9397ee4098bf8c9295a30fa2f0e9ef7f3f6971b3a16720fc2e92ee3374"],["P4632",41335,"2f4a33b567174a688b383df881a7ecf7402f88b3da92d3bb0574b29db048feb8"],["P4634",113401,"96fa65bdc869b404a1251e30106a668e188b22e47be6cb7366752f6ced5b5030"],["P4760",571,"9ad7e4c7bcac885dd4b23cab27eb322cefb777ed91f7822a63abe7f94a10d716"],["P4772",1032,"a09ae343e665f716ab114632c6319c85cd1ccd7c3fbe7532b24ecf16ad668851"],["P4776",1820,"77e9a6727aead25f99ab4d8f7cdaf57b1d11082e131ec47f590d58f56206c534"],["P4780",2673,"027bde7cb4705c9bd0cb9e3a94fcdc8e2336690b67e3b080843684ba6b421ca2"],["P4781",1198,"d90a9e5208ba6f212f9b71772393d07ac0f8afd9ed68283d15adf5015c7deae9"],["P4782",1144,"bcf73461448365631b0c5164ffcce37d5ecf3f7c7f673b0a4e328b394da5b5e7"],["P4786",1756,"0f172817bbd28c8c73389bd3d6c942e53022b6387be4b7661fe7076fd0bd02a0"],["P4802",102025,"cb49a5f1aa24e15e25f46dd9fc8722de8fba4fa471d69a52142d37e8d98c3a2a"],["P4804",3278,"de6860946378e7444e9edfc186c86a986b56a3bdcfd288812e823aed333f0058"],["P4805",69620,"2573a514e48ccb32a1d1f28823c1f01769360173f16cc4503ace2cd8715b1df9"],["P4806",99479,"353f7c0f50d187adeccbd1fff0638d1a649fe2c547c03ebf23e3fceafa846ff8"],["P4807",137452,"0f8f62837b72a3530f6a652f7c25b778a7459bad9738539339ae9782a2e0ccdf"],["P4808",85739,"916f90c6c2fe5c2bcc0d8363d248c493216055a3c6c0586c91476f4ea2cdf7b0"],["P4813",130690,"b152b9b597116bea64bca3bac8d115265948b1b63082ccedd9c1aa15897f06a6"],["P4814",135239,"f4b473aa4f373c1622bbdac90d61e33c64f0e9642b6c0506e7fec5b8885a3946"],["P4816",172658,"efb039b23888fde7814d0982b90d494ea6c07e3bc60e0de939c1da584f821472"],["P4817",121547,"b0080da54969520f68317aad2e6a79a3a93c6aa2f84c8b37bbe6fc547cfea03b"],["P4819",113767,"7c62a8d21dc1fe30da7441050af49b298ca1705f157397110dbc7d119eda8c05"],["P4820",117216,"3c9562e560208f6a291846d79431f5d4e0718d1c695dd98c88c4cbf5dedc9fb5"],["P4822",121388,"288283cae2b2cf4e7b68432e040e643a5e1b00a7de961fc848dd5cf20eb46102"],["P4823",16012,"c1c52ce08e66c6baced9f1a02c856c78ab67c6fd3bf22d63f28fb6fcd790a45f"],["P4825",4891,"43db1fdf6fd52b65715aac1a41621f9a7370071526f7476fae2dff955452eb23"],["P4832",174435,"6ede11014d33e219f6ebc109911ad50a8550bb585388b16b5c604a2d4cb54c51"],["P4833",160604,"2f68f48b5cf4f758ab503ac1621cf4b17039ef9169a4c57cfd4dd7f6d8c25034"],["P4841",209455,"95d53c9a8fd7b6d0d60388b29d58519160c1d04357069bd805e5f4bfa2c91079"],["P4851",201153,"daa7e510ef6d790afe2b4c9db3afbf4a9e3a024565da1ee4c1d8301b802b17e7"],["P4864",60033,"82d82c951ea2d1d802d5fc1f14f1174d7ce5c3e63a243ec9afcdbc70f39dce03"],["P4865",62233,"d9a1dca464807bf141312907803fe39cfb6ecb085d95a6d1637549548a48eba6"],["P4866",69146,"aa082bc5432eb80f70bd6c81ea225bf94cdcee596a3f0017e7669d6b221ace60"],["P4867",73473,"87bedabde7f37ec8d70a80305691f1116e80493174a5cd33bf7058f635230b3a"],["P4872",146457,"0db1f126c554d154f813128314fc599821ba54c5bb0b47cbdfd560c35c8c1cc8"],["P4879",21847,"35e4deac626fb1c705cb65fd8d7c2e9ca79321ad4a2b394fc6c7f20cc28a1fe1"],["P4908",32656,"818c24a8e57d9f3014240c18b0a1aeab4b82a65f28df7c0df4d0e80c80bfb458"],["P4909",35529,"442196e551dffe877fedcef3ac25c5dd0de19010273692ffdee851fef61a6846"],["P4910",51013,"51c7c54ed96f40f39c8ebb5b0d04ee0c42f6f462012faf356efe6c3a9446419f"],["P4926",47899,"a884cb12eb20ce2c8655f48812d36063c433ef563a287bda9a415f0a99d1abe6"],["P4928",34398,"0ccf25d1c025eacd8f515583d2e756f43b21367b10e311b5072a4d73620044fd"],["P4929",34844,"5e1243ed74fd338eeac992fec9e6b516de3f7cf552a3190f7f5326040219d396"],["P4930",70198,"5950d877802609331c3626ce6bf149eb579835112338782b821146ec6cc94678"],["P4944",13438,"a42b5eb41cb27634aaebb7c47a02a4fe89a24f7ab4168f144eb66b942eb2fd05"],["P4947",109522,"889125dd4f68da306efafac961dae0ab5562c3d573a9603a1fd9212cc9bc90b9"],["P4950",23683,"9724ef3f49ee5ba22f417f008810f7d401ce75678971bb8c65262d9e17cea278"],["P5107",33462,"4613a1dd273314381eda44da33053e890496354eecddbea53ef7218d98fb5462"],["P5182",2414592,"3303636086856d2f28490df75fd1c427148a1514266b6a8addafbbff56c7f1ac"],["P5215",130154,"860389fd8ecaf5bd62c83bd9c820f3186b0faed3ad16f598c8576b6b2eb094c7"],["P7656",46264,"0864e5fa7cf397efd72041219cc43ddc02668568c87b039c0428b86dc814262c"],["P7658",15584,"0f4ed10b212b65e5ba1b7ea7e1634e324e0d8a4a0f713f62790b57672cdf27b3"],["P7712",202222,"a3fb2c6c4faf3b99e8eb86313d9cc6673a56cc3992f7a1e30b2b4567823cf3e2"],["P8213",20785,"70ee9c4e4be61bb1c15265f02de5172fe3679628676cf9f2c6ab54cb69e18bfc"],["P8909",298747,"0be5315875fa3973653896182d62c236a7f8f3d13c9820cb103b41e872b7627e"],["P8910",111842,"76e6502c7121de5fedc734a8686e4f889a7a84144bc00ee0577933350b77182f"],["P8938",112104,"b5d29730355e1c21e54df46c2b0b32d044034c26fe1aff30635e155fa636397c"],["P8959",463314,"00a920eeca16dda182e3d00188aa5e95032a63c70b66cec5d1bfe5fcce9ecfc3"],["P8960",270280,"dd28fdd2735b0844c273f5ecf628dfb2a5065b4088afadcc3bcea55974282ed2"],["P8995",21144,"2486381ef7e9d933618cd3cb96e332b37c729516370a16b0e881bf7fd8b7bce5"],["P9106",2685,"74c16b470d13351c7d853f7f196c08e035780e0ef1b81b89f8a648b2deeea59b"],["P9107",2597,"692b430628c0f482483553401fd2d517fe28ea6a73a8ec1fe62590c32f24635d"],["P9108",3307,"de9db91f8fa28ef5954084dec0e7d5fd0f203a45eb7b8fabbb8bc72e6fe2d273"],["P9109",3675,"ada73469f9eb61b878307e4db032fceb716a45e8d624c76ddbd1b68c0e4de07e"],["P9148",80000,"dca26e7c186e5c432c726d42051c727a66b8940905e3283d5a2636cb52511a16"],["P9149",80000,"c53517cf9c772710b6bbfda560d9517698cc856b15868621ca525b71fc7ff617"],["P9150",80000,"22a5e16f9d55de755f0510c3e8dbb04e227d65cae685ade3fb8bb74d884a09ad"],["P9151",80000,"e3e3aab46b3e8ea3576c41353bc352b90afb37b74f676d2f69caa647d57e649c"],["P9152",80000,"fe3a1b07b2d0b523efc20716118491ea64a8fabdfff1507ebfa51b49c83f63a3"],["P9153",80000,"af6e254f46c9cc38f476b24369f933081dfa4161f1817264500b0c7d7b76ae89"],["P9154",80000,"0868467fc7ae270d8b6b22f338dffad90e90ac16a0a2b2c492783800c2a96304"],["P9155",80000,"e1df5821293b7773ecc5725a2c8d5d156b4cf542870755c4619c6e26af281608"],["P9156",80000,"7044ca290c72d6720d895c3e57b6a5c0bf6ff8680236d9f6dbe9575932948b53"],["P9157",80000,"41ffc99bf3b9730bbf9a2bc7b1401362fb1285f57e507537ce03e692e78999d5"],["P9158",80000,"59f7556d1903923d9b4af057cd91c16d465ef1992af320a6d0db663d2f7d8ed4"],["P9159",80000,"d5d197d3b0f5dda7ab83cf92aadb2a3190a87d3def26b577fbff9885fbd69c6b"],["P9160",80000,"845f689922209b8a0db0c6b4602436aba05350998e903c7eab96c8c2b24f7dd7"],["P9161",80000,"1c937e25a18e632d46f655f2e6b1e4563ad72040bf5e9d5e9d0712233617ef22"],["P9162",80000,"ea6fb30ab4aa5baeac60427850f742457debd7535db69cde8a4ec5de91e18dc9"],["P9163",80000,"e8e078f1b5cf1cf21e5f35354f68edd1560855cd8802bc39dc9f9c0e8e699114"],["P9164",80000,"69bd88ca35a47e934a4831cf57d4e2e780a428d72937250c16658a88b994ec60"],["P9165",80000,"f2f0b4ae5f285c13286b2213fc42b8016e97f4574cdffa4c95d0ddaf1f34ac4e"],["P9166",8293,"a9669edec22b351a0e2a9deaca48048c59aa3bd4a12f855ed73ca04167d9c600"],["P9412",52736,"2bebffd7e2f800fefd508ee178c77d24ef71e7bce086768645a95b4d3ff4d2fc"],["P9413",4457,"fb17f232de2f8de8621a8e1a38a69904be23956e06de9f9eeddadc89eafd4f86"],["P9414",68996,"2bea08bf3679d630f78ef75e8d56189f8d49bde8561e1a89dbf44245662b0313"],["P9435",39550,"5f334696f298fa3984c782205d55b13dd3ac6e1a8023abc62875301a169c16a6"],["P9436",70858,"701490f21198d376e4b36d5a73f157f8664eaed98df1b4ac213567d3f5fe218f"],["P9599",57104,"4cf14304a8e38340f72b278bd14d96ae8cb69dbef280352cd3e6e6788324b450"],["P9601",67548,"b00099d2260a4b906ad13e7c8dfdc340d2069117dd8343cc1ac52b6f4b138c0d"],["P9603",177,"a37fad28f79d340f905642b380f91b654fae0b621761a2067180b967b6eb857c"],["P9604",67490,"ac15ecd17abecb7cc4e18058f464689ff07cd7478bf5a33f735290af7c9cf022"],["P9606",12610,"c3120050bd939417dd4ed8fa38814ee9a37e902faef035959bdd0b40f0ec0b15"],["P9607",49334,"66339845b1a461540370916913e0b5a4db0fba274d17b4c2a6a3b4e506cc717d"],["P9613",480000,"95b7725eeea07d130c5a8a4d2a2c588045bc742320136a83311f0561385342a9"],["P9614",219533,"905fca294cf84bc9f83e37f7ee804133f88f031e3ba07d6c9bef5ac7608f615c"],["P9615",331736,"1f68b0be765545bccd8ac604a09464e06f85b12d2af7b1c77df7b770a83e2016"],["P9616",242289,"a4ef26d52ae4b1dc8e3a489e8997b3a899581303808c528fe9ac62f9cea93613"],["P9617",104322,"13a986cadcb37cf839679a975f52fa7a791b9316ba5cda08447eb31162f8f911"],["P9618",148361,"60845ae3160e824a6d4991fb30f7db5c83a4ff82869f7430a604684eed1e1906"],["P9619",147950,"54adb44a5d0afbc57a764462499b0f9d2a8769cd46e0738ea41b412253972381"],["P9620",226977,"55d03812ed04c9767942f893907844374c2777c50c8a973152fc0e2582a02126"],["P9621",480000,"8a70fa27098d50a8c8f94747af57eb40351f30b81ba5da7fc8bf7309a32eb23c"],["P9622",480000,"522c8e5c78c9a65888f33ad2fe6dbff47155c728a2d5fa3f1d0d67156552d1f1"],["P9623",480000,"2565a767915c3e293dd3272fffbf171a6ec124004be7002ea64c05168769fa39"],["P9624",29516,"ae2bc1c9abaf561df7f8c77c2535139414444d3d57d6d8dfd35ad355047549d8"],["P9625",311445,"09298edf945153916fc83cf3d8627f798ced881adc21cee676cdb6a4f10ad308"],["P9626",231281,"3e00a2f57184b7a6a100f923a1246fbf25e12751f49befe9315c1f190b94eac5"],["P9627",90216,"a1e61e72651f86d6e0ab7f8ec55bb78a66b7f4ff118621c07cb25affbfb70e02"],["P9628",149068,"e243d57ae9efb23a43b580a80a7453acdb95ffb1de3c1f8ed5d5bae595d3f1a0"],["P9629",147772,"43c57b0af3e501c365d3387b7c1d1816e4cf838cb887a73581b0d59983845b07"],["P9630",206026,"5a2ea7bd7c14d2694012c4de8e45700c55c3e0e244e31ff2a72427f21dfbcbb5"],["P9631",483878,"73a529e16e793a67a59959494c604b6d6ed50d02432f40cf42940c7cf0ece9bb"],["P9632",164620,"7f371711537ab23dfa6d6ed98048e647b4e88c752e2c2dde4c6857a7f30ac912"],["P9633",480000,"5d07115ad2844472d6bd6e75a96ab1ed0cbdd67953bd72913b57794627e88e0a"],["P9634",480000,"82a01625ec46ec7c4b89f7cd428a0a94821e0f4d201d3ed4a8393332d613bbbd"],["P9635",480000,"5c7a7babdee98f4d1d742f4218a8ba7dee39720c060b1927e007fc508867957a"],["P9636",196405,"f4b9f065a40457f14870b8a8e61c8af0f76135d5128b1c70b6baa7b3a720ee43"],["P9637",480000,"2333fa80a8d33ad7e15b2f17652e3240f9ecf30e0e5ff4787bb53d5689119dd7"],["P9638",480000,"9ef21cdf328fcbfa2a2647fd2c30bd10a2304b9f78183cf1fea5ebe01fc8c7cd"],["P9639",480000,"bfca0b24324dd77357bf7772b303686494be882811dd220846ae9df4b8524f2f"],["P9640",189008,"0de798bf5504079a52fadda32b1346d7c0e5cf3faf4d636939957a7507c06533"],["P9649",480000,"122368c21b560dede3b15c5d306c14cf90f69e46246d930027baf48d3b958c71"],["P9650",231166,"31777ddca7e59313a945d463cdde5698fa32731b02840cacc3dacdaa4a71a9d9"],["P9651",1735,"e59d452172fae8606ab6f7f232c2fbf86eae5d9176bbfef8536df3cb337e8081"],["P9652",5002,"bc1e231729c59098e43ef86b526dec5793e32088b784b02582fd08326940543e"],["P9653",41462,"10dc8e67574cb269ffd3ad25fd0a56cd951f4c6718ba05bb04637cd2e19a8233"],["P9659",80000,"2791df4d1a9a298d2e39f9dfe70d0bb604f8fe2e83534d5e6e66aabc6f4f0636"],["P9660",80000,"db1fc75b3fde8c4871b70b49135098b9d363043dce09c9a7dffd6f41bef9acb9"],["P9661",80000,"f5aecda69ce7cfe5db6590cca23c035f80959d46c401535cc2343f03ccd9ecff"],["P9662",80000,"dc3329f582d3119d9263460b26bbfe2d7b6a03b014ba85b58567a243256d747e"],["P9663",80000,"6ff7db58d91e3dd01d7ba4961249e053b96ae58bb21910afb985e8b9ca42f5ff"],["P9664",80000,"9f4e4e8c63eeac4dd39a7211e5d82bff96bbce388078d68982f8b514cdae74ac"],["P9665",80000,"71348f9b6d2b13f05845b2da4d45e37bc39707afad96640c8edb27b2e8a6e1c4"],["P9666",80000,"806eb6760f85ffde2b732c14c0c538b38c5192925c44ce3ded25a8e2cfd204d0"],["P9667",80000,"2fdb96683bf31bfa5133c3f8b969b61ca0c822dcc68aed24c46f9899b0a9968d"],["P9668",80000,"48af89325b50c1d691f7460b00b03779246bfa8dd834cc48f0c38a3421fe4f12"],["P9669",80000,"f442a9c89f0997bae140e7a67e6e5a7fdcc4924bca041425e674a6d1cffe2613"],["P9670",80000,"f6f67458878cf7f1355f181f34b7d404c39412eddefd8da45ce6b4270c51e685"],["P9671",80000,"e22e07b8d84412330575b2e8cd7599310aec0c8b3268883a4c87e7211d69bce7"],["P9672",80000,"8be810767f729732141d730708d9533996530d2ed1d19992e65931dc7e8cf381"],["P9673",80000,"d47daea9f87a23ef3f995ef3c75aad56e552e17e58f8eaa7cfec73690820ee71"],["P9674",80000,"caa6c8da38d2588f635a9fd18355d12bf13d5b008efdea6be9da6b368ddf1139"],["P9675",80000,"7423f90816d3746a6aa351d13d67e24352991d6efea3dcece9aa7a5e8b176968"],["P9676",80000,"3493a0d1116bbfca6b566c00f405fe2f1eee76f92629f41a860b90f6131115c5"],["P9677",80000,"2e8d4fe30bd538691eea8ad67e441a22a6f390761c9d1452c36aaf90dc1806c6"],["P9678",76120,"cf971ddb202a820104daa947d2c1ebe393b00caa28644d14f6dc5a86f698f87d"],["P9693",1174817,"dded38885c80b72f6615b8e5b1895616f2b5d32f6ec091e77bb5cf6042d0abd2"],["P9771",18703,"974137c953ec69cc80384b15f3da89a1a63ed602ff0b61e927ea7986171aeba8"],["P9772",68501,"d4a4e7aadb408cc2baf6e6160243980a51da1613d06b8a39d7568d66d0921c20"],["P9780",12082,"2669cfd6790fbe4a835f1d8d94ac8ac5a3eef738d27e06ee2463887e8469673b"],["P9927",327414,"8e0683c9a379ef4849555fdf1c22e3f0b0a5f16f238b0460d0df87cda33bf8d8"],["P9928",338115,"569dd38a6b5a14e4519f01f904c48dd8a8402853367dce7dbe3719a22b261eef"],["P9929",342182,"c879ee799f03f820e6aaf3bbbe599fb6da8e8017a1a42f987b457618e3837cd4"],["P9930",325700,"2c075bec5abe9d73f27514d9d38d0c9274394408ef5aeb5137f01198800c1e12"],["P9931",324196,"544a49eee34b3839ffadfa73edc197434df70cb4a81926084c9555194e9fad55"],["P9932",337880,"bd653f16d52db875498f7ddca8b5afcbef8396a08cf7134b6cf7b5f4338cfad4"],["P9933",343766,"0ecaf24c18f3ceb383a01a10bc4a1410edc24adf657346a88c7597a77d703cf7"],["P9934",337480,"f93c3288ae41fdc5706e46e6d161f3b2a797a91e337abda476b6db8a43306125"],["P10017",1118007,"9f16bbbe7e12179c4b0e6363c2d3341ec2870a3f08e7ec83a513348c1dd148e6"],["P10018",2525830,"f37c91ef0b3ef3ffc1bce301023f9102e6f46c53dec0ef643c7cfdba9089d237"],["P10019",2537230,"5a7d3016fc8962741d6e03224797fea5047c02737dc39404ad0d87221049ad71"],["P10020",2584167,"c92e1a2036a7fde51cd4b5ae37c4b8631684668683f1a540069bc3885456b172"],["P10021",2581908,"02379925f01e7854616fc31dbdfa65498fe866ce963e93b117fdd7eba129b1ce"],["P10022",2576222,"a168f623721a176bcbef9a092f6e67a503ab6a5ebef7d27dba0e33a66ad0222e"],["P10023",12117,"5e0770062df2a1db89a6a962b211b6e33a52fea63c404aa935d674e1eb857d43"],["P10024",1200699,"b180d711ce99991b54d4265e8ced98dc244856a2a0b13ba4abef610566d69112"],["P10025",520824,"e06ca2df7f6e1def92606557c53ac6896215322d219170825ce67a83af59b936"],["P10026",1174696,"50a1b0401ede6ba53f9d2badba529dde50e4d951c49eaced75a793213ec764cc"],["P10027",3591,"76ebc295838abd2c4c79991d6401fcc324acc69329dfaa21cbf91c13eb51c8ef"],["P10028",877454,"247db0bc043b40111650673c00e26d166abc45471ca773043d816d69a6293bcb"],["P10029",2561016,"fe3f2dba0685ffd830e76ca81125713297badbabbaf869224fed7b81741750f1"],["P10030",31326,"146df81f6c09995ab8d138d3e57d49a03056e4b69f6b9bb8a099a54161405e81"],["P10031",2400496,"81335e25f86fde8eaca1639ef03448f928d56dc00caa9556378d8dffef2fb774"],["P10032",2421332,"fa16cf7bc5086c4067700f886cd7a73a6ba8a4742e9d0ac48f14c53a1cf10b6f"],["P10033",2401461,"19681ee6ed6898cdbc997f444cb0f70444ef5e4e09fcab445a68bd3d5dd2f104"],["P10034",2409085,"317f0e7d076722efa1fcffacf15d1110ee2e0dddd1cf4c22b98e423d7209256d"],["P10035",2413190,"430f5867d4515a5cfafc520303afedeb0d877c15839d033f274b07b46dda5449"],["P10036",33586,"085d435b73ec174e51e431c1ca573ab14bda398588dab91f3bfd65cce4bbbb33"],["P10037",2140793,"3cd5b17e75d153ad2b1b9d53e4c871a6b4edc675d9da4c143af600f0a7cd0ca2"],["P10038",2141565,"c9e05136472df5cd9e3a80668626868fd3f55f59173b900468444f97e0162844"],["P10051",55093,"4d48f00a30a6865b5b6f6b907c724790d89bec221f781f56c491a9e81e198576"],["P10052",55695,"09af50f8a3023c99204a15f71875a97dfd11209b334d151f903cde5f05814322"],["P10053",50504,"5bbe4e2dd998962ce3b6cd23b0c2065b49f54a1d79a5c5d9fa2612c3f86a6151"],["P10054",55188,"5aaa163ab41c4c9e81b24b5993e60d72956b7c32728c9d6f78eec5ae15d688a5"],["P10055",50383,"41e649d0e3dc9840dfccb4aa49676d0a92d56572f2f7b24518fd9922cdee643e"],["P10072",16647,"54f8774b5428f9bf55a24401117dd536bcc711159c4d36fa89e4fd0ee140b23b"],["P10117",671870,"dfa3b7c4bd8bbf32f5c4e339217bb8e6191a589571186a0697eebe51151f781c"],["P10119",539341,"1ed836b5af46a9b7cf57802e807377863662146dba87ae602946db3e32b78094"],["P10121",610018,"b2e88942528600eb56d27d70d17698210e6c5800eb9feaf6997abb86531df1bb"],["P10122",609093,"bee93ff887b2a7551c36ecccdca6fc852a615b0992fa224cf33be290d196bcb0"],["P10123",613085,"cf0e42426b7012f79c1fec16d49f9d3c0e612005aaaf202ffdba36cabe33f95e"],["P10124",894813,"c1ed0593144643b4006f21efb670bbe9e1716dd3c1236607645afd36268c606c"],["P10125",856964,"7355f445f7debf65662d4aaf8f7719351565925bfb4d84de0843692701f8b488"],["P10126",959461,"e68b878363e44f007a493f8f028e3e7d6f7eaacd05be1aff3635055c0dee9012"],["P10127",962341,"9a37bb458a1d80ca905578293ab7bd40b060898625b573450cf26f071760307b"],["P10128",1140724,"eb2f160f489492f0592d98d399e6fe871a23b3e6901681b65d840dcbb0b2908b"],["P10129",90353,"07ea32af78171dd243e0229c7f4a3e438b2801690fd06c20189dac35cf5b7587"],["P10130",2794774,"76ca14896a367df18942d54a895516d0fb38bfb75b9a1b639a78304952be2ab9"],["P10131",43655,"64174b1eab637c5c8a41635dc4fce166f69468cc091f4ad9f5597f6bf9ebc7aa"],["P10132",2305898,"552c7465ad9437f69717d6fb6dc93e7b9b96bc121a6e14d874ebba8bc872550e"],["P10133",2871571,"3848413c0b1f18f81d017d1ced02a049febc73df6c7ed9f86e38972644a46003"],["P10134",2125515,"b983cbe43a0bc479e3c3edf9cffa573e30de34ba03d8bc365145bce1d297453e"],["P10135",2776404,"392e916bf451d3e0f57b1ccffdceaaa2249b6ca86a0b70c81efd525d25ea889b"],["P10136",1138033,"b80553df98f8a7bf9da0aaca82ee0c0a3b07507331b45d9277b02fe8faff2687"],["P10137",3027154,"7df5fb485d89469e318706ddcb6118168cc54109899baafdf48f8844440f4ef0"],["P10138",2071677,"bad5c5eedeea2ceac72bb4906024271bb48ffcbdbebdcad6e488dc3b11c188a3"],["P10139",3124454,"29520d1e3a1ea73ff488c9c431a3e2eefc6d112acdcc016cc1e5ad784aa0da54"],["P10140",1222249,"64adc552bea45a81b938e0c69b6c169168194324e90083daf45220d35ba0acf2"]]''')
FINGERPRINT='81696c9a1bb6cbd87d14a7d1fb3dd1a985e624b4ae67e93f177200b3d5c8936a'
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

import base64,zlib
def item(ids,root,k):
    oid=ids['P'+str(k)];p=root/oid
    check(not p.is_symlink()and p.is_file()and p.stat().st_size<1<<20)
    b=p.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()==oid)
    z=zlib.decompressobj(31);raw=z.decompress(b,32*1024*1024)
    check(z.eof and not z.unconsumed_tail and not z.unused_data)
    return json.loads(raw)
def checkpoints(ids,root):
    rows=item(ids,root,1247)
    n=0;raws=0;wires=0;unique=set();before=0;after=0
    for r in rows:
        check(len(r['body_base64'])==len(r['wire_base64'])and r['same'])
        before+=len(r['old_calls']);after+=len(r['new_calls'])
        for u,v in zip(r['body_base64'],r['wire_base64']):
            raw=base64.b64decode(u,validate=True);wire=base64.b64decode(v,validate=True)
            data=json.loads(wire);finger=data.pop('sha256')
            check(hashlib.sha256(raw).hexdigest()==finger and data==json.loads(raw))
            n+=1;raws+=len(raw);wires+=len(wire);unique.add(finger)
    bad=item(ids,root,1248);controls=collections.Counter()
    for r in bad['cases']:
        observed=json.loads(base64.b64decode(r['wire_base64'],validate=True))
        fingerprint=observed.pop('sha256')
        raw=json.dumps(observed,sort_keys=True,separators=(',',':')).encode()
        controls[r['corruption']+'_digest_'+str(hashlib.sha256(raw).hexdigest()==fingerprint)]+=1
    return dict(rows=len(rows),pairs=n,distinct_digests=len(unique),body_bytes=raws,
                wire_bytes=wires,old_call_entries=before,new_call_entries=after,
                upstream_rejections=bad['actual_guard_rejections'],perturbations=dict(controls))
def power(ids,root):
    a=item(ids,root,9607)['all_negative'];m=a['single_step_matrix'];z=[[1.,0.],[0.,1.]]
    check(max(row[0]for row in a['trajectory']['x'])<0)
    n=len(a['trajectory']['x'])-1
    for _ in range(n):
        z=[[sum(z[i][k]*m[k][j]for k in range(2))for j in range(2)]for i in range(2)]
    err=lambda u:max(abs(z[i][j]-u[i][j])for i in range(2)for j in range(2))
    check(err(a['matrix_power'])<1e-12)
    return dict(steps=n,transition=z,gradient_difference=err(a['observed_state_gradient']))
def controls(ids,root):
    a=item(ids,root,9780);check(len(a['cases'])==a['case_count'])
    c=collections.Counter(r['outcome']for r in a['cases'])
    return dict(total=len(a['cases']),outcomes=dict(c))

def agreement(ids,root):
    rows=item(ids,root,9771)['rows'];more=item(ids,root,9772)['values']
    tables={};overlap=collections.Counter();distinct=collections.defaultdict(set)
    for row in more:
        k=tuple(row[t]for t in ('dt','fit','model','remaining','fee','representation'))
        overlap[k]+=1;distinct[k].add(tuple(sorted(row['values'].items())))
        k=k+(overlap[k],);tables[k]=row['values']
    n=0;err=0.;diff=0
    for row in rows:
        if row['projection']!='full' or row['belief']!=0:continue
        k=tuple(row[t]for t in ('dt','fit','model','remaining'))+(0.,'full',1)
        a=row['values'];b=tables[k]
        check(set(a)==set(b))
        err=max(err,max(abs(a[t]-b[t])for t in a));n+=1
        diff+=int(max(a,key=a.get)!=max(b,key=b.get))
    lead=0.;swaps=0;nm=0
    for k,r in tables.items():
        if k[-2]!='full':continue
        u=tables[k[:-2]+('anchored',k[-1])]
        check(set(r)==set(u));lead=max(lead,max(abs(r[t]-u[t])for t in r))
        swaps+=int(max(r,key=r.get)!=max(u,key=u.get));nm+=1
    lo=hi=0
    def winners(q):return {a for a,b in q.items()if b>=max(q.values())-1.e-10}
    check(set(overlap.values())=={2})
    for k in overlap:
        if k[-1]!='full':continue
        counts=[]
        for order in [(1,2),(2,1)]:
            counts.append(sum(not(winners(tables[k+(j,)])&winners(tables[k[:-1]+('anchored',ordinal)]))
                              for j,ordinal in enumerate(order,1)))
        lo+=min(counts);hi+=max(counts)
    return dict(incompatible_lower=lo,incompatible_upper=hi,raw_coarse_keys=len(distinct),coarse_keys_with_different_values=sum(len(q)>1 for q in distinct.values()),shared_hypothesis_pairs=n,shared_peak_abs=err,shared_argmax_disagreements=diff,
                representation_pairs=nm,representation_peak_abs=lead,representation_argmax_disagreements=swaps)

import math
def attainable(ids,root):
    a=item(ids,root,9412);ex=item(ids,root,9414)
    sample={(r['domain'],r['seed'],tuple(r['schedule']),r['arm']):r for r in ex}
    check(len(ex)==len(sample)==864)
    decision_count=fallbacks=0;seen=set();ans={}
    for k,v in a['domains'].items():
        oracle={tuple(t['schedule']):t['upper_value']for t in v['oracle']}
        check(len(oracle)==27 and len(v['fits'])==8)
        b=[];u=[];o=[]
        for fit in v['fits']:
            check(len(fit['schedules'])==27)
            for s in fit['schedules']:
                h=tuple(s['schedule']);top=oracle[h]
                check(abs(s['probability']-1/27)<1.e-14 and top==s['oracle']);o.append(top)
                for arm,buf in [('B',b),('D',u)]:
                    ix=(k,fit['seed'],h,arm);r=sample[ix];seen.add(ix)
                    q=r['result'];reward=q['reward']-q['fee']
                    check(abs(reward-q['utility'])<1e-12 and abs(q['terminal_mass']-1)<1e-12)
                    check(abs(reward-s[arm]['utility'])<1e-12 and abs(reward-s[arm]['backward_alpha_utility'])<1e-12)
                    check(reward<=top+1e-12 and r['decisions_checked']==sum(r['action_histogram'].values()))
                    decision_count+=r['decisions_checked'];fallbacks+=r['guarded_fallbacks']
                    buf.append(reward)
        exposure=len(b);ub=math.fsum(o)/exposure
        base=math.fsum(b)/exposure;edited=math.fsum(u)/exposure
        ref=v['summary'];floor=ref['registered_mean_floor']
        check(abs(ub-base-ref['oracle_minus_B'])<1.e-12 and abs(edited-base-ref['D_minus_B'])<1e-12)
        ans[k]=dict(pairs=exposure,base=base,other=edited,public_history_oracle=ub,
            measured_delta=edited-base,headroom=ub-base,remaining=ub-edited,
            floor=floor,shortfall_even_at_oracle=floor-(ub-base),
            lower_count=sum(y<x-1e-12 for x,y in zip(b,u)),higher_count=sum(y>x+1e-12 for x,y in zip(b,u)))
    check(seen==set(sample))
    return dict(domains=ans,decision_count=decision_count,guarded_fallbacks=fallbacks)
def extra_report(ids,root):
    return dict(utility_ceiling=attainable(ids,root),checkpoint=checkpoints(ids,root),
                recurrence=power(ids,root),controls=controls(ids,root),numeric=agreement(ids,root))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('index',type=Path);p.add_argument('cache',type=Path)
    p.add_argument('--receipt',action='store_true')
    a=p.parse_args();ids=json.loads(a.index.read_text())
    out=replay(ids,a.cache,a.receipt)
    out.update(extra_report(ids,a.cache))
    print(json.dumps(out,sort_keys=True,indent=1))
