# 固定解析文本候选的原 static15 管线复核

本版本只做同两条已曝光开发输入 P18_08、P31_06 的一次真实端到端前向复核。它以原 Direct after 为起点，唯一替换已经保存并通过独立 affine reference 的 T_weight(4,94,16) 与 T_bias(4,94)，共 6392 个 F64 词。原 23 块、kernel、I/A/V 六块、drive、critic 两块、beta 与原 source 字段逐字保持。新 text/actuator owner 必须重新依法绑定；critic 的115个参数词不变，其 actuator identity 按原 make_owner 重新绑定。这个身份变化不等于训练了 critic。

这里不生成新的参数，不调用 LP、训练、FD、参数 reverse、encoder 或 native C0，也不碰 N7 数据或记录。原 smooth provider 会按原实现同时返回输出余切；这些完整返回被保留，但不向参数传播。固定 mask15，不执行其余15个 subset、paid branch 或候选搜索。执行完整并不要求收益为正；8个字符与 reference 相符也不能代替完整文本 Lev、四模态 joint、含费 CE 的实际评价。

## 原始来源与新输入

DATA_BINDINGS.json 列出全部本地源副本及保存输入的完整 size/SHA。原 parent80 与 Direct12 个 payload 和两份原 manifest 共94件，逐字继承。代码采用原 Python3.14.4、NumPy2.3.5、相同 Python binary 和两个选定 NumPy 文件锁。运行时再记录实际加载的 NumPy/本任务源码及 native library；不声称提前锁了整个操作系统。

原 Direct after 来源为成功 normal 1a2b8ca3700-49c7-99e，原完整 ZIP 197206803 B、2134a4aa4ad26fbdd5e9190495127b04a4e94be462615922f78ce9874a9327b4；独立读回 normal 1a2b8d1841a-49c7-a14。两份实际 status/logs 及各完整 stdout/stderr 进入新 source 数据闭包，并在运行时逐字核 byte_hex/offset/EOF/size/seen/stored/sync/terminal。这些历史原件不被改写为本轮成功。

原 after NPZ 132796 B、072a7a6e20bc86d1b611ce1436de4746dbddffa11b2dd7abd6ed32fc0f03b04e；新 T_weight 为 48128 B、629ce574525ac887d0f8e1936c0cb03ebc6594d384d71dbf7011b715f5c17a35；T_bias 为 3008 B、38fd997e673250ac4961f9f0729a12ad714f2e07cc660ab348f810554852fbe7。只将这些真实保存词恢复为数组，不重复 analytic construction/reference 数值。

两个公开 packet、八对原 embedding 及原23/kernel 继续使用原 public binding 的实际路径和 hash。只复用原已曝光 Joint/Direct 的三个 export：EXPOSED_TARGET_RETURN、FIXED_TERMINAL_DEFINITION、原独立 readback RESULT。绑定信息在 vendor_direct/DEPENDENCIES.json；不读新 private descriptor/target，不复制或选择 N7。

reference 的7份实际控制原件（根进程记录/准入、源审、请求、两流及完整member manifest）另外逐字纳入，并与reference RESULT/全部8返回/两参数原字绑定。这是已完成的根控制局部参考进程，不改写成Hepta正常作业或原模型成功。首次metadata named返回内部共读27个固定文件，原字全保留；源码/静态准入的SHA读取另列支持工作，不声称27次都是模型调用。

本轮从一开始就是已曝光开发复核。source 数据中含旧结果和旧标签；新8-payload seal 只是本轮输出保全/同字 target reuse 门，不是盲测或首次项目级目标释放。

## 原128门与新8门

原 vendor_parent/research/mm4_direct.py 及 vendor_direct/direct_target_cache.py 原字不改。旧 Direct 每行16个 static subset，两个 row 共32 bundles、128 payload；历史的 two_closed_joint_generation_seals 仍只是旧 Joint 目标导出的来源。新 profile 不会把8填成128，也不会拿旧封口当本轮生成。

每行实际执行原 prepare_root、common_static 四个原 actuator，直接把真实 common output 绑定为 static_subset/action15。两行只调用原 emit/compose 两次，每次产生 T/I/A/V 四份真正 codec payload，总2 bundles/8 payload。

新 seal schema 为 ndu.direct-text.fixed-static15.generation-seal.v1；字段明确 bundles=2、payloads=8、mask=15。按完整 rows 图和 seal 原字分别保存、读回 typed 节点/字段/数组/别名、比对原 live graph，随后逐文件读取8个实际 payload。GENERATION_FULL_READBACK.json 的路径/bytes/SHA 与实际 durable receipt 一并形成闭包。fixed_targets.load_after_seal 及 score 的 target callback 都重核此新门。

fixed_targets.py 是独立新端口，只允许一次 kind=fixed_static15 reuse，保留旧 export 全来源/target law/固定标签/位置/数字码/终端 identity 校验。它不修改或调用旧128门。三份原 export 的完整 raw bytes 先记返回，再 JSON parse；三个 parse 返回同样先保存再继续。旧历史读取数原样记录，本轮单独记3次已曝光 export 文件读取、0次新的 private target source 文件读取。

## 真实前向与比较

原 base input、initial400、readout、head4 各做两次；原 text actuator 两次、numeric actuator 六次。static15 frame 绑定增加两个显式 named 边界。原 compose 两次、serialize八次；公开 packet 准入 decode八次、emit decode八次、hard reward decode八次，总24次 decode；visible check16次。

每个原函数完整返回均经原 Recorder 的 reserve→request ACK→进入→完整 return ACK，再由调用者核对。原 text/numeric 内部 prefix callback 原样保留；后续失败不抹掉较早返回。scoped codec hooks 与 scoped direct_live.call retention seam 在 finally 恢复，原数值函数源不改、参数与返回不变、无并发 numerical phase。

保存并对照全部752个 selected text logits 的 little-endian F64 原词；所有原 text tapes（含 products、partial sums、affine、scaled、完整 text 输出）与8个 reference 原记录完整保留。比较还绑定原 features、原 head、packet/state/composed identity、beta、位置与8个 firstmax 结果。6份 I/A/V 新实际 payload 必须等于原 Direct-after mask15 的完整 size/SHA；T 的两份新 payload 同时列出旧 after 对照，允许实际改变。

硬评价用原 exact_reward，保留2行4模态 exact Fraction 和 joint。费用用原 mm4_fees.policy/per_row，完整16项静态费向量保留，但只消费 static_total[15]；这是原费用 helper 的返回，不是16个输出搜索。每行先 exact joint − exact static15 fee，再按原入口转 F64 做一次 context CE。原固定 smooth terminal 两次 provider 加一次原 context CE，与原 after 的对应保存值并列。当前不是动态 recursive NDU，也不是新 hard codec 梯度。

## 固定调用与记录边界

COUNT_CONTRACT.json 是事前固定矩阵。成功路径201个 named 边界，402个 request/return 加56个额外 logical snapshot，合计458个完整 logical capture。每个 logical graph 可能由若干 typed fragments/CAS blobs组成；fragment/blob数量依原真实内容，单独实计，不冒称它们就是458。

admission2、public/old23/kernel65、after恢复及text替换23、费用3、真实端点78、已曝光exports6、保存reference读/parse/比较21、原smooth3。端点78中58为生成/验证、20为一次cache release、两个完整hard reward及inner codec、一次context CE。

此201是预注册的 Recorder 边界，非全部 Python 函数/指令。原 old23 restore 一次named返回内部有5个原子owner构造函数；对已有源/参数的验证、SHA、状态/frame identity、数组复制、graph检查、metadata IO不伪装额外 forward。原 actuator 内部工作另列579440乘、609264加、29824 tanh，其中T自身12784乘、12784加、744 firstmax比较。这不是整网络 IEEE 指令计数。

任一失败立即停止后续science；不能续跑余下call。超出phase max时原Recorder仍可能保留一个拒绝请求行，整个失败路径named请求上界202。硬capture上限4096只是故障/保全门，不是成功期望值。

## 持久化与内存

复用原27类 registry 和 mm4_typed Encoder/GraphView 全字节算法。新 fixed_evidence 仅实现专用 CAS 文件布局：每个独立snapshot重新读取当前数组全部原字；同帧对象别名由原seen规则保存，跨帧不以object id免读。内容命中只省重复文件；metadata保留 dtype/shape/order，raw缓存只读，64MiB有界。完整logical的所有原字文件、目录fsync、整文件读回成功后才返回durable ACK。

graph JSON外包装的part inventory显式恢复原ABI tuple；typed tuple/list/keys本身仍由原graph节点表达，未做类型降级。最终close逐个验证所有458图、重新读取所有已ACK blob和entry原字（不把cache当最终磁盘读回），才写完整readback/index/close。close metadata失败保留已ACK边界并令PROCESS/outer失败，存在CLOSE文件不能单独通过。

live graph与输入本身不是零内存。AS每进程2GiB、normal aggregate memory也为2GiB，后者可更早终止；没有成功时间或峰值保证。原返回图边界仍为1M节点/16M visits/depth128/512parts，每part节点4MiB、pool16MiB；raw缓存64MiB、最多2个GraphView part缓存和12bytes/node索引。完整数组不逐appearance复制后常驻；每次GraphView关闭释放索引和part缓存。最多7000个CAS blob、4096 entry、总blob原字1GiB、压缩记录含最终metadata512MiB。达到限额真实失败，不能裁剪数组或忽略尾图。

## 外层、预算与结果

新专属 ROG root 与唯一key在runtime_contract.py。source/publication/authorization全部create-only且完整sha准入后才可进科学child。作者只AST/compile；root审阅、发布、准备源码和唯一normal实际由root做。

whole science含最终typed读回240秒，childCPU软200/硬220；supervisor等待child300秒，再给normal到360秒。父在Popen前hard250仅为子继承兼容，Popen后自身soft30/hard35；不能先把父hard降35而让子要求220。正常父子CPU硬上界分别35与220，非宣称共同220；normal1CPU/nice15。两个进程AS2GiB，normal aggregate2GiB。源/输出初始free3GiB；每流8MiB、science ZIP768MiB、control ZIP64MiB、总成员12000、原目录2GiB。超限或终态不完整均不成功。

science tree含完整源、全部输入/返回/typed/CAS、payload、失败前缀。科学ZIP和control ZIP都按1MiB流逐member SHA/CRC/EOF/完整namespace读回；control ZIP只引用科学ZIP实际identity，不重复复制大science目录。最终OUTER_RECEIPT在两档之外，normal的完整真实status/logs/原request/START必须另与之联合准入。普通FILE_MANIFEST或marker的存在都不是终态成功。

本新wrapper尚无实际资格；旧纯typed/storage资格仅支持其逐字继承的组件范围。新增namespace/执行器必须经根审阅及本轮实际保存结果验证，不能把本地83个AST检查写成模型、codec或运行通过。
