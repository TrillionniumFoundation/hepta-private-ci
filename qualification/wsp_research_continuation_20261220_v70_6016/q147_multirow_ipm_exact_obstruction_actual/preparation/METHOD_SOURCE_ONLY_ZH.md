# 同一 Q147 D-dual 的 IPM + crossover 方法消融：SOURCE_ONLY

## 1. 新问题与旧结果

旧请求 `wsp601614-q147-multirow-farkas-20261221-v1` 已唯一运行并完整保全。原 `highs-ds` 返回 status 1、nit 1000、crossover_nit 0，x/fun/marginals 全 null；科学流程完成，数学结论仍未决。旧 child wait4 CPU 6.268090 秒、父层含归档增量 0.906303206 秒均继续入账。

本稿冻结一个明确的新方法臂：
`wsp601614-q147-multirow-ipm-farkas-20261221-v1`。
唯一改用官方 `scipy.optimize.linprog(method="highs-ipm")`，明确请求 crossover。旧请求、旧 claim、旧 maxiter、旧结果都不变。这是看到 DS 的迭代限制后提出的新方法消融，不冒称两个方法在看到任何结果之前共同预注册。

所回答的问题仅是：**在同一保存 D 层数值问题和同样资源上限下，这一次 IPM/crossover 是否返回满足原支持门的唯一有限向量，进而允许原精确证明链完成？** 不做新 primal 求解、模型训练或候选选择。

## 2. 相同问题与逐字比较门

原 18,545 行仍为旧 13,165 + 新 5,086 + 盒 294。数值问题仍为

\[
\min_{\lambda\ge0}-c_D^\top\lambda,\quad A^\top\lambda=0,\quad
\mathbf1^\top\lambda=1.
\]

原 \(-A\) 储存方向、147 法向坐标、148 等式、原行顺序、目标、边界以及 D 层本身都不改变。固定 body、F64 B49、参数盒、strict/weak、旧 margin 与 RN32 cushion 仍属于同一原来源。O/E 的原 RHS 不为这次数值提议重新近似。

新臂沿原代码装配同样的数组、完整保存后，在调用 linprog **之前**核对上一真实 DS 产物中的 150 份数组描述与全 SHA：148 行等式、目标、等式 RHS，总计 22,106,824 字节。任何字节身份或角色不一致即停止，不能继续求解后解释为方法差异。这个门只比较原字/metadata，不增加一次点积、旧约束重编译或 solver。

旧 347 份科学输入保持原字，另加入 DS 的八个已完成原件：PROCESS、RESULT、ENTRY、OUTPUT_INDEX、DUAL_ACTUAL_PROBLEM、原 solver return、COST_AND_COUNTS、COMPLETE_BYTE_REVIEW。新 `baseline_ds_identity.py` 完整绑定其 producer 身份、终态、manifest 与每一数值输入页。它不读新环境、Fresh6 或未曝光 holdout。

## 3. 首次 IPM 调用前固定的选项

| 项目 | 已完成 DS 臂 | 新 IPM 臂 |
|---|---|---|
| 公共接口 | linprog | 同一官方 linprog |
| method | highs-ds | highs-ipm |
| presolve | True | True |
| primal / dual feasibility tolerance | 各 1e-9 | 各 1e-9 |
| time_limit | 20.0 秒 | 20.0 秒 |
| maxiter | 1000 | 1000 |
| threads / random_seed | 1 / 0 | 1 / 0 |
| IPM optimality tolerance | 此算法不使用 | 1e-8，显式固定官方文档默认值 |
| run_crossover | DS 不需要该阶段 | 明确字符串 on |
| 改目标、缩放、增加约束或删行 | 0 | 0 |
| 初始点、warm start、重启、第二支持 | 0 | 0 |
| 调用预算 | 已完成 1 | 新臂至多 1 |

本次没有为了让 IPM 返回而预跑实例、调 tolerance 或试多组参数。选项通过正常 SciPy 接口交给 HiGHS。前端有关未识别选项转交 HiGHS 的 warning，以及任何实际选项拒绝/错误都原样保留，不静默修正。

## 4. 官方接口的实际可观测范围

核对的是当前原 4,141 文件清单内的 SciPy 1.17.0 完整源码，未导入、调用或修改它们：

- `_linprog.py`：公开 method 明确映射为 ipm；HiGHS 路径不支持该 API 的 callback。
- `_linprog_highs.py`：把 maxiter 同时传为 HiGHS 的 ipm_iteration_limit 和 simplex_iteration_limit；公开返回的 nit 实际表达式为 `simplex_nit or ipm_nit`。
- `_highs_wrapper.py`：原 getInfo 内部有 simplex/ipm/crossover 三种计数，但公开转换不同时保留前两种；非 optimal 的连续 LP 返回 null x/fun，不读取内部未公开末点。
- 官方 SciPy 1.17.0 文档说明：IPM 的 nit/maxiter 不包括 crossover，crossover_nit 的语义是 crossover 中的 primal/dual pushes。

因此新臂完整保留**公开 OptimizeResult**的全部真实字段，再单独输出：
`public_nit`、`public_crossover_nit`、两个字段是否实际出现、原返回 status/message/warnings 以及各阶段实际 CPU/wall。字段缺失或 null 如实保留；不补写成推测的零。

不把 public nit 自动重命名为“纯 IPM 步数”，因为当前源中的 OR 表达式可能优先选非零 simplex 计数；也不将 nit+crossover_nit 称为全部内部工作量。未公开的内部两个计数、factorization 数量、FLOPs 或全部 crossover 内部操作不能由这里推断。没有 monkeypatch、回调注入、私有 wrapper 直接调用、另一次 getInfo 探针或取未返回末点。

一手文档（只用于解释公开语义，实际源码身份以本地全 SHA 为准）：
[官方 SciPy 1.17.0 highs-ipm](https://docs.scipy.org/doc/scipy-1.17.0/reference/optimize.linprog-highs-ipm.html)；
[HiGHS run_crossover 参数定义](https://ergo-code.github.io/HiGHS/dev/options/definitions/#run_crossover)。
后者是发展版说明，不能据它冒称本机内部 HiGHS 的额外功能已实际运行；本合同只使用当前 SciPy 正常接口及冻结运行时。

## 5. 为什么两个 1000 不是同工作量

DS 的一次单纯形迭代与 IPM 的一次内点迭代所做的线性代数和更新不同；crossover 又增加另一类工作。共同 maxiter 是相同数值的算法截止参数，不是相同 FLOPs、CPU、函数调用数或严格相同“步”预算。

**IPM 的 maxiter 不包括 crossover。** 新臂仍使用同一个 solver time_limit=20.0 参数、worker 全局 42 CPU 秒、child 45/46 CPU 秒及 60 wall 秒，覆盖该唯一调用和后继精确工作。solver 内置时间检查不被宣称为逐指令硬中断；外层原进程/监督器上限保留，失败或超时只封存前缀。

比较将报告两臂分别实际用掉的：
1. 运行时全字资格、原输入/来源绑定及数组装配；
2. 唯一求解调用全部 CPU/wall，含该调用里的 presolve、IPM、crossover/cleanup；
3. 原返回保全和支持资格；
4. 若进入，精确消元及独立原字核验；
5. child wait4、父层增量、完整输出归档。

旧费用不重置，新费用明确追加。即使新臂成功，也只能说这个固定开发问题在这套具体算法/资源合同下得到了某结果，不能从单个问题推广算法普遍优越。

## 6. 支持门、精确算法与结论均不改

完整唯一返回先保存，之后才判断支持。完整有限的 18,545 维 x 存在时，保留所有原 F64 词，负数与非有限索引原样记录。选择仍为所有严格正浮点项、原行顺序，支持数量必须为 1..148；没有 epsilon、top-k、删小项、另一组支持或额外 solver。

正支持过多、无完整向量或非有限返回，均依旧 UNRESOLVED。负浮点词不被悄悄裁掉后称为精确解；后续精确 refiner 必须从同一原支持重新求唯一有理解并检查精确非负。

原 Bareiss 首个非零 pivot 顺序、原 bit/操作上限、精确零项移除后的满列秩论证和独立 uniform 2^-1074 原字 decoder 均不改。独立后验不复用 proposer/refiner 的残差。O/E/D/strict 的判据与第一臂相同：只有完整精确验证通过才输出相应层的障碍；没有障碍不证明可行，精确障碍也只约束原固定线性合同，不扩成 Actor/NDU 或所有权重编辑不可修。

完整原方法另保存为 `FARKAS_CORE_METHOD_ORIGINAL_ZH.md`。其中原 DS 调用配置是历史第一臂；本稿及新协议明确覆盖本次算法选择，其余精确数学保持。

## 7. 固定资源、产物与失败

执行目录冻结到任务自有的新 `/home/agent` 根，不操作任何旧云 UNKNOWN、旧 DS root 或旧 claim。新 root/claim 必须不存在，输出卷至少 320 MiB 可用，正常 create-only 父入口只允许一次 child。

资源沿用 DS：
- child CPU soft/hard 45/46 秒，wall 60 秒，AS 1 GiB；
- worker cooperative 42 CPU 秒、alarm 58 秒；
- 同原各阶段 cap：runtime 6、binding 6、assembly 6、solver 21、return 3、exact 10、independent 7 CPU 秒。这些不是可相加的额外预算；
- parent CPU soft 8，spawn 前 hard 49，spawn 后 hard 10；同原 wait4 与 wall90；
- worker 全部原始产物 64 MiB、单文件 1 MiB、1536 件；
- raw work 66 MiB、完整 frozen+raw 126 MiB、ZIP 128 MiB、最多 2200 成员。

原各输出频道上限保留。新增基线身份、逐字同题和公开迭代字段共三个小 JSON，计入已有 ordinary_metadata 2 MiB 频道，不额外申请容量。所有已写前缀、实际 counts、negative return、warning、error、ending/close 状态均保全。结束失败不因为前面的数值结果看起来好而写 success；无自动重试。

## 8. 准备状态

现在只做源文件复制/差异、AST、完整字节/metadata 冻结及 Library 保存，0新 solver/消元/模型/DP/native。最终 READY 将列全部 source/input/runtime pins、精确唯一命令、输出卷空间与 root/claim absent 观察。只有根节点审核后才能派发新臂；原 DS 完整结果保持不变。

