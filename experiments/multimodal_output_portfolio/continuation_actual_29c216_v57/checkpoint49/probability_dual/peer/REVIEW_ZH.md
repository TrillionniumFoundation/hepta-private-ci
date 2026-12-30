# Q96 有限概率对偶双宿主载体独立源码审阅

## 1. 结论与精确身份

**结论：在声明的 14 个固定有理输入、8 个完整负例和 ROG 两阶段合同内，未发现必须先修改的确定数学或执行接口阻断。可进入根的源码与实际运行准入；本报告不宣称任何安装、生产者、独立读取器或宽度目标已实际通过。**

本结论只绑定下列最终冻结原件，不把先前工作稿或作者自审计作最终批准。

| 原件 | 字节数 | SHA-256 |
|---|---:|---|
| `source_package/SOURCE_MANIFEST.json` | 4,885 | `3730b8a517b85632553e9296d84bdc74e7ec230f45b5b5767c9e826d5594df9d` |
| `_delivery/SOURCE_ORIGINALS.zip` | 245,383 | `91cb5106ea56de2401e77efd224765b0e3767daf6d8e73d7fdba45cd7378ff1c` |
| `_delivery/COMPLETE_DELIVERY.zip` | 824,643 | `4323e3d8ec05f0b3a83dde249d93256cc9844fb6d08d42d5a6c547eeb006b2f0` |
| `_delivery/HANDOFF.json` | 2,523 | `a4ac2d095ba2ed912f32a18237e74bde24408454bd3852df07797d77ff0d06f0` |
| `_delivery/FINAL_HANDOFF.json` | 1,326 | `35703d97fd623b1e66047c428d682958c0b0f57f41a0fe5db92d935e4f756a6c` |

作者根目录为 `/workspace/library-files/hepta_private_ci_29c21622_work/repo_audit/finite_probability_dual_host_v1`，其交付目录是该目录内的 `_delivery`。新任务是 `ndu-finite-probability-dual-host-29c21622-v1`；ROG 运行根是 `/home/qian-qi/HeptaRuntimeTasks/ndu-finite-probability-dual-host-29c21622-v1`。producer、saved 各有独立目录、进程和幂等 key。原 b972、旧云 UNKNOWN 和其他运行记录没有被改写。

本次审阅执行了本地原字复制、完整 SHA/CRC/EOF、JSON、AST 和跨文件元数据核验，**没有导入或执行项目模块、数学函数、producer、suite、reader 或 installer；没有 H、云、模型、native 或 Git 调用。** 所有本任务 actual 保持 `null`，原 root flags 保持 `false`。

## 2. 全文范围、独立核验与工作稿差分

全文审阅了 9 个新活动模块、3 个原数学模块，以及完整外部 `INSTALL_SOURCE.py` 和 `PREPARE_SAVED_INPUT.py`：14 个活动/控制文件，共 **105,760 B**，其中 12 个源内活动文件 **88,058 B**。每份原文、完整 SHA 和函数定位保存在 `ACTIVE_REVIEW_LOCATORS.json`；原文在 `snapshots/final_source`，先前读本在 `snapshots/snapshot01`，没有覆盖。

活动范围为两个入口 `RUN_HOST.py`、`READ_HOST_SAVED.py`；七个 `host/dh_*` 模块；原 `dual_reference.py`、`dual_saved.py`、`dual_suite.py`。另全文读了 README、源接口、资源合同、根执行协议、14 行 FIXED_INPUTS、原合同和原 pin 表，并全文审查 b972 的 THEORY、资源/独立性说明、案例预期及已更正的非二进 τ 说明。父理论 27,160 B 的 SHA 是 `3c257468010fe50d506084042922e0886a78e2aedfe50df66d578917885e0800`。

独立元数据脚本 `VERIFY_STATIC_METADATA.py` 完成 **520 项**实际保存关系核验，结果在 `STATIC_METADATA_VERIFICATION.json`。检查包括本源 25 payload/26 ZIP 成员、b972 全 26 payload/27 成员、交付全 20 成员、三个数学原件和固定输入逐字相同、完整正式 normal/packet/inline installer、全部最终原件与独立快照相同。14 份源 Python 与 3 份外部 Python 只做 AST。外部 `ASSEMBLE_METADATA.py` 只属于元数据/AST 范围，不称其全文语义同行审查。两份惰性 Bellman 前像及所有祖先包成员已核全字节；不宣称祖先的每份证明和实现都在本轮重新做语义审阅。

完整 `BELLMAN_IO_TO_HOST_COMPLETE.patch` 的三个前像/后像用独立 `difflib` 逐字重建相等；新后像均已全文读。此关系只证明差分没有遗漏，不把旧 Bellman 实际状态搬入本次 dual 实验。

冻结前只有两处活动差分：

- `host/dh_runner.py` 对超过 1 MiB 的 saved stdin 先保存明确命名的 `SAVED_INPUT.rejected_prefix`，再拒绝；不将前缀当完整成功输入。
- 同一文件将 `STATE.json` 移到 CALLS/CAPTURED_STREAMS/PROCESS 保存尝试之后，增加 `scope=before_archive_and_receipt_finalization`；`host/dh_saved_join.py` 同步要求该精确字段。最终 archive/receipt 失败仍令最终 receipt 失败，STATE 不再含糊代表最终关闭。

其余活动源与先前完整读本逐字相同。静态元数据和完整差分随这两处同步更新；没有数学、精度、输入、负例、预算或概率目标改动。

## 3. Q96 与概率对偶的数学审核

### 3.1 带符号球、概率球与合法域没有混用

原 `dual_reference.py` 第 64–84、107–112 行检查正概率、和为一、有限值盒、正 h 和非负 β，并分别输出整仿射球合法性、整值盒最优 q 合法性及当前点合法性。这三个命题不同：

\[
\mathcal A_p\subseteq\Delta
\iff \beta^2h(1-p_i)\le p_i\quad\forall i,
\]

而值盒宽 D 的条件是

\[
1+p_i(1-p_i)D^2/h-\beta^2(1-p_i)^2D^2\ge0.
\]

当前点直接用中心值 c 和 \(S^2=1+\sigma^2/h\) 检查正 c 坐标的 \(\beta^2c_i^2\le S^2\)。负 c 不会产生负 q。单原子 p=1 和 β=0 分支不会计算 p/(1−p)、1/β 或 1/τ。

理论中的球对偶由长度为 β 的扩展向量和 Cauchy–Schwarz 给出；唯一最优点 \(q_i^*=p_i(1-\beta c_i/S)\)，球内余量为 \(h(\beta/S)^2>0\)。概率域内沿候选到 p 的方向，球面惩罚降低是平方根阶、线性项只是一阶，故概率最优点在散度球内部。严格凸性、KKT 残差与有限维紧性所需假设在正文中明确，未把带符号最优点剪裁后继续称作原 G。

程序保留 signed G 与 probability Gplus 两套字段；只有当前点合法时，才把两者有效区间相交。越盒例不做该相交，完整保存二者严格不同。罕见概率的例子同时保持“球含负点”与“当前值盒最优点合法”，没有将两者互相否定。

### 3.2 Q96 的向外根与向内可行候选

`dual_reference.root` 第 53–61 行对非负精确有理 x 取

\[
k=\operatorname{isqrt}\!\left(\left\lfloor x2^{192}\right\rfloor\right),
\qquad l=k/2^{96}.
\]

因为 k 是满足 \(k^2\le x2^{192}\) 的最大非负整数，非精确时上端点 \((k+1)/2^{96}\) 与下端点严格夹住根；精确时允许塌缩。这里的 Q96 是二进有理格，不是 binary64、机器 sqrt 或 floating-point 资格。

独立 `dual_saved.square_record` 第 52–65 行不调用 isqrt/sqrt：它核原 radicand、整数 bits=96、非负格点、精确塌缩平方，或相邻格宽 \(2^{-96}\) 与严格端点平方夹逼。这些条件唯一确定原 Q96 外包，不能以“有交集”替代规范性。

S 的正下界至少为 1。\(t_- = \beta/S_+\le t_*\)，在当前点 q* 合法时，\(\hat q=p(1-t_-c)\) 是 p 与 q* 的凸组合，因而保持全概率、归一化和严格球内性。实际程序仍逐项核候选归一化、非负、散度与正 τ 下端点。预注册 explicit 候选也走相同完整门，没有特殊放行。

支持边界例正确区分：S=5/4 与 signed G=1/6 可精确表示；τ=2/3 不能写成 Q96 格点。最终 b972 suite 第 44–51 行核 τ 两端严格包含 2/3、间距 \(2^{-96}\) 且平方严格包含 4/9。旧错误断言的前像和修正仍在父包，不重新引入“τ 必须塌缩”错误。

### 3.3 内层最小值的区间与宽度退出

对可行严格球内候选，程序计算

\[
J(q)=q^\top v+h\beta-h\tau,
\quad e_i=v_i+(q_i/p_i-1)/\tau,
\quad E=\sum_iq_i e_i^+-\min_i e_i^-.
\]

凸性给 \(J(q)-E\le G^+\le J(q)\)；忽略散度球求单纯形线性最小值只会使下界保守。程序采用 `[J_lower−E, J_upper]`，与 `[min(v), mean]` 相交，并仅在当前点合法时再交 signed G 包络。空交集是错误，不是 clip。独立 reader 由原始一、二阶矩重算方差，producer 则用成对差平方；两者的散度也分别用归一化恒等式与直接范数核对。

β=0 返回精确均值，τ/e 为 null；不进入非零分母路径。概率目标的可行候选 J 是上界，不能直接冒充保守收益 lower；suite 的精确 5/24 gap 反例明确检验该边界。

原 suite 对所有 14 行取完整 probability interval 宽度，与精确 `1/1000000` 比较。没有新 refinement、额外候选或变更目标。任一行未达宽度，整体为 `BUDGET_HOLD`，仍可以是完成全部算术检查的正确结果。资源异常造成的 HOLD 则带 error/passed=false；它不能混同为完整算术 HOLD。

### 3.4 q/g、cash 与适用范围

保存的 q 是值导数，g 是 law 切向系数 \(v_i-\beta c_i^2/(2S)\)。原 suite 用对称例核 g 的正方向与误用 q 的负方向，并用相同中心平方证明精确 law 差；没有用数值有限差分或区间重叠作充分证据。cash 平移逐端点保持 q、方差不变，并使 g/G 精确同移。

正文对矩形风险、有限 Bellman、encoder、actor、h→0 的条件作了区分；本载体只执行局部有理行，不能获得真实 DS/全图/encoder/actor、machine VJP 或 hard-codec 改善资格。内层 q 是风险评价/伴随对象，不是授权把 forward nominal p 改成 q 采样。

## 4. 14 正例、8 完整负例与真正独立的 saved

14 个名字、顺序、43 个 atom 坐标和 137 个成对方差项均直接核自固定输入。三份数学源与 b972 完整 ZIP 逐字相同。producer 的唯一数学入口在 `RUN_HOST.py:22`，是一次 `dual_reference.produce`；14 行调用数与根构造 cap28 是原返回声明。固定分支的 27 次根是纸面上界/分支计数，本载体没有 instrumentation，不把它写成实际测量。

saved 独立进程的 `sys.path` 只添加 host 与 `originals/saved`，完整活动 import 图没有 producer。`READ_HOST_SAVED.py:18–24` 还核 producer 未加载、两个原 saved 模块的固定路径，再调用一次完整 `dual_suite.check_complete`。原 suite 内先核一份完整正例，再核八份单一改动的完整结果。

| 负例 | 实际检查内容 |
|---|---|
| missing_complete_case | 漏掉完整案例 |
| whole_ball_falsely_called_probability | 把含负权重的仿射球误称概率域 |
| q_substituted_for_g | 用 q 代替 law 梯度 g |
| off_box_objective_silently_replaced | 越盒概率目标改成 signed G |
| penalty_omitted_from_candidate_objective | 去掉惩罚后的候选目标 |
| uncertified_collapsed_square_interval | 非精确根被塌缩为单端点 |
| wrong_raw_first_moment | 错误原始均值 |
| bool_masquerades_as_exact_count | True 冒充整数计数 |

只捕获这些独立检查产生的 `ValueError` 为预期拒绝；超时、内存错误等不会被套成负例 PASS。若任一错误副本被接受，suite 抛错。返回包括每份完整 corrupted_result 和原始拒绝原因。

宿主将 suite 的其余字段和八份完整坏结果分开保存，每份 rejection 三字段不变；保存后全量读回并原位重建完整 suite，用原递归类型相等比较全部内容。这一操作不再次执行 verify、求根或生成概率候选；也没有只保存 mutation 的单个字段。`SUITE_LAYOUT` 明确全部顺序与每件原字 pin。

完整 source-before/source-after 不等于 runtime 正确性；这里 saved 的独立算术与外层来源核是两个明确环节。数学模块历史 `actual:null` 留在原返回中，外层 actual 身份独立记录，不改写数学原件来制造成功。

## 5. 生命周期、u64 与不可替代的原件连接

`dh_lifecycle.inspect` 要求 normal、start、status 和每页 read 都是完整 H content text 字符串。Python 从原文本解析任意大小整数，严格拒绝 bool 冒充 int、重复键、显式非有限数及指数溢出。数学 JSON 不接受 float；仅生命周期 metadata 允许有限 float。没有 JavaScript 数字重建步骤。

独立 gate 完整连接：固定 host=rog、operator、executable/cwd/argv/key、空 env_keys、完整 normal 的资源字段；原 job id、严格 u64 request_fingerprint、request_digest；权威 succeeded/exit0、complete+durable、非 timeout/cancel/automatic retry、terminal publication；每页 bytes_hex、UTF-8、offset/next/size/EOF 与总 seen/stored、synced/no truncation/no log error。stdout 必须逐字等于本地 RECEIPT，stderr 必须为空。

same-key reconcile 的 reused 或最初 launch_unknown 可以在随后真实 authoritative success 后准入；代码没有据此声称“全局第一次”。未知状态本身不通过，也不触发换 key 重试。

producer receipt 的 archive 长度与 SHA、source pin、资源与写账相互绑定后，saved 全读原 ZIP，要求恰好 16 个已注册成员。FILE_INDEX 必须完整相等、全部 committed、无隐藏 partial；全成员 SHA/CRC/EOF 和源包全部原字核完，才进入数学检查。REQUEST 与完整 normal、PROCESS 与 provider、CALLS 与唯一入口、捕获两空流、原输入与原合同、MATH_RESULT 与 unverified summary 均逐项连接。最终 source-before、source-after 与当前 reader 的完整安装源状态严格相等，包含 inode/mtime/ctime 等 token。

`LIFECYCLE.json` 保留完整原始 H 原件的 pin、真实整数字段与完整 receipt。精确数学 RESULT 仅引用 lifecycle pin，避免把平台 wall-time float 混入精确有理 schema。未来 saved 自己的正常请求、start/status/全日志和最终 receipt 仍由根独立收齐并准入；本 reader 不伪造对自身未来终态的证明。

## 6. 资源与完整失败边界

| 阶段 | 内部 work / close / absolute | CPU soft/hard | 进程 AS | H timeout / memory |
|---|---|---|---|---|
| source install | 90 / 30 / 120 s | 30 / 45 s | 256 MiB | 150 s / 512 MiB |
| producer | 120 / 60 / 180 s | 90 / 120 s | 256 MiB | 210 s / 512 MiB |
| saved | 120 / 60 / 180 s | 90 / 120 s | 256 MiB | 210 s / 1 GiB |

各阶段固定一个 affinity CPU、nice≥15、NOFILE64、CORE0；per-file/FSIZE 3 MiB，stdout/stderr 各 1 MiB，saved stdin 1 MiB。内部工作钟从 Budget 构造开始，之前的解释器/标准库加载由外部 H timeout 限制；不称 180 秒从远端调度开始累计。成功 setrlimit 后保存其固定值，affinity/nice 和实际 wall/CPU 单独读取；没有宣称额外独立内核计量工具已运行。

48 MiB 包括安装原件和两阶段目录的累计文件正文。每阶段进入时统计固定 task 内已有普通文件，原 namespace 不可有未知项；其后完整旧文件与目录 token 在关闭前不变。新文件写前预留字节，失败不退款；两捕获流提前各预留 1 MiB。44 MiB 工作帽留下 4 MiB 关闭空间，FILE_INDEX、ZIP 和 receipt 也计入最终 48 MiB。

这里的跨阶段基数是已存在实际文件字节；前一成功阶段未用到的流预留并非重复占磁盘的永久债务。当前阶段任何失败写的预留不退款，partial 文件也进入完整 inventory。不能把此实现描述成跨进程持久化的所有历史未用预留总账。

ZIP 的完整内存 sink 以及异常 context-manager close 都受同一 3 MiB 上界；没有省成员或用一个 partial ZIP 冒充整档。解包再次检查普通最终 EOCD、连续 local records、无额外尾字节、成员全 CRC/长度、完整索引。DEFLATED 只作运输，本报告不证明未来全部结果必能压到 3 MiB。源/原件、负例体、归档和完整 prefix 的帽若不足，应 FAIL；不允许根据本审查自动增帽。

工作阶段 SIGALRM/SIGXCPU 抛有界异常，关闭阶段再次信号直接 `_exit(124)`。writer 保留实际已写 partial；关闭错误加入 preservation list 并令最终 receipt 失败。STATE 明示是 archive/receipt 前状态。若源准入前、资源设置、hard deadline、磁盘满或终末 receipt 本身失败，完整最终归档不保证存在，只能据真实平台日志和已 fsync 前缀判定。原资源合同已明示这一限制；它不是漏报为成功的通道。

每个输出目录 96 成员与 source/path 深度帽仍固定。源码安装只接受整包 SHA/所有 payload/MF/AST，全校验后才创建新 root；O_EXCL、owner/mode、file+parent fsync 和完整读回都保留。任何已有根均拒绝，不能借本 peer 删除后重装。

## 7. 必修项、使用边界和根的下一门

**确定必须修改项：无。** 冻结前的 STATE 和 rejected-prefix 差分已按最终字节完整复核；没有要求作者修改 3730。下列仍未闭合，必须随真实执行如实报告：

1. 本次没有实际安装、14 行 producer、独立 saved、8 负例或任何 runtime 资格。原三数学核是静态证明/源码，未来原件须由根派发后产生。
2. Q96/8192-bit、3 MiB 单件、48 MiB 总帽、AS256 MiB 和时间只是明确硬边界；本报告没有执行候选来预证明其容量、时间或宽度。数学关系 PASS 与全部宽度达标分开。
3. saved 入口要求真实公开 H schema 中的完整字段；只读工具若返回不同包装，应保留唯一原 content text，不重造 u64/时间字段。缺失、unknown 或不完整日志保持未准入。
4. source flags 和 root-review 模板是待审记录，不是 payload 自动强制批准。根需完整审查正常请求、实际安装与每个实际终态；作者模板 false 不由本 peer 改写。
5. 有限局部对偶不能替代真实 nominal-law 来源、共享 W/VJP、hard codec、动态 actor、全图 Bellman、概率模型或全局训练资格；也不是云可用性或云任务所有权证明。

正式待派 normal 的原字 pin：install **341,315 B / `5ce97db250d3def63ec7cc08bfd326d6d9f3b6db3562ac481381297641b51be8`**；producer **591 B / `fbaaf7e0eee29c62079f495c906f12e7b926cc0bbd589b5cf39ccd8317ce416b`**；saved 模板 **613 B / `64ce64563a2d5a7318356a69b3ab486259490924aa89123c4538079d43f7862a`**。saved 的 stdin 仍须来自真实 producer 全原件，不得直接派含 null 的模板。

本报告保留独立完整读本、作者的完整冻结交付、所有父数学原件和元数据验证脚本。源码静态准入、未来完整 process completion、独立算术通过及宽度成功是四个分别需要证据的结论。
