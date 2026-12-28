# 三根 WAIT 闭包的 31 行原 Actor 捕获与 2272 行输入版本

本封套准备一次 31 行真实 BP4 Actor 被动 H 捕获和确定的标签合并。它不求权重、不执行新的策略或价值 DP、不生成新世界。原 2241 行输入及其不可行性证明完整保留，新输入采用独立版本。

## 只读索引核对已经完成

原 Boolean v3 的协议为 71d1565c5d619537abf899183c957b2e2622382508e27417c61565c9f27f8d69。三个强制 WAIT 策略闭包分别有 9、9、16 行。原 H2241 和原 SQ 两 law 闭包在这三个世界都只包含 root 0。全部 31 个新增 domain/world/state 身份与原 2241 行无交集，新增行之间无重复。

准备期从原 NPZ、原 selector、v3 的完整原策略和见证核对了索引，0 Actor/head/H、0 support/Boolean/value DP、0 优化器/随机数/策略选择。旧 row-identities JSON 由原数组和 selector 确定重建，其整文件 SHA 精确命中原 3de2167b…61213；没有用另一个身份表代替原件。执行仍读取并核验原完整身份表。

| 世界 | fresh 完整 world index | 原合并 root 行 | 原→新标签 | 新 H |
|---|---:|---:|---|---:|
| iid_43 | 43 | 1847 | SUBMIT_1(5)→WAIT(1) | 8 |
| iid_49 | 49 | 1948 | SUBMIT_1(5)→WAIT(1) | 8 |
| ood_51 | 115 | 2202 | SUBMIT_1(5)→WAIT(1) | 15 |

ood_51 域内编号是 51，完整顺序编号是 115。global_state 保留原 56392 状态的 prefix offset，不给原状态重编号。新增行按上表世界顺序及每世界已冻结的递增 state 顺序追加至 2241…2271。

## 原 Actor 与算术合同

读取原 desktop 的 fresh128 353 文件清单、三个 world tar、完整 BP4 checkpoint SHA 1bdaf05d…5b134，以及原 Actor 源定义。每 tar 的 FULL_FORWARD.private.npz 提供五个 baseline 字段：q[6]、belief、logit、mass[33]、bank[9]。沿用原 world_arrays，验证全部 NPZ 角色/形状/dtype、原 legal masks、原 BP4 全策略 SHA、tar 内五项内容 SHA。

使用 /tmp/wsp2a7-matched161-environment-v1/venv/bin/python -I -B。NumPy 2.3.5、SciPy 1.17.0、Python 完整字符串、NumPy/BLAS/libm/libc/解释器二进制、FE_TONEAREST、affinity 0…47、六项线程环境与实际线程数，均须与原 profile 91eb9712…0df3a 完整相同。affinity 覆盖 48 个 CPU，不称单物理核；BLAS 为一线程。

本次保留原数值环境，不以云 eligibility ready 代替已验证的数据输入和 Actor 数值合同。31 次小捕获无需迁移或重新训练；不声称重新验证了云输入路由。原 H854 的可复现结果不能替代本次前后 profile 与逐字段位门。

八份原 capture/Actor/codec/profile 源逐字沿用。新编排调用原 predict；被动 proxy 返回原 tanh 对象，不在第二矩阵乘法前另做计算。原 AST 必须为 4b566585…1a0ac。BP4 四张量与物理模板在前后核对，不编辑参数。

## 第一次新 forward 之前

核验全部源、声明和输入 SHA；绑定原 H854 的 RESULT/receipt/freeze、原 v3 RESULT/receipt/输出 manifest/协议/源 manifest；核验三个新完整策略和 Boolean 见证。v3 receipt 的终态键实际是 returncode，没有 result_sha256；H854 receipt 使用 exit_code/result_sha256，分别按原 schema 处理。

验证完整 2241 元数据、三个原 root-only 闭包、31 个新增坐标的完全无重叠。原三个单根 CAPTURE 文件与原 FULL_FORWARD 作 15 个保存字段逐字检查，并与旧合并的 H/q/mask 对齐。三个 root 只复用 H，0 新 root forward。

在 CAPTURE_SELECTOR_FROZEN 中写出实际待捕获 31 行和计数，才调用 Actor。新成本精确为 31 Actor、其中 31 原 head 与 31 被动 tanh、155 个新字段逐位检查、31 个原 BP4 first-legal 动作对照。目标动作来自原 v3，不依据新 H 改动作、换世界或选候选。

## 输出和合并

每世界 worlds/{tag}.CAPTURE31.private.npz 保存实际 H、五个输出、mask、旧 BP4 动作和固定标签。FRESH31_CAPTURE_INPUTS.private.npz 保存新增行。H31_CAPTURE_FROZEN 先固定实际 H，再合并和做 alias 诊断。

COMBINED2272_PROTECTED_INPUTS.private.npz 保持原十个角色和 dtype。前 2241 行所有 H/q/mask/domain/world/state/global ID 逐字保持，reference_head 与 old1387_target_position 同样保持。唯一旧数值标签变化是 1847、1948、2202 三行 5→1。其余旧标签不动，新增 31 行后形成 design1387 + fresh885。

新身份表保持原四键/六键结构；三根 source_policy 更新为 FORCED_WAIT_V3，新 31 行也明确这个来源。其余 2238 个旧身份字典不变。MERGED_INPUTS_FROZEN 独立记录旧 NPZ/身份与三项变化，不覆盖旧文件。

全部实际数组/标签先冻结，再做一次 2272 行 H49原字节 + mask原字节 + 固定 q[0,4,5] 原字节分组。冲突与无冲突都如实保留；无 alias 冲突不能证明共享 Q147 可行。只读旧 2241 行保存 q 的 argmax 用来统计相对 BP4 的标签变化，记录为 saved_score_argmax_rows，不重算 dot，不选择新目标。

## 限额与成本边界

一个原 venv 进程，共享硬 CPU 30 秒、AS 512 MiB、从 launcher 启动计 wall 60 秒。源 ZIP≤262144 B、解包总源≤2 MiB。原 desktop /tmp 执行前至少空闲 16 MiB；单输出≤2 MiB、总输出≤8 MiB。没有 solver 子进程，初始绑定读取是有界的；墙钟 timer 在解包校验后按从启动已用时间扣除后启动。

新增 H 原始数组为 31×49×8=12152 B；合并 H 为 890624 B。合并十角色原始数组总计 1,055,784 B，实际 NPZ 由原 NumPy 编码后报告。源包不携带原大 NPZ/tar；科学输入原地只读。workspace 只放小源/协议，原输出留 desktop 后按 SHA 回收并保存 Library。

任意输入变动、位差、schema 错误或限额失败均保留原失败与已完成计数，不改容差、不扩大范围、不自动重跑。未知启动仅原 key/full payload 对账。成功为 31 新 Actor/H；0 新 Boolean/value DP、support、优化器、梯度、native、entropy、世界、参数编辑或模型 checkpoint。

## 结论范围

原 v3 的抽象策略在支持并集上闭合，并具有每个原固定 law 的非负单步包络见证。相应固定-law 根值保证仍以共享神经策略能实现完整闭包动作为前提。本次不重新计算值，不声称 switching-law 混合回报保证；两个 law 是同世界的配对结果，128 世界已曝光。

原实际 F32 不可行性限定旧 2241 标签、固定 H/B/已资格化算术和 full196 到 R 的 L2≤4。后来理想实数线性 WAIT 头的精确零法向证明可覆盖相同旧标签的任意半径，不能把这个理想结论外推为无界实际 FP64/F32 不可行。新 2272 标签是独立问题：本次只形成真实且可审查的 H/标签输入，不产生或证明权重解。

