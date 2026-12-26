# 固定三偏置候选的完整 E6 Actor 字节核对

本包只完成源代码准备，没有执行 fixture、完整 Actor、NumPy 数值调用、阈值搜索、PMF、拟合或新 holdout。REQUEST.template.json 的候选身份与输入绑定为 null，prepared_unbound=true；RUN.py 在加载 NumPy、读取数据目录或调用模型之前拒绝这种请求。最终候选必须先由另一项固定半径前沿任务产生，再绑定新的请求与根审批。本包不选择候选，不修改 checkpoint，不授予采纳或回滚权限。

## 1. 原程序与被验证对象

reference/joint_deploy.py 是 4,445 字节、SHA256 c91ef40c484000e2a2b923425467c03fbbfb4e15a1f54856f6c850f9242c8e26 的原 joint-policy-v1 NumPy 实现。实际 E6 原件为 172,222 字节 gzip，解压后 640,760 字节 JSON；两身份都由 selection_contract.py 固定。对应 renewal、31 内部网格、33 质量分量、9 bank 分量及 43 公共特征。

actor_loader.py 从四个原字来源选择原定义：

- legacy_task.py 的 public_features；
- joint_task.py 的 public_features 和六动作 legal；
- joint_deploy.py 的 prior_mass、完整 NumpyPolicy、原 SCHEMA/THRESHOLDS；
- graph.py 中原 int(np.argmax(np.where(mask, prediction["q"], -np.inf))) 表达式。

AST 节点及完整 predict/represent 方法不改写。只排除模块顶层副作用、相对导入、teacher/Oracle 等不需要的定义。原始源码片段记录原字摘要。动作表达式比较由同一个实际 Python 3.11 解析器完成；不拿准备机 Python 3.12 的 AST dump 冒作 3.11 身份。不调用 graph.actor_features，因为它会另算一次隐藏层和 head。

每次原 predict 实际执行原质量传播、到期观测更新、bank、43 维公共特征、完整 48×85 W1、tanh、完整 4×48 W2 GEMV、四元素偏置加法和原标量 sigmoid。没有从 parent 减 b 恢复 u，没有只调用三行 GEMV，没有用缓存 hidden 替代本轮完整 Actor。

## 2. 参数与来源链

原四字 b2 从原 checkpoint JSON 直接提取，固定 SHA256 为 6a8edcfb42dc20ee12c37ab7c4841a4f65eef3d7e36703eb854e7ccae3f5c999。候选只接受已有的 32 字节 buffer：前三字必须逐字等于上游选择记录中的 RN(b_i−t)，第四个 belief 字必须与原件相同。共享半径是根在读取实际曲线前固定的 binary64 1.0，word 3ff0000000000000；精确距离使用新旧保存字的实数差，不使用另传 delta 或浮点范数。

入口消费实际 SELECT_ACTUAL.py 输出的完整 RESULT.json。要求 passed=true、完整 before/after 一致、proposal_emitted=true，逐项核对 threshold result、完整 curve 原 gzip、event result、原 b2 与实际候选身份。生产者源须等于 reference/FRONTIER_SELECT_ACTUAL.py 固定原字。只有实际记录内部 selection 被传给参数字检查器；本包不重新执行 choose()，不重扫曲线或另选半径。

524 个输入文件是封闭集合：128 原 world gzip、128 从原 NPZ 原字抽取的 e6_actions.npy、128 U4 row gzip、128 threshold row gzip，以及 12 个明确元数据/缓冲区文件。world/action 沿原 384 文件 manifest，U4 与 parent 沿原捕获 manifest，threshold 核压缩与解压身份。全部输入从同一次已核字节解析，源模块从已核字节 compile+exec，不校验后重开文件加载。

执行请求和根审批还绑定原上游 trusted terminal、collection/source receipts 的身份。它们由外层根审确认；本进程不因 JSON 自称 passed 就冒充云 provider 或 HeptaRuntime 终态服务。若输入来自 owned patch 返回 buffer，candidate_origin_receipt 必须由外层独立核对实际返回字、原操作 key/终态及保留证据。本包只检验已绑定返回字与前沿候选相同，不替代 owned 调用资格。

## 3. 1,386 个状态的完整性

本轮固定原 128 个 TRAIN world，正占用 physical 与 augmented 行均为 1,386。tick 分布固定为 (128,124,122,130,184,298,400)；原完整 physical 轴合计 57,635。入口从原 gzip 读取 public/states/masks，从独立原 action NPY 读取旧动作，不使用后验、teacher 或另一 law 构造 Actor 输入。

每行核 world、physical ID、tick、完整六动作 mask、旧动作、U4/parent 全局 32 字节偏移、原 NPZ 来源 pin、原 hidden 来源 pin，以及正占用 exact-fee alias。fee alias 只证明旧支持记录身份；实际 Actor 接收原 state，charges 保持原 JSON 浮点值，不把 exact fee 轴写回 state.charges。

全部 128 个压缩 row 文件及所有行都必须匹配。“处理了相同行数”不能替代逐行来源、偏移与旧动作核对。完整原表、mask 或任一行缺失都拒绝，不按收益选择子集。

## 4. 原输出字与所选候选输出字

已有 U4 捕获给出每行四个保存字 u_s 及原缓存 parent_s。本轮先用已资格的整数/Fraction RN64 add 参考计算

    expected_candidate_s[i] = RN64(u_s[i] + candidate_b2[i]), i=0..3。

每行 4 次参考加法，不把 W2 点积交给标量 RN 参考。随后独立调用一次完整原 parent Actor 和一次完整 candidate Actor。前三个 Q 与 logit 构成完整四字输出；不能用 sigmoid 后 belief 概率代替第四字。

父四字须与 PARENT4.f64le 对应 32 字节完全相等，候选四字须与参考 32 字节完全相等。signed zero、次正规或一个 ulp 的差异都不能以容差通过。全部行结束后再核完整 44,352 字节向量。

这个门仅证明本次固定候选在该有限状态集上的实际机器输出。它不推出新捕获 U4 等于历史未保存 U4，也不推出所有 t、所有 BLAS 或所有新状态相等。GEMV 可能因新分配地址或内部归约路径变化，但只有实际输出全字门通过才计等价。完整旧 network metadata 保留；新地址对齐记录但不要求等于旧进程地址，除地址字段外的布局必须一致。

## 5. 六动作、belief 与 prefix

原 predict 返回 [STOP=+0,Q_WAIT,Q_READ,Q_REPAIR,1−2p,2p−1]。本轮分别运行原 NumPy argmax 表达式，并把实际六个 F64 保存字解成精确有理数，用最低合法索引消歧独立核对。非法动作始终由 mask 排除；严格与弱 tie 不互换。原 legal(public,state) 还须逐项等于保存的六布尔 mask。

parent 与 candidate 的实际第四 logit 字、belief 字、STOP/CALL/PUT 三个终止分数字、33 质量分量及 9 bank 分量均逐字相同。实际最佳终止动作和对应分数字必须匹配保存的 terminal/threshold 记录。

全域 rank 已获证是输入前门。每一 candidate 实际动作须等于事件预测：旧终止行动保持；旧继续行动在 t<κ 时保持原行动，t≥κ 时取原固定最佳终止行动。这里只验证一个已选 t，不重新搜索 κ。

由此，候选只可能更早终止，继续时不会换成另一个继续动作。对一个固定原 TRAIN world/law，从 root 归纳：到达一个未终止状态之前，candidate 每个非终止动作都与原 policy 相同；提前终止则没有后继。故候选可达非终止历史均属于原正概率支持。它们全部被核对，原零占用外部行不冒称已验证。该论证依赖原 causal state、完整来源图和同一环境 law，不能自动转为新世界或另一 law 的支持证书。

## 6. 事件 PMF 的解释边界

上游 event sweep 已对 prefix 事件策略及原有限图给出精确 pooled PMF。若全部机器门、after 门和原可信终态通过，则实际候选在相同支持上与该策略行动相同，且 checkpoint 只改变三个 Q 偏置，因此保存 PMF 可解释为此固定模型在原 128 TRAIN worlds、原 learned law 上的分布。

本包不再传播 PMF，也不把平均 per-world CVaR 当 pooled CVaR。mean、CVaR、calls、J 按上游原身份引用。固定 R 内 max J 不自动等于 mean/risk/calls 三项同时改进，不等于新 holdout、另一 law 或生产收益通过。decision=null、adoption_authorized=false 始终不变。

## 7. 数值环境

只接受原 ROG Python 3.11.15、NumPy 2.3.5、OpenBLAS 0.3.30、SkylakeX、pthreads、单线程 profile。解释器实际文件、NumPy RECORD/固定共享库、原 threadpoolctl 源、libm/libc/GNU header 与环境合同均作字节门；没有安装、换 provider 或退回另一 Python/BLAS。

用原只读 fegetmode/fegetround 合同检查 x87、MXCSR、RNE、渐进次正规及 DAZ/FTZ 关闭。每次 predict 前后观察，sticky exception flags 记录但不要求相等。没有 feset*、清 flags 或系统策略改动。它不观察 BLAS 内每条指令，不能替代实际四字门或证明跨实现机器精化。

完整 source/input/environment/floating-controls after 门必须通过。候选只在私有进程对象实例化，原 artifact JSON 和原文件不写。两个 Actor 的网络字、core/table 数组及 artifact 对象在完成后重新核对。

## 8. 调用数、失败与后续

成功路径为 1,386 次 parent 加 1,386 次 candidate 完整 predict，合计 2,772；原动作 argmax 也是 2,772。原源码推导每个完成 predict 内含一次 W1、一次 hidden tanh、一次完整 W2 GEMV、一次四元素 add、一次 sigmoid 和 6 次 renewal transition matvec。这些是源码推导量，不是另做探针或实际 BLAS 跟踪计数。

RN 参考包括候选绑定 3 次、输出 1,386×4=5,544 次，共 5,547。全局前后两次加每次 predict 前后各一次，共 5,546 个 fenv 观察；各含 fegetmode 和 fegetround 两个只读 metadata FFI。不能把它们混入 HIA native 计数，更不能把 HIA native=0 表述为“没有本机数值执行”。

每次 forward 先保存 intent，完成后保存实际输出与控制观测。失败报告实际完成前缀；若输出格式/有限性或返回后 metadata 本身失败，至少保留 intent、调用返回计数与原异常，不臆造未成功序列化的观测。数值/来源不符、资源超限、状态未知或 after 失败都是 NOT_COMPLETED，不能包装成模型质量 REJECT。没有自动新 key、重跑、inverse、搜索或加资源；未知仅对账原 job。

实际入口固定 CPU60/65 秒、AS/cgroup1GiB、单 CPU、nice≥19、alarm75 秒；outer90 秒加5秒 grace。alarm 在 finalization 前取消，最后 after/hash/fsync 照实计时并由原 outer 覆盖，原完整可信终态仍为必需证据。1GiB 是该进程 cgroup，不是含 SSH/控制面的整个主机上界。

固定手算菜单为8方法、35顶层调用（15返回、20拒绝），其中一项四字参考另含4次 RN add；0 NumPy/Actor/真实 TRAIN/TEST。它只覆盖字提取、类型、mask/tie、事件阈值边界及拒绝路径，不证明完整 Actor/BLAS。本包准备时这些测试也未执行。最终 fresh holdout 的 seed、数据、控制器和候选权限仍分开，详见 FRESH_HOLDOUT_DESIGN.zh.md。

