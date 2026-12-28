# Desktop V5 投影接口独立源码同行审阅

## 1. 结论与严格范围

结论：**ADMIT_CONDITIONAL_SOURCE_ONLY_FOR_V5_F_AND_SAME_SOURCE_R**。所读六个修改的科学控制模块、两个外部安装/metadata 入口、原 F/R 算法及来源接口中，未发现尚未关闭的确定源码阻断。根可在真实安装、CONTROL 和运行环境准入通过后，按已经固定的两个新 V5 请求执行 F。

这不是 F/R 实际成功回执，也不是完整 encoder 训练或全 IEEE 图导数结论。审阅者没有导入候选模块，没有调用 normalizer、日志 classifier、builder、installer、模型、Torch、区间/FD、H 或科学入口。仅运行独立标准库文件/ZIP/JSON 身份检查与 AST/compile，不执行编译后的代码。

作者冻结科学 MF：`08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a`，8218 B；53 payload。科学 ZIP：150158 B / `224b6e3fad1e78153c52055b2328b5ccb4dc0efd963a83bd1e38d4c9f448221c`，54 成员。完整 DELIVERY ZIP：526945 B / `9e0f45d378f122f5d1e2b95c10ad96cca986fa752d3e70215c485553af082e4c`，108 成员。

本次独立元数据检查核同全部科学与 delivery 成员的完整字节、CRC/EOF、大小与 SHA，25 个科学 Python 和 2 个外部控制 Python 均仅 AST/compile 且无 warning。安装请求的完整 `args[-1]` 等于原 INSTALL_SOURCE，`stdin` 严格 base64 解码等于完整科学 ZIP。首次统一检查计 370 个逐项元数据断言。封存时再做的是原件复制与封包完整性检查，不是候选资格。

## 2. V4 失败事实与 V5 修改边界

两个旧 F：02 `1a2bcc66186-49c7-8bc1`，03 `1a2bcc6a205-49c7-8bd2`，均为 failed / exit 1 / complete / durable / 非 timeout。两份 RESULT 原字相同，1497 B / `6e92621354651c81a949ac9f312c197553d654cb07c2e03913d8e1ebb0fb64e8`，错误位于 `ep_readback.py` 的完整 before/after preparation 关系。

完整日志里的 1083 B Loading weights 显示是另一层观察，不能将失败解释为仅 stderr 门拒绝，更不能因为日志可分类就改成成功。本审读了两份完整原 normal、RESULT、RECEIPT；旧约 23 MB 科学 ZIP 在本审阅中未重新完整解包。因此不将 receipt 的归档自报扩称本审独立全档验收。

V4→V5 的科学集合是 40 个原字成员、6 个控制修改、2 个活跃准备入口移除、7 个新增来源/说明成员。原准备程序保存在 provenance。19 个 ep/helper/NDU pin 文件逐字不变；这包括 ep_projection、ep_readback、ep_replay、ep_replay_readback、ep_boundary 和 9 个 encoder helper。

新增科学工作属于新的 V5 root/key。旧两个失败 F 的已有计算成本和完整失败原件永久保留，不计作新 F 成功返回。

## 3. 环境记录表示修复的包含与等式

旧路径的 direct capture 保留 Python list；`Calls.keep` 调用继承的 `fresh_tensor_words`，把 list/tuple 递归投影为 tuple。`model_assets.files`、`missing` 的构造本来是 list。严格 `same` 区分 list 与 tuple，所以前后值即使字段与叶子字节全同，也会在类型处拒绝。这是本次能够从真实失败与原源码共同定位的确定表示问题。

V5 新函数 `metadata_capture_words` 的定义域仅为有限无环、深度不超过 256 的纯 metadata：None、精确 bool/int/float/str/bytes、list/tuple、字符串键 dict。它不接收 tensor，不做张量计算、JSON 往返、数值转换或任一字段排除；非该域明确拒绝。

设此映射为 N。对允许叶子 N 是恒等；对序列 N 递归返回 tuple；对 dict 保留所有键并递归值。按结构归纳，N(N(x))=N(x)。在该定义域，继承 `fresh_tensor_words` 的容器投影与 N 相同，因而 T(N(x))=N(x)。V5 在 `current_record` 返回前统一调用 N；直接 capture 得到 N(x)，经 Calls.keep 得到 T(N(x))，二者类型和值一致。

这并不证明环境实际没有变化。它只是消除不同记录途径的类型差；原完整比较仍会拒绝任一实际字节或字段变化。叶子 bytes 不改，float 不经过重新编码/计算，全部 before/after record 字段保留。源代码不尝试保留纯 metadata 共享对象的引用身份，这也不是本接口宣称的比较语义。

## 4. 准备来源与执行来源分离

复用的是已成功 V4 preparation `1a2bcb607c7-49c7-8869`，其原来源 MF 为 `026960b99e20e2b119a199a05901fd688774eaf6765454339e42415f5801c145`，完整 binding 是 1787 B / `384ca5b2517d9a290f1840133ded59aa521ad4e66d7a74761f046cb2cb922bbb`。它不被改写成 V5 准备。

新执行 root 是 `/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v5`；共享环境和 Python 仍在 V4 的 `shared_environment_v1/venv`。V5 分别记录 `preparation_source_manifest_sha256` 和 `execution_source_manifest_sha256`。当前 V5 MF、全部原 V4 源、实际原 prepare binding/normal/report/inventory/receipt/archive 全门保留。

每次 current_record 重新完整读取环境库存及资产：39 包、11 Transformers 源、15 模型资产、实际 Python 文件与 3.12.3/Linux/x86_64/little-endian 条件、完整目录/文件身份。库存比较并未删除时间、inode 等观察字段；若这些实际字段改变，仍按原合同失败。这不是放宽身份，亦不是 OS 只读挂载或资源预留。

两个原准备执行入口不再是 V5 可调 action；V5 没有新 pip、网络或模型复制入口。准备归档可采用完整成员复核或已固定完整 archive bytes 复核，均不凭模板声称成功。

## 5. 非空 stderr 语义与不能跨越的成功门

`completed_unit` 先调用完整 normal 准入，要求真实 success/exit 0、完整 durable 两流、正确请求/key/job；随后才调用 `unit_stderr_profile`。因此 classifier 不能挽救 failed F。

R 仍要求 stderr 为空。F 允许空流，或完整固定 1376 项 Loading weights 渲染：UTF-8、首 CR、唯一末 LF、有限帧数、每帧完整正则、十格字符条与计数一致、单调 count/elapsed、正确 0 初帧和 1376/100%/00:00 末帧。不允许额外 warning/traceback/ANSI/任意文本，也不截断或丢弃字节。

该语法来自两份已经观察到的旧日志格式；新运行的耗时/速率字符允许在明示边界内改变。它不是两旧日志原字白名单，也不是泛化地忽略所有 stderr。完整原流被保留并绑定 SHA；分类结果 `discarded_bytes=0`、`normal_success_inferred_from_progress=False`。

之后仍要求 stdout 精确对应原成功 receipt、归档大小/全部成员/完整源 before-after、RESULT 阶段/计数/零目标读取/零更新、FULL_TYPED_READBACK passed。任何失败均不能变成 completed-unit admission。

## 6. F/R 与真实共享 W 导数接口

F 的冻结数学仍是固定模型/tower，在真实共享投影权重 W 上保留四模态 preprojection hidden/mask、原 Linear 和 pool/norm/unit 返回。当前审阅不声称真正运行了任一新 F。

R 使用同一新 V5 F 的完整报告、ticket、journal 和源 MF。它不是把序列化 tensor 恢复为旧 autograd 图，而是四次新 Linear 加四次 pool，逐字比较完整 hidden 和五个 pool 字段，均同点后才用一组共享 W 执行一次 Torch VJP。该门含 norm>1e-12、无 clamp、完整 finite 输入/输出、W 未变、没有参数更新。

给定 pooled q=平均 W h，u=q/||q||，正常域内 dq 的 cotangent 为 `(I−u uᵀ) bar_u / ||q||`，共享 W 梯度是所有 token/模态的相应外积之和。代码通过真实 Torch 图计算这一有限固定塔链。F32→F64 取值提升与 F64 seed→F32 的实际舍入均另保全，不能称整个机器计算图可微。

每行 F：4 foundation forwards、12 边界调用、42 capture、44 frame。每个 R：4 projection replay、4 pool、1 shared-W VJP，9 边界调用、29 capture、29 frame；不重新运行 foundation。两行×五列为十个独立 R normal/cwd/key，不能把五列混成一个种子。

本 V5 策略是新 F 与新 R 同源，因此继承 reader 的 source 等号合法。先前设想的“旧 F/new R”分源补丁在这里不使用；尤其不能给旧 failed V4 ticket 配上新 R 来绕过该等号。

## 7. 同点 NDU 与后继消费者

原 samepoint `58b6b8de988f271dcb033c8bfeff6691a044492d196bde5658170118dcf19353` 比较 19 指定算法文件，并从实际 binding 准入 provider。V5 保持这 19 文件，故不需要重写原 samepoint 科学模块。但它仍需两份真正成功的新 F、实际 packet/输入身份、完整同点 NDU normal 和原 ACK/ticket。

`ep_boundary` 要求 cotangent 对应新 root.input_tape.identity、完整 `(1,4,768)` F64 embedding bar、正确 packet/F ticket/source、真实 durable 原 common-return ACK，并保持 `foundation_encoder_parameter_gradients=None`。row0→02、row1→03，列 J/H_T/H_I/H_A/H_V 不得错配。

原 `eg_replay_sum.aggregate_column` 对每列消费两份完整 R 结果，复核 F ticket、seed、W/shape、原 gradient bytes 和不同 journal。两行 cotangent 已含全局 objective 的 context 权重，所以按 F64 相加，不额外除 2。数学式为 `Σ_i D_W u_iᵀ bar_u_i`；这里只认证同点条件目标的固定塔投影链，硬 terminal/codec 改变后的完整目标改善仍须新实际输出验收。

**尚需另版的下游硬锁：**当前 shared-W V1R2 与 J-priority V1 中 `sw_contract.PROVIDER_SOURCE`、`sw_sources`/`sw_environment` 以及部署模板仍显式指向 V4 provider/路径。不能只换 ROOT_BINDING 假称通过。必须独立 V5 身份修订，保留原算法、两旧包、完整差分，并分别绑定新 F/R 执行源与真实 V4 准备来源。此项是后续 shared-W 部署条件，不阻当前 V5 F。

新 point/ten-R metadata helper 的完整新版不在本报告的独立批准范围；它须另按冻结原件审阅，不能由本次 F 源通过外推。

## 8. 两个外部控制入口与资源

INSTALL_SOURCE 全文及原正常请求已读。它只将固定 54 原 ZIP 成员 create-only 安装，已存在文件必须完整同字，检查 source 前后全字节与 25 AST。stdin 使用工具正式 `stdin` 字段；无候选 import/运行。180 秒 work、60 秒 close、绝对 240，normal 300；CPU120/150，AS1GiB。超时先锁定 close 再 raise，close 期限 hard `_exit(124)`；最终 stdout/flush 仍在期限内。

BUILD_FORWARD_METADATA 全文已读。它只承认固定384ca5/8869实际准备 binding、完整 V5 源和已保存两 packet/四模态输入 pins；create-only 写两个 intent 和正常 CONTROL 请求。它不验成实际 preparation success，也不发 H、不执行模型。完整实际环境/准备门仍由 DESKTOP_ENTRY 先于模型导入执行。输出以 fsync 文件、父目录同步和原字读回保全。

科学单 F/R：1200 秒 work+180 close，CPU1260/1320，AS16GiB，96MiB归档；normal1440秒/单核quota100/nice15。02/03分别从初始允许集合选第一/第二核心，不声称独占核心。若平台不提供两个允许核心，会明确拒绝，而非暗中放宽。

CONTROL 的错误分支同时清 success；科学和安装的绝对 close 期限不可被清理延长。无法完成封口时只保证既有 durable 前缀，不承诺最终 ZIP/receipt 一定存在。这些预算是执行上限，不是预报耗时/内存或成功。

## 9. 最终执行前置条件

1. 完整安装 normal 和原 source materialization 成功；两 intent/CONTROL 来源、全文件 pins 精确匹配本冻结版本。
2. 实际旧 V4 preparation 保持完整原件、库存、解释器、包/源/资产门通过；不是用 V4 failed F 证明环境成功。
3. 两个新 F 真实 terminal success0、完整原流、归档/source/typed 检查通过后，才发布可供同点 NDU 的 F ticket。
4. NDU 同点计算的真实 common-return、五列种子、十个 R 各自原 normal 和完整 gradient 所属关系均单独准入。
5. 共享 W 更新及新全端点 J/四 H 验收继续需要独立 V5 consumer 版本和实际新图，不以本次源审或条件伴随代替。

未发现需要修改本 V5 冻结 science/source 的确定问题；报告不将未知实际槽填为 PASS，不要求重跑任一旧失败 F。
