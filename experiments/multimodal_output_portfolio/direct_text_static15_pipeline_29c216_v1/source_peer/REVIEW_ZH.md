# 固定 static15 文本候选的独立源码审阅

## 结论与固定身份

在本报告列明的源码、保存输入和执行接口范围内，未发现确定的执行／数学接线阻断。这个结论是静态同行审阅，不是新 CAS 保全器或新完整流水线的实际资格，更不是两行结果已经改善的声明。审阅没有导入候选，没有调用模型、codec、native、参考计算、目标读取、H 或 Git。

固定作者目录是 `/workspace/scratch/29c21622cfa1/runtime_hia_direct_text_pipeline_v1`。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| `HANDOFF.json` | 8355 | `d5821c697d7e28dacd8e568c08b0a6e6a71fb791e5f5d3511a4b2f2c9fc644d8` |
| `source/SOURCE_MANIFEST.json` | 22999 | `9f9734f3287a0662106cb2609be120c394e6358fcd448679ee22463a65bc11cc` |
| `SOURCE.original.zip` | 530266 | `03b700d1f6ac108433d1655bbff43e019c9d229bc9126b907f839ced7d0f9d54` |
| `SOURCE_PACKET.json` | 2852457 | `dad41363fcab1c323b2583e25ff5c382eb98ccb2d33adcbfcee4b497cb48d14d` |
| `metadata/PREPARE_SOURCE.py` | 10352 | `cfae3595e92c4137387214c03c772a09996ca765ed0835d755d2e9c0d096a5cf` |

11 个新 Python 和安装器均全文读过。继承依赖按实际活动路径读取：原 Recorder、分片 Encoder／GraphView、原 input／owner 恢复、执行和 actuator 的前向片、原 static128 门、费用、codec 接线、固定平滑 terminal 和 Direct 前向。未把未重读的旧反向／训练／native 代码算作本次完整语义审阅。精确文件及范围见 `SEMANTIC_READ_LIST.json`。

## 完整身份和保存输入

独立只读检查器 `verify_metadata.py` 仅使用标准库读原件、计算身份、解析 JSON／NPY 头、核 ZIP 和 AST。唯一此次检查退出 0，0.771800784 秒，stdout175 字节、stderr0；完成1279项身份／结构／计数关系检查。该数目不是1279个实验。原请求、完整流和进程结果均保留。

检查内容包括148个 manifest 成员及 manifest 本身，共149件，源总字节2119540；83个 Python 的 AST／compile-only；源包、gzip及完整149成员 ZIP 与磁盘逐字相等。ZIP成员全部读到EOF，校验CRC、SHA及命名空间，无重复或遗漏。

parent80和Direct12原件及两份原 manifest 共94件，均与其嵌套 manifest 和独立原路径逐字相符；94个原路径此次都存在。`DATA_BINDINGS` 的30件和另7份参考进程控制共37个保存输入，与源 manifest、各自原 pin 和文件命名空间一致。原 after NPZ 的11数组头／shape／dtype／原字 SHA 独立核对，没有重做任何网络或梯度。

两份旧正常作业保持自己的身份：Direct训练 `1a2b8ca3700-49c7-99e`，独立读回 `1a2b8d1841a-49c7-a14`。它们的 status、两流 offset/EOF、完整 hex 原字、持久／截断标记和最后返回已核。原科学 archive197206803字节／`2134a4aa4ad26fbdd5e9190495127b04a4e94be462615922f78ce9874a9327b4` 与旧独立结果3333字节／`8e463379ccf3bccee4dacd454debb2c758c7ef71a940083175b049969febfdf1`的绑定一致。本次未重读该197MB大档，采用其冻结的旧独立读回来源，不能把本次源审称为新完整旧档验收。

另7件是原本地参考子进程的 request/process/stdout/stderr/source-admission/root-admission/manifest，不是假造的新 Hepta normal。它们与8份94类完整返回、38成员原 manifest、参考参数和参考结果相符。检查器只核保存返回结构和字节，不重算94类参考。新一次实际流水线仍须自行产生并核出752个原F64 logit词。

27种 typed 类的注册字段顺序与实际 AST 注解逐项相等，16份 registry 原源码 pin 也同字；没有用字典重建丢失 dataclass 类型、property 或 tuple/list 语义。

## 真实前向、owner 和收费

这个候选使用原 P18_08/P31_06 两个已曝光 development 例。它既不是N7，也不是新的 IID／未见测试。候选 T 参数源自已成功的监督解析构造，保存参考文件本身也含已曝光标签，因此新门不能解释为首次盲测。

`fixed_checkpoint.restore_candidate` 先核旧 after 的11块，再核完整旧23块 base、kernel和参数来源。新 T_weight(4,94,16)与T_bias(4,94)共6392词，只从固定两份原 F64 文件恢复。非T九块、base23、kernel、beta和原 owner-source 身份保持；critic只有actuator identity重绑，其115词不变且没有critic前向。恢复后和流水线末尾均核冻结词。此流程不是训练或再次解析构造。

`fixed_static15._fixed_frame` 从真实 prepare_root→common_static 的四个实际 residual 结果取全部四模态，使用原 `_new_output`/`_frame` 和原 emit/codec。它不循环16个静态子集、不调用actor/kernel/q_step/C0。两行各一份mask15，共2 bundles／8原始载荷；T的实际输出经过原text emission验证，I/A/V的六份完整原载荷必须与旧Direct-after SHA相同。752个新logit原F64词还必须与8份固定原参考逐词相等；不允许拿参考返回替代真实前向。

费用调用的是继承的 `mm4_fees.policy/per_row`。每行 mask15 收 `6 PRICE + 原F64 emit字 + setup + 该行visible-copy费 + 原extra-root字 + 四个modal价格`，同一个 `static_total[15]` 同时用于硬值和平滑值。两行visible数可以不同，所以没有错误要求两个费用数值相等。硬 joint reward 是原 exact_reward 的 Fraction，减该行完整 static15 Fraction 后才转换F64并进入原 context CE。平滑 terminal 则保留原函数和源身份，返回2份输出梯度，但没有参数反向、FD或硬codec导数。

这里只计算固定mask15的原费问题。返回费用不等于把全部离线训练、保全I/O或硬件时间重新定价；这些工作在实际资源账另报。新结果也不能被描述为独立再训练的强Direct最优，或从两例推断泛化。

## 新8载荷门与旧128载荷门

继承 `vendor_parent/research/mm4_direct.py` 的 `close_generation/verify_closed` 原来要求32 bundles／128载荷，文件与其原 manifest 完全不变；它不在本入口被调用。新的 `fixed_targets.patch` 明确给出单次fixed_static15接口，而不是把旧128门暗中放宽。

实际新门的顺序由源码保证：

1. `fixed_static15.generate` 完成两行真实root/common/static15和8个原codec输出，各载荷独占写、文件与目录fsync，再完整读回比字节。
2. 完整两行图和cohort seal进入 `Retention.snapshot`。每个图分片／raw blob在写入及读回后才可进入entry；entry也写入、fsync、全字读回后才返回含sequence和SHA的durable ACK。
3. `readback_prefix` 完整验证截至seal的每个typed图；`compare_entry` 将保存图与活对象逐类型／原词比较；八份payload又完整读回，随后 `GENERATION_FULL_READBACK.json` 独占写入并读回。
4. 真实752词／旧IAV比较先保全返回再assert。`fixed_targets.load_after_seal` 再调用 `verify_closed`，核图、ACK、seal、完整读回证明及八份实际文件，保存export gate receipt后，才进入三个旧export的read/parse循环。
5. cache release时仍再次调用新 `verify_closed`，只允许单次fixed_static15消费且不接受旧joint seal或重复seal。

因此当前源码的门覆盖新实际8payload＋完整typed图＋ACK，且发生在本次三个旧export正文读取之前。它并未声称旧标签历史未曝光，也不复用旧128payload封口冒充新8输出。

三个外部旧export各有请求、完整raw返回和parsed返回，原 target-law、terminal来源、两行observation、固定missing positions/labels、canonical decoded target artifact和原两joint seal都按原ABI检查；没有重新alignment、打开原private源或目标媒体。实际raw数据本次审阅未远端打开。

## 计数、资源和失败前缀

成功命名调用按阶段为 admission2、public_restore65、owner_restore_and_replace23、fees3、fixed_endpoint78、exposed_exports6、saved_reference_comparison21、original_smooth_forward3，合201。endpoint78分生成58与硬评分20；生成58包括prepare_root12、actuator＋validate16、fixed frame2、compose/serialize/decode/visible26、text verify2。201次每次保存request和return，共402，再加56个额外完整快照等于458 logical captures。分片文件和blob数与逻辑记录数分开。

残差工作由真实循环直接推得：两行 numeric missing总29824；numeric乘法19倍、加法20倍，另T8slot各1598乘／加，所以579440乘、609264加、29824tanh；T首最大比较744，完整输出词752。原网络内部其它算术不伪计为零，合同明确这些数字只是 residual 部分。输入decode8、生成decode8、评分decode8共24。所有这些是执行前期望；本审阅未取得本新profile的实际201／458成功结果。

CAS用新owned目录：4096 logical、7000 blobs、单raw16MiB、raw唯一字节1GiB、压缩记录512MiB、读缓存64MiB；图自身沿原Encoder/GraphView域。没有跨capture object-id缓存。close最终对所有blob禁缓存再读、全部entry再读，并持久写完整readback/index/close三件；失败保留pending未ACK和已ACK前沿，不把“算完”当成“持久”。这是新的存储适配，旧pure storage资格不能替它证明速度、内存或此次实际成功。上限超出时应按原合同失败，不放宽。

子进程整段科学与读回wall240秒、CPU200/220，外层wait300、normal360秒，1CPU和aggregate2GiB；Popen前父hard250，子降hard220后父独立降hard35，解决父子硬限额继承冲突。归档为流式完整SHA/CRC/EOF，science上限768MiB，控制档64MiB，两个档不重复嵌入科学树。此合同并不保证一定在限额内完成。

`run_fixed` 把实际201 ledger、458 ACK、source/env before-after、PROCESS/RESULT、最终close与full typed读回联结；外层独立核child正常退出、完整两流、零stderr、每条request/return receipt指向index。最终成功还必须两archive完整验证、无任何finalization错误、外部正常作业终态和完整流；单个RESULT或CLOSE文件不能单独准入。失败返回和图先保存再assert；失败录入独立prefix/ABORT，旧scientific资料不改。

## 安装、22个外部路径及下一真实门

安装器与其normal请求原字一致，stdin的907785字节恰含固定preparer和gzip；解压包SHA、149成员、总大小及命名空间先核。它只在独立 `/home/qian-qi/work/ndu-direct-text-static15-29c21622-20261227-v1` 下create-only写源，AST/compile83件、原字回读、静态完整ZIP，**不import候选，不读22个科学依赖，不调用科学**。正常cwd `/home/qian-qi` 与要求已存在的owned安装parent `/home/qian-qi/work` 是两个不同字段，均与实际源一致。

`EXTERNAL_INPUT_MAP.json` 按冻结合同列出22项完整原路径／字节／SHA：8 observed、8 embedding、1完整旧owner、1kernel、1public运输证明、3旧export。它是可复核路径表，**不是远端存在性或内容读取成功证明**。根应按已有实际正常证据验证这些原件可用，再填真实publication/authorization；本peer没有发H来替根做该步。

模板的publication_verified和execution_authorized均false，commit和实际控制SHA仍需根填。根若决定执行，应先发布冻结源，完成单独source-only安装normal的完整源/AST/ZIP准入，再用唯一既定science key、相同root和固定预算启动；未知START只恢复同key，不换key重发。实际结果须完整保留两已曝光行全部输出、正／负质量差、原费用、所有typed/ACK和最终normal，不把passed解释为候选获胜。

## 审阅状态

本审阅支持根对这份固定source-only候选继续独立决定发布／源准备；没有要求修改冻结source。仍开放的只是明确的实际门：22原件可用、环境同字、source-only normal、首次新CAS和流水线在固定限额内真实完成，以及其完整结果独立验收。未加入新的资格矩阵，未执行任何被审模块。
