# Task B：未来输出组合的真实 owner 收集候选

日期：2027-01-02。本文对应原始模型族与未来目标的新任务；目前源代码已形成，实际 owner/神经网络执行资格尚待完成。

## 已固定的任务

- 图像输入是已见第 3 帧的固定灰度裁剪，目标改为未来第 4 帧；视频输入为帧 0—3，目标为帧 4—7。
- 27 个计划为图像 absent/learned/persistence，与视频 absent 或 learned/persistence 的 1—4 帧前缀的笛卡尔积。
- 复用原 image/video checkpoint。图像 learned 分支仍是原重建 decoder，将按新未来目标实测；没有把它重新命名为已训练未来模型。
- 初始训练结果收集预先固定 learned/learned/full4 与 persistence/persistence/full4，逐一执行原 21 条训练 capture；每个 capture/window/model 都成对保留。
- 固定收集不做 NDU 选择，不调用 native，不提供最优性主张。后续需要独立 terminal scorer 和新 paired training bank，不能复用旧 frame3 的图像零误差。

## 真实执行链

新增适配器把实际 raw provider 延迟到原 owner 对整批操作完成预算预留后，校验全部四个绑定成员、原始 epoch/revision/state digest、已承诺计划与当前 slot。持续保持 learned 或 persistence 分支，不允许同一次请求中换模型或跳步。

控制器使用原 JointOwner、JointForward、持久状态和 outbox。每个输出先提交到原 outbox，再按 operation ID 重新读取并比较 typed tensor digest，随后按未来帧号序列化。独立 forward hooks 在真实 stem/head 入口检查整批 pending 票据与全部已预留的物理成本。

四条物理轴是实际 dense MAC、神经根调用数、stem events 和逻辑输出字节。模型加载、原始字节读取、归一化、clone/hash、SQLite、序列化、冷恢复和对照验证是额外主机工作，会单独记录；persistence 不等于零 CPU 成本。

原始失败尝试保留完成 hook 计数和可能未知的部分工作，不自动重放。返回 raw 后即计数，即使验证失败，也不回填为从未读取。strict JSON 同时拒绝重复键、NaN/Infinity 和有限字面量溢出后的 inf。

## 当前已执行与待执行

之前的结构资格通过 174 项，范围限纯目录、协议和合成 scorer，不覆盖本次新增 owner 模块。

prepare_future_context.py 已对 21 个原训练 capture 一次读取过去帧，计算固定归一化 frame3 的 typed digest；0 模型、0 Torch/NumPy、0 owner/native、0 未来目标。原 165 源及候选相关源前后共 168 项身份相同，输入身份前后相同。该准备工作有单独时间和读取成本，不作为免费执行能力。

本次新增 owner/collector 源仅完成 AST 和代码审阅；真实执行、冷热恢复、异常路径和成本对齐将在新冻结版本上独立资格验证。不得把源码存在或旧结构结果记作新执行通过。

全目录 NDU 选择还需要真实成对未来损失、新 native 资格、六组任务预算、完整组间 regret 检查，以及真实 owner adoption。这些不由固定收集自动满足。
