# T 内存与严格投影集成、Runtime 原始数值链核验

承接已推送并逐文件验证的 `ebb97d930c005b252c7def2e144696c0b83870ec`。本批把已经通过的数学修复落为独立可执行源码，同时补齐 Runtime V3 的完整 typed/native 审阅。

## 一、可执行 T v3r2

新的 source manifest 为 `e9fd22fe2af606191f0cb5327479a088d47d8b3ce6125bdc0704e6782dc77059`，executor manifest 为 `35302653c6662235db3ebdc2fc12f44552eb5039187a964bf18ac6d38b3d1a22`。根代理全文审阅集成差异、执行器、准备程序和输入绑定，157 项独立检查通过：全部 69 个源码/执行器成员与 packet、manifest 对应，四份内存修复 Python 与已经接受的版本逐字相同，两个投影模块与已证明的版本逐字相同。

保留同一原 owner、encoder 输出、native 二进制、两条已暴露开发输入及其完整历史 staging 记录。新一轮没有为了准备输入再次读取目标或运行 encoder。共享 T 与 Direct 同用原 [-4,4] 参数盒；owner 明确从完整约束复核后的 `projected_x` 构造。原 solver 返回和 gamma 均保留，实际硬文本及四模态输出评分仍须重新生成。

预算仍为 2 GiB 地址空间、180 s 科学过程、240 s 子进程等待与 300 s normal 上限；调用仍为 1,208 named、647 snapshots、3,063 captures、2 events、3,065 frames。投影新增的扫描、复制及保存字节进入原预算；不把“没有增加命名调用”写成零计算成本。

完整 T 的内存与硬输出效果待下一次实际运行确认。旧 T V2 的 MemoryError 与 Direct 零回退均保留，不能改写为成功。

远端 source-only 作业 `1a2b656f769-d253-3b387` 已 succeeded0，完整持久化输出 320/0 B；54 份 Python 仅作 AST/compile，0 科学调用。全部 69 个实际 SOURCE_AFTER 身份与根代理本地完整源码一致。正常作业已验证 76 成员静态 ZIP 的完整 SHA/CRC；额外本地 ZIP 转运在取得 327,680 B 后遇到读取超时与 Internal error，原响应保留，独立完整转运继续在新目录进行。完整源和执行控制的验证足以推进已授权的同源 T 运行，本批没有冒称本地完整 ZIP 已验收。

## 二、内存纯资格已实际通过

唯一原作业 `1a2b64c1f21-d253-3b20b` 为 succeeded0，完整持久化输出 182/0 B。M01–M05 共 59 条原观察，29 次请求、12 次返回、17 次预期拒绝；不可变 NPY backing、正负零和布局、错误声明、关闭后的行为、完整有序类型比较及异常清理均通过。

独立保存原件审阅 367 项通过，根代理又完整核对 54 成员交付与 15 成员原始 ZIP、调用顺序、完整流及继承源码，257 项通过。没有重跑 fixture 或模型。本纯资格只覆盖这些内存语义，完整 T 在原预算内完成的判断由真实运行给出。

## 三、Runtime V3 typed/native 审阅完成

独立只读作业 `1a2b64c2132-d253-3b20e` 为 succeeded0，完整持久化输出 268/0 B，9,167 项检查通过。完整核对 1,111 个保存图、1,433 帧、64 个 ACK、610 次调用；42 个 native 事务中的 20 LINEARIZE 与 20 VJP 逐句柄对应，682 个数组及 22 个梯度块全部绑定原数值 pack。

根代理复核 145 个交付原件、V1/V2 全部 25/30 个 ZIP 成员，并从原 wire 独立用中心化矩重算 420 个条件矩及局部 VJP 公式。全部 1,574 个有理数误差比较符合事前阈值，总计 2,303 项根检查通过。最大局部原词误差分别约 `2.00964e-16` 与 `1.38587e-17`。

这闭合当前固定工作负载的原始 typed/native 接线与局部数值一致性。全物理图 IEEE 误差、硬 codec 导数、四模态连续资源分配、泛化与性能收益不由本次只读检查推出。原 Runtime 科学成功保持；只读 V1 因 HELLO public binding 字段理解错误而失败的 25 成员原档完整保留。V2 首次 START 工具超时后从固定 owned 输出恢复了原唯一 job，没有重发 START 或换 key。

## 四、Merton 类比落实为两种不同的生成模型

新增完整推导区分算力时间分配与同时随机通道配置。前者的 relaxed generator 是各生成元的加权和，协方差为 Σα_m a_m；不能先平均扩散载荷再平方。后者在明确线性载荷假设下有交叉协方差 α_mα_nΣ_mΣ_nᵀ，因此可以形成二次 Hamiltonian。

文稿给出相反噪声平均的反例、线性 Hamiltonian 的顶点最优条件、切空间严格凹时的 KKT 条件，以及一个精确两通道例子：同时配置最优为 (11/20,9/20)，同一组边际系数下时间分配最优为 (1,0)。全局结论由平方恒等式证明，附带有理数检查通过。这是明示模型的结构推导，不替换当前 tanh²/cubic C0，也不冒充四模态模型实测收益。

## 五、方法继续推进

停止界独立 peer 用不同 IEEE 位解码复算 122 项，固定 depth1 归一化实数控制域内没有数学阻断。原 actor 的探索下限与自由 simplex 不同；将来的显式 Stop 必须在动态入口费发生之前决策，并支付其自身实际计算成本。旧目标派生 oracle 仅用于开发，部署 critic 只能使用可见状态。

已再次读取 HeptaRuntime 的当前 host/capability 原件，并确认正式 `hepta-compute` CLI 与固定 v23 bootstrap 桥接存在；云平台不必成为 H 的 host 别名。恢复的历史 qiqian 检查分别为 Colab `AUTH_KEYRING_LOCKED`、Kaggle `HTTP_ERROR`，均未 ready，但旧状态不代表当前所有会话不可用。当前 readiness 的新检查另行有界推进，Colab/Kaggle 优先级保留；本次修复复现沿用原 ROG 数值环境和预算。

四模态动作、可见 critic 及 generator 联合 NDU 的实现继续推进，新增动作 schema 会与原 A/B conditioning 明确区分。当前没有宣称全部 blocker 闭合或完成全模态 foundation model，也没有创建定时续研任务。
