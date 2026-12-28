# 固定 B49 候选的 SAME50 真实浮点头验证

## 1. 这一步唯一要回答的问题

原请求 `wsp601614-belief49-colab-20261220-v1` 已经正常 Colab plan/execute/inspect/collect 完成。一次 LP、一次 F32 存储得到唯一候选：

- checkpoint：`CANDIDATE_B49.safetensors`，17592 B；
- SHA-256：`b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb`；
- 原结果：181221 B，`bf2407a0e3c776d1c17ea366e6ca32397be7caf2489d4c27d8819fe429d74e81`；
- 实际完整证据 Library：`libfile_fde3_f-661d1abb19048191b4360cd0c2475b83_8da960a3c0b48191a74898256d846263`。

该候选已经通过存储后 50 条理想 logit 区间和原始全 196 维 R4 的精确后验；原始浮点 LP 向量仍有 10 条精确规划不等式的小负 slack，故不能声称该向量精确属于规划内多面体或已精确证明最优。这里直接验证唯一已存储候选，不再次求解、舍入、修改候选或重做 logit 端点计算。

新科学 key：`wsp601614-belief49-head50-colab-20261220-v1`。准备阶段不执行此 worker；冻结源、完整输入、协议和唯一正常 Colab 请求后由 root 审查准入。

## 2. 输入和身份

共 16 个包成员：worker、原始 `head_numeric_profile.py`、已核纯整数 `exact_numeric.py`、本文、协议，以及 11 个数据/来源文件。11 个角色是 CANDIDATE、BP4、R、H50、HEAD_ROWS、Q6、HEAD_RESULT、B49_RESULT、B49_PROTOCOL、OLD_PROFILE、ACTOR_SOURCE。

- H50 是原 2288 行当前 H 中已经冻结的 50 行原字节，50×48×8=19200 B。每行逐 SHA 绑定原实际 head 的 ROW_READBACKS；未重新计算表示、tanh 或第一层。
- HEAD_ROWS、Q6、HEAD_RESULT 与原 B49 协议的完整输入 pins 相同。合法动作、原目标、原状态身份与顺序均来自既有记录。
- OLD_PROFILE 必须正好是原 HEAD_RESULT 清单中的 CURRENT_HEAD_PROFILE_BEFORE.json；旧平台镜像路径仅作来源数据，不到旧路径加载 DLL。
- ACTOR_SOURCE 为原 joint_deploy.py。原具体算式与本次调用序列的源码对照，均在执行前审查。
- BP4、R 均为原 F32 checkpoint；候选只允许改 W2 的第 4 行及第 4 个输出偏置。完整允许字节区间为 [17384,17576)、[17588,17592)。全 checkpoint 的其余字节必须完全等同 BP4。

所有 16 件在云端 import 科学源前逐大小/SHA 验证并设只读；worker 再验证全部数据/源，执行后再次核验。协议不依赖路径改名产生的新身份。

## 3. 真实头前的有限整数门

复用 exact_numeric 的 IEEE 整数解析，不执行其 RN32、logit、atanh 或 patch 函数。只重算一次候选完整 196 个参数对原 R 的精确平方距离，包含四个偏置；必须不大于 16，并等于已存候选后验给出的原分数。

候选完整 SHA 必须与上节一致，候选来源必须是原实际完成、仅一次 LP、仅一个 F32 候选、零实际头的结果。不得以原 LP 的 status=0 替代原字验证或半径门。

50 行的 H 原字、300 个旧 Q 原字和原目标/合法动作元数据逐项核对。旧 190 条数学比较、旧 logit 端点、旧 Farkas 证据均不重算。读取已存旧动作标记，确认原基线在这 50 行上为 46/50；不再次执行基线头。

## 4. 实际数值运算

每行采用与原实际 head 相同的 owned、C contiguous、aligned 数组布局：

```python
out = n["w2"] @ h + n["b2"]
p = float(1 / (1 + np.exp(-np.clip(out[3], -700, 700))))
q = [0., *out[:3].tolist(), 1 - 2*p, 2*p - 1]
```

W2 为 4×48，b2 为 4。v2 在两块实际 np.float64 数组构造完成后，逐 8 字节比较其 196 个词与原 F32 位字的纯整数精确提升结果；该映射包括 ±0 及所有有限 F32 次正规数，不进行任何新的舍入或浮点探针。通过才称本次参数提升精确，否则在任何 head 之前拒绝。该门不证明全域 DAZ/FTZ 控制，也不改变既定 NumPy 加载路径。H 为原始 binary64 行复制，原字一致。没有 H 乘算或 first-layer 调用。

为保存调用 journal，clip、exp、除法表达式被拆成临时值；算子、输入类型和执行顺序保持上述公式。两条 terminal 分别记开始/完成，使用同一个已转 Python float 的 p。禁止把理想 sigmoid 或存储 p 的单调变换替代这里的 np.exp。

合法动作升序扫描；仅严格大于当前最大值时替换，所以平局选择最小动作索引。每行另外对原目标与每个合法竞争动作作直接浮点比较：

- 竞争动作索引小于目标：目标必须严格大于；
- 竞争动作索引大于目标：目标大于或等于即可。

独立目标比较是否全部通过必须与实际 argmax 目标相等相一致。所有原字 OUT4、P、Q6、完整逐行记录和比较记录保留。

## 5. 精确调用预算

| 类型 | 最大/完成要求 |
|---|---:|
| 唯一候选 checkpoint | 1 个既有文件；新生成 0 |
| 精确全 196 维半径复核 | 1 |
| 实际 F64 参数数组与整数 F32 提升的原字核对 | 196 字 |
| 四输出逐行 head | 50 |
| np.clip | 50 |
| np.exp | 50 |
| 原 sigmoid 除法表达式 | 50 |
| 两条 terminal 表达式 | 100 |
| 合法动作 argmax | 50 行，190 次内部候选比较 |
| 原目标与合法竞争动作直接比较 | 190 |
| 旧原字 Q6 来源验证 | 300 字 |
| 候选 Q0..3 与已存基线原字比较 | 200 字 |
| 原始 BP4 新 head、H、Actor、DP、world、labels、solver、训练 | 0 |

190 次 argmax 内部比较与另外 190 次目标谓词是不同的读取验证操作，显式分开计数；不把它们混称只有 190 次总浮点比较。原始数学问题的旧 190 条推导没有重跑。

每个模型调用前写入并 fsync journal，再写完成计数与输出；若被终止，started 与 completed 的差异如实保留，不自动补跑未完成行。

## 6. 当前运行数值 profile

原 3055 B profile helper 原字使用，SHA `881df5dc9c13cac5dc50812a796dfc31ec24cf48ebb30058418815222a67f11d`。在本次 NumPy import 后及全部 50 行后记录：

- Linux x86_64、little endian、binary64；
- libc/libm、Python、NumPy core、实际 BLAS 镜像的大小和完整 SHA；
- FE_TONEAREST 实际 fegetround；每行关键操作前后复查；
- 全部 6 个线程环境变量为 1；
- 原始 threadpool_info 查询实际所有 pool 的 num_threads=1；
- 单 CPU affinity 与实际线程数。

旧 OLD_PROFILE 与当前完整 profile 分别保留，并逐顶层字段标出差异。本次 helper 合同相同不等于历史平台同源。没有验证全候选 FP 点积误差或 FTZ/DAZ 控制，也不据此宣称全域排除或全域数值正确性。

threadpoolctl 的 libc inventory cache 使用已加载 libc.so.6 的 RTLD_NOLOAD 句柄，防止 ctypes.util.find_library 另起 ldconfig 子进程；实际 threadpool_info 和 num_threads 原生查询不替换。记录实际 threadpoolctl 模块路径、大小、SHA。若该现成 API、libseccomp.so.2 或环境门不满足，保留失败，零安装、零替代 profile、零自动重跑。

## 7. 资源与调用隔离

优先标准 HeptaCompute 普通 Colab inline 路由；完整内联源码必须不超过 262144 B。固定 16 输入源码包，无 private-input stage、adoption 参数或账号轮换。外层普通 runner timeout 90 秒；h controller 600 秒仅覆盖常规 plan/allocate/bind/collect I/O。

科学子进程在 exec 科学 worker 前已设：

- CPU soft/hard 45/46 秒，wall 60 秒；
- AS 1 GiB，FSIZE 每文件 4 MiB，NOFILE 64，CORE 0；
- 1 个允许 CPU 的 affinity，nice 15；
- 内部 CPU 39 秒、wall 49 秒的检查点，不宣称这是额外内核总额。

科学 worker 在 NumPy 或纯数值 helper 导入前安装 Linux seccomp，拒绝额外进程、原生线程、网络和 io_uring；Python audit 额外拒绝 SDK/solver import 与进程/网络操作。既有库缺失直接失败，不在科学进程中安装依赖。

封套仅启动 1 个科学 child。父进程 RUSAGE_CHILDREN delta 不宣称是独占每 pid CPU 或 cgroup aggregate；主报告以 worker 自身 CPU 和实际 OS 限制为准。封套归档耗时另记。

## 8. 输出与判定

无论科学成功、目标失败还是运行异常，固定收取 OUTPUTS.zip 与 SUPERVISOR_RESULT.json。ZIP 包含所有实际生成输出及逐文件 SHA 清单，不递归包含自己，不包含最终 SUPERVISOR 本身；源数据完整包由冻结 inline 和准备归档保留。归档不全必须明确标记，不能冒称完整。

候选实际 50 行全部目标通过，需要：

1. 固定候选、非 B 原字和原 R4 前门通过；
2. 原 50 行实际调用完成；
3. 全部原目标和合法动作比较通过；
4. 数值 profile 前后不变；
5. 原输入/源/资源门最终核对通过。

候选 Q0..3 可能因新执行镜像与旧 executor 不同而出现原字差异；200 个字全部保留比较。即使全部 50 行目标通过，也只报告本次已观测 profile 下的有限结果，并与已存旧 46/50 作有来源限制的描述。未做同新平台的 BP4 重执行，不宣称匹配平台的因果质量增益。

该 50 行是已曝光、有原目标的有限集合，不是 OOS。full2288、完整 Actor、NDU、交易收益、实际部署资格始终 false。本步不改候选、不增加第二 arm、不重复旧 unknown joint Q+B 任务。失败保全并保持零部署。若成功，下一步只能另行冻结同一候选在原完整保护集上的验证，未经审查不得启动。

## 9. 未执行 v1 与 v2 的边界

v1 完整准备原件及 Library 记录保留，未进行 plan/execute/head。Root 的纯 AST 审查发现 v1 worker 的 ROWS 字面量误漏原状态 2131，只有 49 项，协议及 HEAD_ROWS 均仍是正确 50 项；原输入门会在 head 之前拒绝。v2 从冻结原协议恢复准确 50 项，并在准备阶段纯 AST/JSON 读取中断言 literal_ROWS==protocol50==HEAD_ROWS50，不重筛状态或标签。

v2 同时补充上述 196 个存储字比较及对应计数、方法与协议绑定；11 数据输入、候选 SHA、科学 key、50 状态、模型调用预算、资源封套均保持。所有准备版本合计仅允许一次科学执行。该修订没有运行任何新数值测试。
