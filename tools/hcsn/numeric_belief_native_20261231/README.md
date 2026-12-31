# HIA native belief：恢复版 v2

原 /tmp 中的源文件与测试证据因环境重启丢失。本目录是根据保留的写入记录、ABI 和仍在的 Hepta 原始 P321 源恢复重建的版本。它不冒充丢失文件，也不继承旧 438 次或旧 35 次测试的 PASS。Q30 图重新生成，源码和机器码具有新身份。P321 从仍在的 Hepta checkout 逐字复制，校验历史源码 SHA256。

## 执行边界

Linux x86-64。Python 负责编译服务、参数编排、模型验证、归档和参考比较；P321 位编辑及完整 Q16/Q30 Bayesian 更新在 HIA 编译出的原生机器码执行。没有 Python 数学回退、GPU、梯度优化或生产模型激活。

本目录只实现有限假设 belief 数值单元及其接入，不代表完整 HCSN 首达/reset 动力学、通用 foundation model、多模态设备操作或自主 RSI。参数编辑引起输出变化，不自动说明任务质量提升。

## 复现

从仓库根目录运行；workdir 必须全新，output 仅允许预先存在 kernel_qualification 子目录：

~~~sh
python -B tools/hcsn/numeric_belief_native_20261231/qualify_bayes_q30.py \
  --hepta-root /absolute/Hepta --output /fresh/kernel-qualification
python -B tools/hcsn/numeric_belief_native_20261231/integrate.py \
  --hepta-root /absolute/Hepta \
  --workdir /fresh/temporary-native-work \
  --output /fresh/persistent-native-evidence
~~~

先行资格为独立的新 60 次 owned native 调用，覆盖 K=1/2/12/64、参数边界、首个观察跳过 transition、18 项拒绝且完整缓冲不变。集成另有 35 次 owned native 调用：3 次 P321 和 32 次 Q30。两批不能混称为同一次 35 调用实验。构建时的固定 admission cases 单列，不计入 owned 计数。

恢复验证使用与原记录相同的预先声明观察序列和 1e-5 最大单分量 F64 误差门槛。重复这段序列是恢复检验，不是新任务泛化或新的独立样本质量评测。

## 接入链

1. 只读调用 numeric_belief_20261231 的 compile_bank，得到 168 个 F32 参数。
2. replace_component 将假设 3、7、11 的 hazard 改为 0.25。
3. P321 原生核应用 12 个改变的字，拒绝 stale，再逆编辑逐字恢复。
4. 用实际 native 字节重建合法 Belief；旧模型 checkpoint 必须拒绝。
5. 从实际 F32 张量精确导出 Q16 p/h。验证对称 transition/emission 及 canonical latent-sum readout。先验使用精确有理数归一化后下取整。
6. Base/candidate 从 genesis 重放同一 16 个观察。原生每步与独立整数参考逐字比较，并与实际张量下的 F64/log-domain 模型比较。
7. BoundModel 将状态绑定完整模型、config、runtime 身份。跨模型 checkpoint/state 在 native 调用前拒绝。

两个 worker 使用独立子进程，并先导入本项目 tools.hcsn。hia_loader 将 Hepta 工具客户端载入唯一包名，拒绝混用另一个 Hepta checkout；从而明确解决 tools 命名空间冲突。

## P321 ABI

签名：patch_f32(readbuf patch, mutbuf payload) -> u32。little-endian。

| 位置 | 内容 |
|---|---|
| patch 0..3 | ASCII P321 |
| patch 4..7 | 编辑数 u32 |
| patch 8..11 | payload F32 字数 u32 |
| patch 12+12i | 索引 u32 |
| patch 16+12i | 旧位模式 u32 |
| patch 20+12i | 新位模式 u32 |

Payload 为 1..4096 个有限 F32 字。索引严格升序且唯一。正常拒绝保持完整 payload。状态 0=成功，10=格式，11=非有限，12=索引，13=旧前像不符。概率约束由实际输出重建 Belief 验证，状态迁移由绑定层处理。

## 证据和持久化

PROTOCOL 在执行前写入；MANIFEST 标识所有源及参数。RESULT 是新实际结果。PATCH_RESULT、Q30_RESULT、Q30_NATIVE_CALLS 保留调用及逐步比较。native 子目录保存 JSON 回执、完整 HIA 源和 so。临时日志与数据库留在 workdir，不复制进精简持久证据。仅在 Library create 成功返回后才能声称 Library checkpoint 已持久化。

哈希用于识别字节和拒绝错误状态绑定，不是签名或来源真实性证明。Q30 微小质量可能消失，u32 cursor 有上限，有限检查不保证无限时长精度。详细数值合同见 BAYES_Q30_ABI_ZH.md。
