# 固定Hepta Cell整数门：单次V8构造合同 V1

## 状态与调用

本包只有源码/文档/身份，未编译或调用生产factory/constructor；未执行F32解码、量化、距离、半径、模型、分词器、solver或云。旧规则/输入/证明仍是先前tree04e0551c5d423bba803247ad86900c438d422f8e原字节，Root已先于新64揭盲发布到6b3a5c9a147a8da05e23883e0dad0291989ae8a4。本源没有新64参数、读取函数或调参分支。

唯一API：

createCellGateConstructorV8().construct(
  {affine_json, patch_base64, rules_json, identities_json},
  emptyTrace
)

四字段不得增删。三个JSON参数必须是原UTF8文本；patch是原1536B候选的canonical base64，不能由数组再cast或重新解算。函数定义顶层没有factory调用、数值执行、clock、文件、网络、进程或动态import。每factory只准一次construct，失败也消耗它；Root只授权一次factory/construct时才执行。合法emptyTrace以外的入口合同错误可直接抛出，不假称有完整结果。

## 固定输入与真实schema

- AFFINE_INPUT_V1.json 86463B，SHA1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316。
- RULES_V1.json 2391B，SHA4d408add4bf6764dd6daeea5272c6fe1ca68f3900f3ee6f39b815ea152acad01。
- INPUT_IDENTITIES_V1.json 14501B，SHAb90e6a16ac2c2a52c50eedeec90ebf9e0db13ebe2a0cf0ac3dbf71e4b5d956b2。
- candidate patch1536B，SHA3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7。
- capsule42008B，SHA77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8。

程序先UTF8/SHA核原JSON，再JSON.parse；这不是可接受任意未固定JSON的通用解析器。固定原件已作原schema/duplicate审阅；任何字节改动都会先拒绝。源码显式检查 pft.exact-affine.actual-reuse-input.v1、source_audit_accepted=true、row IDs=[0,2502,4797]、capsule六段及原三份选段metadata完全相等。三选段分别teacher_hidden(0/6144)、protect_hidden(6144/16384)、parent_new32_hidden(25624/16384)，整段和76行SHA逐项核对。

原capsule中旧KL rows不用作W1。原checkpoint、完整head、旧native88 margin/EOS证据只作为原INPUT_IDENTITIES内的条件来源；本次不重读checkpoint或重复模型验证。新64旧结果未作为输入。

## 精确数值实现与成本

科学量全为BigInt：u32 raw组合、指数/尾数/符号、RNE商余数、坐标差、平方、累加、min与半径整除。Number只用于有界索引/数组字节/base64/SHA256字运算、trace整数计数及metadata比较；没有Number/float坐标或距离，没有Math.round或浮点乘S。所有byte到BigInt转换均从0..255开始。

RNE按已冻规则：正常M=2^23+f、shift=e−134；域先拒绝abs>256，故左移≤1。右移n≥25为0，n1..24完整商余half-even；subnormal均0；最后加符号，±0为0。任何旧anchor非法整轮拒绝，不删除或替代。源完整保存第一次非法坐标/原word/角色和当时计数。

有效构造上界/实际必须相符的数量：

- 76向量，9728个F32词，38912次原字节到BigInt转换。
- 量化每词静态至多60个已命名BigInt primitive；qop每次记attempted/returned和kind。成功上界583680，全局cap600000。常量域检查、loop、条件布尔和元数据管理不冒充已被该项完整计数。
- 12×64距离，98304坐标；明确减/乘/加各98304次，总294912，单独cap300000。
- 756次最小值比较，平局取最早保护索引；12次正整数除4。
- 每个坐标检查差≤2^25、平方≤2^50、累计≤2^57；这些值均适合signed64，运行使用BigInt。此结论不声称已经验证某个HIA/native实现。
- 同一次构造只完成这768距离，不另跑76个旧query。teacher取候选/旧保护取父由已证明D_i>R_i与self distance0推得。

成功85次SHA、原payload232499B：3文本103355B＋capsule42008＋patch1536＋3段38912＋76行38912＋body7776。SHA内部补位、轮运算、UTF8/base64、JSON、字符串和数组管理另外存在；不能把294912当总指令或总成本。

全部D_i>0才能构造Ri=floor(D_i/4)。任何0碰撞在计算并保留全部768距离后整轮拒绝；不改divisor、不删除中心、不看新64。Ri可0。多个球共用同W1，不叠加patch。

## 输出与失败留存

返回 {result,trace}。正常result完整含76锚点身份、768个十进制距离、12个D/nearest/R、12×128中心十进制、数值体SHA和完整base64、原证据来源及条件范围。trace包含所有attempted/returned、量化分支、最大距离bit、serialization计数。所有科学大整数以canonical十进制字符串返回，不进行JSON浮点往返。

body为原规则7776B：中心1536×signed32LE6144B（BigInt.asUintN(32)再逐byte），12×u64LE半径96B，原patch1536B逐byte拷贝。integer序列化6240B，patch拷贝1536B，base64长度10368。没有重取整已有权重。

普通拒绝/异常转为result.rejected/failed并保留已完成anchors、完整或部分distance rows、trace和受限错误code/detail。没有自动retry。最终完整JSON实际检查≤262144B；该门若自身失败、进程终止或宿主中断，Root须保留真实异常/未知，不能伪造completed。静态固定payload量在此界内：距离768×至多18位、中心1536×至多9位、固定76身份及12半径，加7776B数值体base64，全部受固定维度约束。

Root必须在唯一实际后立即保存完整JSON、原源、4输入身份、源码前后SHA、body原字节及原工具终态。body若由base64做byte-only恢复，必须核7776B/返回SHA；这不是再次构造或cast。当前不预填任何实际bodySHA、半径或成功断言。

## 运行位置与资源诚实性

预定可用入口为本会话functions.exec中的标准V8，不是本地Python、Kaggle或Colab，不继承CPU30s/AS256MiB的Python内核限额。其数学工作有上述有限循环/操作cap；CPU时间、RSS不可观测，结果固定null。Root可在一次调用外用Date.now记录墙钟观察，并保存工具elapsed；二者不是CPU，也不作速度比/benchmark。宿主仍可能中断，留存不保证无条件成功。

此前Python三源只是未执行准备稿，尚未构成这次V8实际的一部分。不能为恢复它而重复构造、增加旧suite或重启任何UNKNOWN。V8若完成，只计一次新整数构造；原模型、旧科学、旧controls重跑均0。

## 后续重放与原生范围

本V8包只交付旧锚点构造，不能代替新64模型或门控模型。后续必须在原retention64全部完成并固定archive/outer/64token/同hidden与两侧完整logit SHA后，另行准入预冻结规则的分支字节重放；negative保持门必须保留，不改半径。该重放仍不证明真实门控模块的full50304-row head图与原计算图相同。

新query非法取父只规定路由，不保证父在非法h上的输出有限。完整body/head、native求值图、cache/decoderstate、恢复和4EOS递归前提沿原完整证明。7776B仅中心/半径/共享patch，不含规则/源码/证据/父head、复制head内存或I/O；不宣称总体知识保持、加速、分布泛化或foundation完成。
