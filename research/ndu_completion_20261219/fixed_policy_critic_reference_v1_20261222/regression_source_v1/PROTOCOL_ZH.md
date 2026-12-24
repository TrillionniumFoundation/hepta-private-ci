# 固定政策 API 的有限回归协议（SOURCE ONLY）

本包尚未运行。根代理完成 core 与本包的发布/完整回读后，另写固定 AUTHORIZATION 再唯一派发；当前 source freeze 只做 AST/JSON/字节，不触发该派发。

## 实际执行对象

- core_source_v1 的三实现已冻结：显式固定政策 Vπ/TπhatV、旧 residual/D、语义双射与 b/ε/E。
- regression_cases.py 预定16个新合成回归，其中 incomplete_or_invalid_inputs 包含7个逐项固定拒绝控制。
- run_regressions.py 复用原 Budget、fixture、backup/evaluate 和 Writer。原 evaluate 在两种最优语义上继续按原函数运行；只调用这些库函数，不调用原 run_reference.main、旧11例 main 或任何 Native/Rust tests。
- 原有 rank/MP1/Q32/paid-stop 结构界保留。为贴合 Q32 的 [-1,1] 奖励合同，最优表误充旧政策反例统一按1/16缩放：错误根 +9/16，真实根 −1/16。
- 真实训练 seed、NPZ、梯度、LP、模型和端点均不读取/运行。

## 回归覆盖与范围

PLAN.json 逐项映射此前11例。核心实测目标包括：
1. 保留合法 V* / T*hatV 与新增 Vπ / TπhatV 的不同 quantity；
2. 最优 residual=0 不能填成旧政策 D=0；
3. 坏后继与未访问 critic 的负影响、终端 critic 与终端模型误差；
4. 正的全状态参考改善门不自动设置共享 θ、真实五门、mean MAC 或最优迭代字段；
5. policy frame 改变时原 Native IDs 不同但显式完整语义对齐有效；行序不影响根判断；部分覆盖拒绝；
6. 不同条件分母的整数随机政策先组成真实联合概率，再计算 CE；与动作 CE 平均严格区分；
7. 显式双 evaluator 误差、None/缺状态/缺动作/零概率/布尔权重/513-bit负例/未知scope按预定错误拒绝；
8. η、输入契约不同与一般 driver 不在这个同物理 entropic 比较 API 内，明确拒绝。

一般 Z-driver、L>1、min 型比较等原理论例子没有被此 CE 实现代替；它们的数学检查仍是另一个已冻结11例请求。根已报告该11例实际全通过并完成发布/读回；本包不会重复跑它。比较器只处理固定政策表，未证明任意表由同一共享 θ 实现。

## 冻结预算

H 60秒、256MiB、CPU100%；全程序45秒，Budget 起点改为本入口初始 monotonic_ns，包含源准入时间。最多1000000 interval ticks、50000 backup atom visits、200000具名 fixed-policy steps、8MiB总原始产物。每案例另报 fixed_policy_registered_steps 与具名 counts 差分，最终另报 fixed_policy_steps / fixed_policy_counts；不依赖原 Budget.snapshot 自动包含新增字段。具名步骤不是所有 CPU/GCD/整数运算费用。

使用原158文件 Python/stdlib 身份，合计30395828 B，最大7477160 B；逐文件流式核对，单文件读帽32MiB。数学源码与原件原字节前后核对；无安装、联网、删目录、修改原源或源 pycache 写入。外部界的512-bit准入与固定513-bit拒绝 fixture 分开，不把拒绝输入当已接受界。

每案例保留完整固定输入、结果/trace、实际费用；非预期异常保留 partial_evidence 与已完成案例，后续标 not_run_due_prior_failure，不重排、不调参。passing 表示预定回归结论相符，不是一个真实生成候选通过五门。

## 唯一准入与终态

固定 AUTH 路径：
/home/qian-qi/.cache/ndu-fixed-policy-critic-reference-282018167c22-v1/regression_authorization_v1/AUTHORIZATION.json

字段严格为 schema、source_manifest_sha256、core_manifest_sha256、core_publication_commits、regression_publication_commits、parent_authorized_unique_run、run_id。core SHA 已固定为 0ab0484754a1fc8ea128b12cda31e0bb58ddcf5a9fbf0621c551f4b5e7ff53e8；两组 publication commits 必须由根填实际完整40hex。run_id=fixed-policy-critic-reference-v1。

新独占输出目录为同父根 regression_run_v1，存在即拒绝，不清旧目录、不换key。REQUEST.json 固定唯一 H key；失败/UNKNOWN 只读同一实际job，不自动重放或启动下阶段。

RESULT 已 fsync 后、stdout flush 后均核全局45秒截止。即使文件/日志先写了 passed=true，也必须实际 H exit0、complete/durable/terminal-confirmed、双EOF及 RESULT 同时成立才通过。最终 guard 失败实际非零；根保留完整原件，不回填旧结果。

SOURCE_MANIFEST 的 SOURCE_ONLY 是本冻结时状态；后续授权/运行产物独立保存，不修改原 manifest 来假称已经执行。
