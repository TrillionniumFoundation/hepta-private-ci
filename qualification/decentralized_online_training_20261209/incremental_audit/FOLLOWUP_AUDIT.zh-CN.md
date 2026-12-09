# 2026-12-09 后续增量审计

本文件只覆盖本轮初始快照之后的可见增量。观察、源码推断、独立复核和本轮执行分别记录。

## 1. 分支变化

Hepta 从 7,576 增至 7,578 heads：本轮自己的证据分支及新增 WAL/selector 集成分支。main 仍为 494689d10dde0883f9140b9ed6c42f1c97833fac，HIA 名称分支仍为 300。Cell v9 检查点由 3b62c49a46dde34834254c88ebb31b20a4383f83 前移至 4b5c1821b56c4a9aa7bcde3adf92623149e88559。

Chain 从 174 增至 175 heads，新增本轮 mixture 分支；main 仍为 59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88。feature/chain-hia-native 从 756a624131304e07d4b4e9aebe5ebf1d09762aa3 前移至 8bb9f3813ec985a4bbc64e5498fc5065e63115a9。

## 2. v9 新增的真实学习机制证据

固定来源：[v9 增量](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/3b62c49a46dde34834254c88ebb31b20a4383f83...4b5c1821b56c4a9aa7bcde3adf92623149e88559)。

F3D-NATIVE-SIX-PLUS-FOUR-APPLICATION-RESULT.json 保留十条原生命令的原始终态，全部 exit 0。其 source 为 f3d19a7ee55df3010789fe8097fd75a7847f5819；这是未被本轮重新执行的既有研究证据。

第一段使用冻结 Qwen 特征，1 条实际选中事件进行 4 次读出梯度更新。报告 BCE 从 0.6931471805599453 降至 0.048207823590594126，冷恢复原件字节一致，实际学得分数进入后续行为分布。encoder 权重未更新，qualified_risk、task_utility_improvement 均没有数值；独立科学样本数为 0。

第二段从真实 gen2 父参数继续，保留旧事件并加入 1 条此前已经发生的新事件，共 2 行、增广维度 1025、精确行秩 2、可训练标量 1025。又完成 4 次读出更新，gen3 参数改变且整件冷恢复一致。重复梯度步数不能计作新用户轨迹；两条行也不能支持总体泛化结论。

两组 generation 配对中，一组实际错误差 0，另一组 −1。但两代用了不同 OS 随机字；以同一个字描述两代选择时，两组都没有观察到动作差异。故原报告没有将实际 −1 归因为 generation 的因果收益。这是正确的限制。没有执行未选程序的反事实标签，不能补造该标签。

### 端到端时间的条件上界

原十命令序列 wall = 445.732234103 秒。第一段 measurements.elapsed_nanos 对应区间为 0.085953710 秒；第二段 numerical_progress.elapsed_nanos 对应区间为 0.193183082 秒。这两个字段的计时口径不同；第一段另有 original_numerical_progress.elapsed_nanos = 0.120232739 秒。因此只能说所选两个记录区间合计 0.279136792 秒、占原序列约 0.0626243%，不能将合计视为完整训练或完整反向传播耗时。

若唯一改变是将这两个已记录区间的耗时降为零，所有其他工作和结果相同，理想加速上界为：

S = 445.732234103 / (445.732234103 − 0.279136792) = 1.0006266356518454。

这个反事实上界只适用于该具体研究序列和这两个计时间隔；不等同于完整 BP 的耗时占比，也不能外推到长时间 backbone 训练。它显示这条路径的主要成本位于其他环节：TRAIN 命令约 64.20 秒，SELECTED-CONTINUE 约 72.39 秒；后者 runtime preparation 约 60.91 秒。未来采用常驻进程或缓存时必须重新测量相同工作量的全成本，不能把准备开销静默删除。

## 3. 角色派发与成本边界

Typed PredictionSimulation 补包报告两个真实 HCSN 数值调用、两个原读出、一个额外审计读出，原生产 SparseConfig 为 width 5、top_k 1。概率占首坐标，其余四维为声明的零填充；训练首行的重放不是新样本。原 75 个独立确认样本 Brier 约 0.2748，性能门仍未通过。

本轮独立下载补包并检查 38 个索引成员，全 bytes/SHA256 相符。其已知独占 CPU 下界为 19.427945062 秒，共享依赖重建 CPU 89.788253 秒另计一次；初始探测、失败准备、RPC 等仍有未计成本。因此不能把 19.43 秒称为完整端到端成本。

新的 verification skill 编译记录报告 exact source 7b03283138e83ef9b6cb303a9484ea6d881d5a8b、binary SHA 5fd1c83f9827a792ec88474df5f8aa84b0116c8485f3ca22ab702af10b8fb126、构建 exit 0。该记录 model_calls=0、owner_effects=0，单凭构建不新增跨角色任务收益证据。

原生学习 runtime f3d 与 Cell source 6f88 的 ancestry 记录显示双方都不是对方祖先，共同基线 ff4c97204c76e87974c913ef6dcc5b47cd1bef53。不能把分别完成的模块叙述成已经在同一集成运行时验证完毕。

## 4. 新保留的整套资格失败

下载 Hepta-50d-Full-Suite-Failed-Originals-20261209-v2.zip，whole SHA ddeb0284185dd93008f20753c9508ba23c48bb02783ab38322a5c8f75267df42；独立校验全部 56 个索引文件，结果一致。

它绑定 source 50d54d5c9177cd28b3a7c406908103e7a74bd3e0。实际 just test 的 1239 个已运行项目为：1203 passed、5 failed、31 timed out；另有 39 skipped。exit 100，测试 wall 1865.114962001 秒；完整 gate wall 2280.808595872 秒。core gate 失败，后续 cli/held/model_binding 没有资格结果。此前同 source 的 6 项集中诊断通过，不覆盖本次 36 个未通过项目。

原始五个失败分别为：

| 测试 | 原始失败 |
|---|---|
| real_agentd_final_use_revalidation_rejects_concurrent_tombstone | 读取 owner cut 的 control request 24 超时，结果 unknown |
| five_running_agents_share_only_with_the_explicit_consumer | 等待 turn/completed 超时 |
| running_consumer_observes_owner_control_grant_and_revoke_without_restart | consumer turn/completed 超时 |
| five_real_agentd_processes_roll_one_agent_without_stopping_peers | mock 预期 4 请求，实际 0 |
| callback_overrun_retains_outcome_and_never_claims_no_work | shared Replay acquisition deadline，未进入被测 callback |

本轮从原 Linux 工作树读到 memory 测试及 consumer 的完整源码，SHA 与归档 source-before 相同。callback 测试把 acquisition 和 callback 共同限制在 1 秒，原失败发生在 acquisition，不能把它解释为 callback 执行后结果遗失。也不能据此将失败改成通过。

31 个超时中包含 shutdown_grace_cannot_be_zero_or_unbounded。其精确源码只构造取消 token 并检查两个非法 Duration；构造器在该分支直接返回错误，无 await 或文件 I/O。因此至少需要将进程启动、调度、装载/资源环境与业务逻辑分开诊断；该源码观察不是已经证明系统资源是全部失败的唯一原因。

原 source 当前在 desktop 工作树可读；原 memory/agentd 测试二进制原位置已不能读取。未用新的二进制或提高期限冒充原 gate 通过，未重跑整套测试或修改生产 TTL。这一整套集成资格仍开放。

## 5. WAL/selector 新分支

新 head e5df1cfdcce3f353cc8b62b14552865c1d1f9855 相对先前 rollup 4858ac2cd940c642180a6da667764343ce9cc169 为 diverged（ahead 3、behind 755），不能当作 rollup 已包含的新进度。

本轮审了三个完整文件差异：StructuredData 的新 admission 验证 RFC 6901 ~0/~1 转义，保留历史 Wire V1 字节解码；新增负控保留可解码但不可新 admission 的非法转义。WAL 增加 torn tail 恢复后 append 仍保留前条已提交记录的测试，没有改变当前 Windows open mode 和 ownership 检查。本轮没有重新编译运行这三个 Rust 文件，不把新增测试源码当作 native PASS。

## 6. Chain HIA 新边界

固定来源：[HIA 增量](https://github.com/TrillionniumFoundation/Trillionnium-Chain/compare/756a624131304e07d4b4e9aebe5ebf1d09762aa3...8bb9f3813ec985a4bbc64e5498fc5065e63115a9)。

已经新增实际 native TUF presigning message owner：HIA 完成原 Value canonicalization、SHA-512 和 68-byte signing message；静态 ELF 拥有并释放输入与工作映射。仓库报告 206 项完整原 Rust 对照、9 项 emitter 拒绝、32 项 OS/protocol 控制、8 项同进程 mapping/descriptor 观察。本轮读取了完整 contract 与 qualifier 及对应说明，未重新运行这些命令。qualifier 区分 fresh crypto execution 与经独立 reader 验证的既有 exact-source prerequisite 重用，未把后者冒充新执行。

Registry 新计数为 537 kernels、160 foundations、928 HIA 文件。这表明 scalar/buffer Core 已经能承载实际原生 ownership 与密码学构造工作，不能将 HIA 概括为没有实用能力的标量演示。但这不新增 tensor/matmul/autograd 的证明，也不证明 Cell 语义或训练收益。

另一个提交保留 model candidate stage f255c967 的 exact-commit 资格：报告 280 histories、10,530 commands、382 candidate-stage calls、171 legacy admission calls、327 model queries。它到 model_evolution_v5::admit 的中间边界为止；最终 contribution record、empirical evidence admission、public evaluation freeze、evaluator pinning、outer transaction atomicity 和 whole Node 尚未完成。

本轮还独立回收该 model-candidate-stage 的 38,167,532-byte 原始归档，whole SHA256 = 9fad5e4dcc611bd82ac703d0dced558d91ffd7c042daa6da6a0e7c0d6d944e49。对全部 3,823 个索引成员逐个解压并重算长度和 SHA256，缺失与不符均为零；第 3,824 个普通文件是索引自身 manifest.json。解压总量 699,360,447 bytes。最终 qualification/report.json 中 280 个 control 的原始结果均 PASS、failure 为 null，命令计数合计 10,530。该动作验证保留证据的完整性，不是本轮重新执行原生程序，也不能独立证明报告发行者或真实环境可信。可复核记录：chain_hia/INDEPENDENT_ARCHIVE_READBACK.json。

TUF message 构造也不等同于 TUF signing/verification ownership、release 权限或完整客户端。所有九个 whole-project gates 仍开放，原 26 packages 未退休。HIA 的近期价值首先是稳定的原生执行和可审边界；作为训练 IR 的数值、张量、异步通信及微分合同仍需独立建设。

