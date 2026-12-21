# N3 v2：仅修复原 N2 动作流的身份 join

本版本承接已冻结 `1f5f389e302389217311192fa7075acfe1f0a1cd776459856c50c1edeec065eb` 的 N3 评价合同。候选仍是同一个 N2 gzip（SHA `b34630c5a9aada30226d6f23d2389e2e5a680feaa3389022e2e7ae2c80c8dc6b`）；原 177 已曝光世界、两个固定法则、原 ai395 Python3.14/NumPy/BLAS、全部质量门、工作计数和资源预算不变。

## 原失败的精确原因与保留

v1 的唯一 key `wsp4f65-n2-original-profile-actual-value177-20261221-v1` 已消费，job `1a298e8c49e-d253-3d40` 完整回收 exit 1。原 worker 在 `SavedE6Bridge.__init__` 中把 STATE_ACTIONS.u8 与 GROUP_ACTIONS.u8 从 N2 `completed_artifacts` 取出；这个集合只包含由完整文件保存 API 写出的文件，不包含这两个流。它们的真实保存身份位于 N2 `retained_scientific_files`，并同时位于完整 N2 父回执 `artifacts`。两者的 bytes/SHA 与已冻结输入完全一致。

v1 的父 CPU 为 0.074939753 秒，子 wait4 CPU 为 0.403928 秒，总计 0.478867753 秒。原数值 profile 检查已经通过。错误发生在模型解析、Actor 加载和任何价值递推之前；源顺序与原错误栈支持这些操作的 0 计数。四项 restored metadata 计数已经发生，不能称整个作业零工作。原父的 `unknown_partial_bounded_by_durable_intents_and_protocol` 状态、完整 11 件输出、失败协议和源码全部保留，不改写为成功或完整科学评价。

## 唯一必要实现变化

在 n3_bridge.py 中新增一个纯元数据绑定函数，要求原 N2 parent 完整终态、同一 N2 key、父到原 protocol 与 RESULT_PUBLIC.json 的绑定；分别从两个正确清单建立唯一 name 索引，再对这两个流的 bytes/SHA 与输入 pin 同时核验。缺项、重复、非法类型、错 bytes/SHA、父或协议不完整均拒绝。只替换此前错误的两项流查询，不泛化替换 completed_artifacts，也不降低原 candidate/admission 检查。

contract.py 只把本次科学 key 改为 `wsp4f65-n2-original-profile-actual-value177-20261221-v2`。其余 16 个运行源逐字保留；worker 数学、实际 Actor、双法则 DP、所有计数/预算和数值 profile 不变。新 source 目录用于保持完整模块导入闭包；它不是新参数候选。

新增资格只读取原 N2 三份已保存 metadata 和已冻结 pin，验证真实正例及明确的缺项/重复/错值/坏终态拒绝。没有模型/权重数值解析、H/Q 计算、Actor/DP、原生或求解器；不重放先前宿主或控制资格。旧 v1 输出继续原字保留。

## 执行与结果范围

新协议重新独审后至多启动 v2 key 一次。原冻结运行入口仍先检查同 profile、单一 CPU、256MiB 可用空间、全部源/输入 SHA；仍为最多 76,984 次实际 Actor、354 次固定法则 DP、153,968 状态更新，原 42 秒主动 CPU /45 秒软/46 秒硬预算、450 秒 worker wall/480 秒父 wait 阈值及回收计费不变。v1 与 v2 的成本分别报告，旧 key 不重放，失败不自动重试。

N2 原 223 组/289 状态 full-safe 失败不因接线修复消失。当前工作只是对唯一原点进行真实原环境评价，不选择参数、不改观测法则、不读取 Fresh6/blind、不声称候选自己的 learned law、一般 NDU 最优、泛化或部署通过。
