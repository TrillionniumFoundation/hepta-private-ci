# EPIC16 P → assembly.v2 输入适配独立静审

结论：PASS_STATIC_WITH_REAL_ASSEMBLY_AND_PARENT_ADMISSION_REQUIRED。本范围未发现阻断。
没有执行候选、AST/import、媒体解码、哈希大型输入、网络、H或ref操作；没有完整媒体或bank的实际接受结果。

## 绑定原件

| 对象 | Git blob |
|---|---|
| 新P，338行/22278B | 99a06b8ee361fb7434aea05c33ac613fe3efeb9e |
| 新五源闭包 | 7aad08bde0031f09cec153380542204bd52ccd8b |
| 精确替换说明 | a590f982f05821fb779dbfb56853620dc429f57c |
| 新协议，56行 | c6e5dc373c8dd8f1d13a8ca991158b3e64a49783 |
| 未绑定计划，114行 | 8cf36afdcb820351f323797e913b49c6d226e32f |
| 原P，176行 | 564291c07037c35d0d3ec68b68c1d516a5631c64 |
| 原五源闭包 | f2458b87f26bd76ca66314166364bca6a91dbf3a |
| 声明的assembler源，564行 | 6f37bcaa341c9bfe331e215e1336d821410cb1b3 |

新P SHA256为18f0c02b087b5859ea060dbf2b03ddf8b1449701f3f8ef52993ffcf6e96daede；
新闭包SHA256为e5f10cdbf1faf11e0661bc0af3ac60ade8ca363920eea0d2fb2624aacb8c676c。
候选均从Git读取实际完整原字；新P、协议、计划及assembler输出/来源函数已全文静读。
六处替换各唯一命中，插入所列assembly_inputs函数后，纯文本重放精确得到完整新P。
四个support/media/encode/codec identity records与旧闭包逐项相同；没有借静审重算科学结果。

## 源码与原来源接口

1. 新P只接受固定assembly_epic16_02与明确assembly.v2 source/plan身份，
   collection=epic16、完整16对象及1956384776B、无model recovery或旧文件修改。
2. 外部固定receipt/status SHA与job须齐全；解析要求正常成功终态、完整durable输出，
   stdout seen/stored等于assembly receipt长度且stderr为空。该检查不是服务数字签名验证；
   正常H来源及ROOT事前独立绑定仍是前提，不能用任意success JSON自认证。
3. 复读assembler的save/terminal/load_prefix/load_phases/assemble_object/main：
   evidence含source/helper/binding/phase原件及objects/NN.json；plan.reference含三身份及原路径，
   summary的record_identity、final_disk_identity、ordered_provenance与P读取字段相容。
4. prefix仍对应原失败GET及实际verify_01独立记录，不把局部prefix称完整原视频。
   11个phase10–20保留真实终态；173个EPIC extent均要求complete和盘身份一致，
   集合与固定plan相同，模型专用e052替换不能进入EPIC分支。
5. 对象ID、URL、publisher MD5、原计划大小、完整有序区间及源记录相互绑定；
   每段起点接前游标，最终恰覆盖文件。媒体命名空间恰16个原ID的MP4。
6. decoder调用前后各完整读取视频，核SHA256、publisher MD5及长度；
   metadata保原字、4MiB有界、末端再读。稳定快照不承诺跨时段不可变lease。

## 数值与actor信息边界

原extract、packet构造、targets/damage、decode ABI及16顺序未变；
原目标合同2e045f18b4221908e2aed324526cf4a88316e720不被新transport重定义。
encode_epic64.py仍22249997742a955bb436b7a5866dda7aed898759；其入口只依赖成功P的
媒体manifest/result及新source closure，从未依赖旧get_receipt字段。
新P result schema与新增assembly来源字段不要求改64forward主体或actor输入。
固定hash与记录绑定不能扩大成自然caption真实性、信息充分性或神经质量保证。

## 资源、保存与未闭合项

P仍4MiB、最多152件；逐件cap和3699424B。新增完整status及身份索引另记，
没有声称全部173个源记录正文都重复包含于P输出；原transport/assembly归档仍须保留。
E原295件/8MiB及64模型调用、32vision/16audio/64language不变。
P前后全视频读取共3912769552B；新增metadata核验也计入原窗口，未作耗时保证。
P/E正常父资源准入、全部视频/模型、真实job/status/hash和首次执行仍待ROOT。
任何超时、缺件、解码/PTS拒绝、输出超限须保留失败前缀，不换样本或放宽目标。
本peer未运行first12、P、E或神经训练，没有预先宣称其将来成功。
