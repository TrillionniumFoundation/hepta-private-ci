# 独立参考与12 teacher /64 protect验收规范 V1

## 固定纯函数

reference_quantizer.js只定义createCellGateReferenceQuantizerV1，调用quantizeWord(wordHex, emptyPlainTrace)。输入是8位小写u32数值hex，不是host Float32转换；caller从已绑定LE原字节构造该word。结构不合法抛错；非有限和|z|>256返回valid=false及首类reason。它不能替caller把损坏来源/shape降格为parent fallback。

有效时原F32绝对值精确为U·2^-149：
subnormal U=f；normal U=(2^23+f)·2^(e−1)。
乘S=2^16后U/2^133。一次divmod得到q,r；2r大于分母或等于且q奇数时加1，最后施加sign。+0/-0均输出规范十进制0。域门先于shift，故U≤2^157、shift≤134、denominator=2^133、q≤2^24。没有不受控循环、浮点value解析、生产quantizer调用或精度自适应。

trace.result_ready指已经准备好输出；caller应在函数真正返回后另记returned。普通可信对象、同进程串行接口，不保证进程OOM/被终止时完整trace。常数和Math定义不构成已执行资格。

## 未来唯一独立验收

Root已授权冻结reference后作一次有界本地验证。只有旧固定AFFINE 86463B/1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316、原capsule42008B/77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8以及固定生产原结果94744B/e0fc386041e637dd8dd4b6f6ec034a8e4a6d4ff0297873141713150c226273f6可进入。需要另外冻结实际checker及资源，不能把本文件当已运行记录。

顺序是teacher12，protect_hidden32，parent_new32_hidden32，共76×128=9728原word。第三组是既有曝光开发数据，不是新64。

1. 核输入全SHA、capsule及三段/76行SHA；不读旧NPZ、不取模型。
2. 独立参考量化每个word一次。任何非法旧anchor应拒绝整轮构造；绝不删除、重选或调S/B/半径。
3. 对生产JSON的1536 teacher中心逐整数比较，并检查body signed32LE解码同值。生产没有输出64protect量化向量，禁止把其8192词称为“与生产输出逐词对照”；它们仅独立计算后用于距离验算。
4. 独立重算12×64=768完整BigInt/int距离、98304坐标差平方，逐项比较生产distance_rows；各行min与最低tie索引、12个floor(D/4)必须一致。
5. 验证7776 body完整SHA61ae99a3bbdfcab023833442ab3c9e2effd0cde38b4841c145db41a2661b8744、6144中心/96半径/1536原候选分段。候选段对固定3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7做SHA，禁止新RNE或相加patch。
6. 正常构造的定理预期是teacher12全route1、protect64全route0。可另外固定76个量化query、每次完整12球计算来验reader/闭球方向；若执行，另记912 query-distance对、116736 query坐标与350208个减/乘/加，不混入构造的768/98304/294912。可复用同一份独立量化，不伪报又量化9728词。
7. 记录所有失败与实际cost，不重试。输出所有768距离/12半径、body身份、全部76query结果（如果执行），保留输入/source pins。V8没有CPU/RSS时为null；本地只有实际外层/进程资源数据才能报告成本。禁止读new64 hidden/logits/结果、模型、tokenize、solver或native gate。

## 非数据依赖的手算边界

这些仅用于源码审阅，未执行也未另开suite：
00000000与80000000→0；00000001→0；
37000000对应scaled0.5→0，37000001略高于half→1；
37c00000对应scaled1.5→2，38200000对应scaled2.5→2；
负号位翻转时对应0/−1/−2/−2；
43800000→16777216，c3800000→−16777216；
43800001/c3800001超域；7f800000/7fc00001非有限。
Ri=0仍是闭球；Di=0不能改为1或舍弃中心。

本规范只规定有限旧锚点的独立整数验收。Native/full-head、总体保持、物理Cell部署以及未来query输入合法性仍是另行条件。
