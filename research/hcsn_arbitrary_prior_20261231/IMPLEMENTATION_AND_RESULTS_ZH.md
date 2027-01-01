# 任意先验停止：规范实现整合与独立交叉验收

## 整合结论

采用 main 已有的 binary_stopping_field_20261231/arbitrary_solver.py 与 arbitrary_prior.py 作为规范实现。本轮独立 v3 仅作为冻结验证参考，不再发布第二套活跃 compiler。

基准 b648eab6a6f50d3cd557733480c1595c17cb6bdb 中的半先验实现尚未扩展；本轮独立实现完成后，发布前发现 main 已并行增加同目标代码及 N+1 单调求值界。交叉核对固定于 [93652f5b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/93652f5b63fef6b57266189c2afce215d990b456)。

规范来源：[求解器](../../tools/hcsn/binary_stopping_field_20261231/arbitrary_solver.py)、[只读头](../../tools/hcsn/binary_stopping_field_20261231/arbitrary_prior.py)、[实现和理论](../hcsn_binary_stopping_field_20261231/ARBITRARY_PRIOR_IMPLEMENTATION_ZH.md)。原保存记录中的 140 配置、6581 检查不是本轮重跑。

## 实际交叉验收

| 项目 | 结果 |
|---|---:|
| 输入 | 17 |
| 共同准入案例 / 状态 | 16 / 122 |
| 精确 Q 分量 | 366 |
| 独立隐藏态条件吸收链 | 32 |
| 后验、V、Q、动作、children、成功率、期望观察数误差 | 0 |
| 额外弱信号案例 | 109 内点，按规范 64 内点预算拒绝 |
| 两份 wire 格式误装载 | 双方均明确拒绝 |
| 原执行墙钟 / CPU | 0.268003828 / 0.249858454 秒 |
| 另行移址执行 | 通过，29 输入摘要不变，案例记录逐项相同 |

参照对规范策略分别构建两条隐藏态条件吸收链，用通用有理 Gauss–Jordan 消元求回报；没有复用候选后验三对角公式。没有修改旧 profile 使 109 状态案例勉强通过。

边界例 b=99/1000、p=9/10、c=1/10：初始停止，正观察后进入继续区；真实观察 Q=42713/50000=0.85426，两者均未误填上界 0.9。

从全停止出发，继续行保持 V>G，每次未稳定迭代至少新增一行，至多 N+1 次策略求值；策略阶段为 O(N²) 次有理运算。该界来自并行 main 的更强证明，也适用于本轮参考算法；它不是整数位复杂度或墙钟上界。

两份头虽然使用同一个 schema 字符串，完整 wire contract 不同，不能混用。task_identity 只绑定任务合同，完整头与持久状态还需 artifact_identity。

## 冻结原件与公开范围

[参考归档](FROZEN_REFERENCE_V3.tar.gz)保存 v1/v2/v3 源码、协议、头、结果、原 helper/理论，以及本地跨 Python 验证脚本和结果。71 个成员已逐字节回读；完整成员清单位于归档内 MANIFEST.json，[外部回执](FROZEN_REFERENCE_MANIFEST.json)记录归档身份。

v3 本地 17 案例、233 状态、34 条精确吸收链误差为零，小包络枚举 1979 策略，binary64 最大差 3.3306690738754696e-16；25/25 拒绝检查通过。[原本地结果](run_v3/RESULT.json)保持原字节。大包络没有穷举全部策略。

v1 的 Python 版本绑定和 v2 的旧 helper 多尾换行均已修复，历史原件保留。本地 Python 3.13.5、3.14.11 分别成功装载 Python 3.12.16 的 17 个头、核对 233 状态，fresh 编译字节一致；见 [可移植性记录](LOCAL_PORTABILITY_ZH.md)。不把它继承为规范实现的 native 或云端资格。

历史交叉验收及 portable 移址已在前一工作区离线前执行并回读；两份未上传结果随后随临时工作区丢失。公开 [CROSS_VALIDATION_SUMMARY.json](CROSS_VALIDATION_SUMMARY.json)保留历史派生摘要和原件 SHA-256。2027-01-01 使用未修改的 portable 脚本、协议及绑定源码完成新执行，完整新原件 [REPLAY_RESULT_20270101.json](concurrent_comparison/REPLAY_RESULT_20270101.json)通过同一 17 输入面板，29 输入摘要不变。新结果不替代历史原件，也不改写历史耗时。

## 云端与剩余边界

原 v3 Colab 请求已 PLANNED，随后 Hepta 隧道断连；实际分配、执行、回取和释放均未确认。[状态](CLOUD_STATUS_ZH.md)保留原请求身份，不能因超时创建替代请求。此前三个 R18/连续 belief Colab 请求已完成并释放，不代表这个请求也已释放。

本次统一规范入口并核对共同域；未知观察律、encoder 校准、真实费用、HIA 持久状态、原生 profile、跨任务保持和生产采用仍须独立验收。

## 已恢复发布的复验入口

[portable 脚本](concurrent_comparison/cross_validate_arbitrary_prior.py)与[协议](concurrent_comparison/CROSS_VALIDATION_PROTOCOL.json)已从完整缓存精确恢复，SHA-256 与离线前成功回读值一致。原件曾在无关工作目录、移址的规范源码和归档上实际执行，通过后 29 输入摘要不变。

[移址回执](concurrent_comparison/RELOCATION_RECEIPT.json)来自完整已观察工具输出的恢复；没有离线前独立文件摘要可比对，该来源等级单独记录。历史 CROSS_VALIDATION_RESULT.json 与 COMPARISON_RESULT.json 已无法从当前工作区恢复，未重新编造原件。新执行完整结果已另存，复验命令和身份见[入口说明](concurrent_comparison/README.md)。
