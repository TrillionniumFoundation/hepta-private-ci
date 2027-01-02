
### 8.10 原生流程、计算预扣、精确编辑界与最新主线复核

本节覆盖 8.8–8.9 中仍标为待执行的条目。下面的次数来自分别冻结的原执行，不相加为一个更大的实验，也不折算为持续研究时长。

#### 原生 Workflow 首次九案已通过

真实 GitHub run 53264133625、attempt 1、job 164949611771，实际源码为 f4b0be763390e7db7b066b75e85a13afbf5b29df。九项全部通过，0 failure、error、skip。46 条 TRACE 中，Program transport 为 37 次（36 次真实返回、1 次注入），Point transport 为 24 次（23 次真实返回、1 次注入）。失败时的未来阶段启动没有被误记为旧阶段尚未发生；旧公开 pending 保持。

七组输入、运行时和权限来源的前后快照逐字相同。原 ZIP 为 72,482 字节，SHA256 为 0c440865a1f41e301f8c686fdf225a2a40fdfd31ab498af303ed80f30264c5cd，34 个 ZIP 成员与 31 个 ARTIFACTS 项核对完成。根代理另用原件核对 32 项仓库来源、23 项旧输入、22 项点核输入、11 项本次运行时来源及每案计数，没有重跑九案。

[原始证据 7611b894](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/7611b894a564bd1c969460907e9b769b29ec61fc/research/hcsn/stem_weight_programming_20270101/point_native_v2/workflow_native_v1/first_run_53264133625)；[根独立读回 c4da1fc8](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/c4da1fc8e4f774bd0c46a8da55f7c19b42c4491a/research/hcsn/stem_weight_programming_20270101/point_native_v2/workflow_native_v1/first_run_53264133625/root_review)。

该资格闭合指定原生 Program、Point 和原 Workflow 的有限接线。没有新编译、设备操作或 GPU 使用；没有完成完整 Workflow 的跨进程恢复。

#### 原持久计算 Owner 的七案已通过

实际受测源为 8529dd84be33ebec9711d938ce7d1264e15345b9，首次七案全部通过。记录了 19 次数值 forward、5 次 Python 双轴坐标读取、4 次声明故障、18 次成功预扣和 9 次不同预算拒绝。18 次预扣分为构造 7 次、observe 6 次、feedback 5 次，总计预约上界为 35 个 neural_calls 单位；失败不退款。预约单位不能改称 35 次实际原生调用。

源前后 15 文件身份不变。原临时 SQLite 在测试 teardown 删除，持久效果由原测试中的事务断言验证；没有另保留逐时点数据库原件。测试后的三文件格式整理有独立 AST／规范化文档串比较；最终整理字节没有人工重跑相同测试。

[最终源码与完整七案原件 65494c1c](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/65494c1cde3f7cdcb6403f80277c732627088b55/research/hcsn/stem_weight_programming_20270101/workflow_compute_v1)。原归档 117,599 字节，SHA256 为 89b7887a6f8a29470bac04bca8a275571acb41d9456b47f927e760f9687dc07f。

九项原生流程与七项数值预算检查是两个独立结果。下一项联合资格已具体限定为：真实两阶段原生交接，以及 verified 返回后未来 start 故障；必须在实际 FFI 入口看到预扣已经持久成立，故障后保持旧公开 pending 并关闭该 consumer。当前尚不把这两项登记为已执行。

#### 混合权重编辑的全盒保护条件已推导并做精确代数验证

固定共同潜状态、完整核心、rates 和读出矩阵，令混合权重差为 δ，记忆矩阵为 Q，读出中的四个记忆列为 W_m。则

\[
\Delta y_j=2\sum_{c,k}W_{m,jc}\delta_k Q_{ck}.
\]

对产品盒 \(Q_{ck}\in[\ell,u]\)，设 \(A_{jck}=2W_{m,jc}\delta_k\)。精确上下界是

\[
L_j=\ell\sum A^+_{jck}+u\sum A^-_{jck},\qquad
U_j=u\sum A^+_{jck}+\ell\sum A^-_{jck}.
\]

这里 \(A^-=\min(A,0)\)。每项可独立取端点，因此界在声明产品盒上达到。单位盒的中心为 \((\sum_k\delta_k)(\sum_cW_{m,jc})\)，半径为 \(\|\delta\|_1\sum_c|W_{m,jc}|\)；实存归一化残差不能直接删除。

非退化产品盒上的全状态精确保留等价于所有 \(W_{m,jc}\delta_k=0\)。因此，非零混合编辑若要让某行对所有盒内状态完全不变，该行的四个记忆读出系数必须全为零。实际两个子模型满足 24 个非记忆输出行的这个条件。这个条件解释了为什么分化需要明确编辑面和角色隔离，不能无限叠加所有输出的全域硬保护后仍期待自由改变记忆形状。

[固定源码与完整推导 84599590](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/84599590d410020d5fb36744beca31985a037dff/research/hcsn/stem_weight_programming_20270101/mixture_effect_bounds_v1)。首次运行实际退出 0，完成 2,304 次精确有理数顶点逐行检查、9 组紧界比较，并只读比对原两个子模型已有的 56 个输出差；新增模型前向为 0。

执行结束后归档进程遭遇执行环境断连，恢复时临时目录已不存在。完整 EXECUTION、RESULT 和执行后 runtime 内容此前已进入工具返回，独立来源审阅的原工具回执也已恢复并入 Git；原 TRACE、输入 BEFORE/AFTER 文件字节和 stdout/stderr 文件没有完成远端保全。这些缺失没有用重跑或合成记录填补。[原工具回执及准确恢复状态 2721ec31](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2721ec31528de8d4ab2d91487cd35f6235122095/research/hcsn/stem_weight_programming_20270101/mixture_effect_bounds_v1/attempt1_tool_readback)。

该结论限定共同潜状态与固定存储系数；没有证明所有盒顶点来自共同可达历史，也没有给出完整浮点舍入界或闭环任务保持。原四次真实前向的完整归档仍在 2af327b3，不受本次临时目录丢失影响。

#### HIA 来源合同已完成具体失败修复

先前完整门分别记录 Phase 30、Memory 5、composition 8、consumer 42 项通过；第二轮 Matrix 57 项中有 2 项 error，Gaussian 20 项中有 1 项 error。三个 error 来自同一 Python consumer 完整源描述仍绑定旧字节。

d48cd2fd 只更新对应完整来源身份并增加拒绝错误来源的控制，没有放松 verifier 或转授旧 native 资格。新增两方法及原失败三方法的首次实际执行全部通过，998 份来源和 3 个控制文件前后身份一致，0 新 native、0 模型前向。[五方法完整十三原件 188b88bb](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/188b88bb56091a7f3ec79028c0a8d8d701b964a6/research/hcsn/stem_weight_programming_20270101/hia_cfg_route_repair_v2/source_gate)。根代理已核对整个 203,694 字节归档、十三成员及原前后快照。

Windows 原 CI 另有两个独立首错：三个 Gaussian fixture 的 Bazel visibility，以及 SQLite 目录 DACL 拒绝。前者已形成仅九行的精确 exports 修复及其 HIA 来源后继；后者正在增加原拒绝分支内的有限 ACE 诊断和实际继承观察，原拒绝政策保持。来源五项通过不等于这两项 Windows 实际运行已经通过。

#### 最新主线对架构选择的补充

本轮继续读到主线 8557c977 的 Current120 生产路径晋升：120 件固定源码进入六个 crate。其独立资格原记录是 4 项 Cell 回归加 1 项真实进程续接测试、192 模块加 2 平台组件的构建；这些是并发主线已有结果，本轮没有重跑，也没有将旧 2,395 项叠加计入。[当前 Cell 状态](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8557c977e58335f8d447035fe537cbc246012fd2/research/cell_system_review_20261231/CURRENT_CELL_SYSTEM_STATUS_ZH.md)。

新增因果 belief 与两份监督原型记忆的已发布原运行，在旧 768 条上为 637→643 正确，在预冻结新 192 条上为 153→156，均无观测回退；新面板是 96 个镜像种子对。独立同信息纯 Bayes 事后基线为 172/192，但不满足候选的原逐点保持与位移预算，且 markov 族发生回退。[独立数组审阅与完整费用口径](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/8557c977e58335f8d447035fe537cbc246012fd2/tools/hcsn/causal_belief_readout_20270101/runs/github_v1/review/INDEPENDENT_REVIEW_ZH.md)。

因此保留共享 HCSN 潜动态、typed belief、事实／程序状态、按功能族编辑读出、原 owner 管理谱系和计算预算的组合方向。这个方向允许非自回归事件处理和知识直接构权。完整 foundation model 的共同语言／多模态语义、开放任务迁移及长期净收益仍须分别建立，不能由上述有限保持和工程门自动推出。
