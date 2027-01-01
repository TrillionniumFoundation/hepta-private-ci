# Q16 HIA 64 词有限执行：Root 入场审阅 V1

## 结论与边界

已全文审阅执行协议、10 步请求序列、source freeze、64 词 workload、64 词字面预言及原 Core；已核对服务返回的 objective/workload schema、examples、backend profile。允许按原准备包进行一次正常有限样本链。此结论不扩展服务的准入权限，不赋予 checked-shift 独立机器证明，也不声称已执行。

准备树：d3e053fb3d6ddd43c877f25954e4691bc72214e0。
Core：5120 B，SHA256 1f16db92b53c6229d996513abd1d06cfb6b71298f4b80f43811114580aac594e。
协议：11683 B，SHA256 52cb8f6b585d88562bd78c161bd79390ca6e8dbc0d488988e93840e75187d664。
请求：13501 B，SHA256 e0e12293b185d53af1e12230998d7b792bb984baeefc7cc052176a13e4fba8c4。
冻结表：5584 B，SHA256 92d9e9185d0e51c5b90b61c6f758063dd0cd31707637b3ad0afda9472d960bbc。

## 源码数学核查

公开入口先将 raw 的符号位去掉，以 0x43800000 为含端点的合法上界。非法 word 在进入 helper 前被置为零，最后返回 0x80000000，因此 eager select 不会让非法指数进入危险 shift。合法量化结果属于 [-2^24,2^24]，与 sentinel 不重合。

helper 的右移量截在 [0,25]，左移量在合法入口下为 0 或 1。所有 checked shift 的 count 小于 32。指数不超过 109 时，截到 25 的右移配合 M<2^24 给出零，覆盖所有 subnormal；其余右移按商、余数和奇偶实现最近偶数舍入。最大合法输入 256 产生 2^24，负号通过 u32 模减表示。twice_remainder 与 rounded_quotient 在这些范围内不发生损害数学结果的溢出。该核查针对公开入口可达状态；不把内部 helper 任意 u32 调用扩展为合法接口。

64 个固定字面预言与 workload 的 raw/expected 值逐项相同；涵盖 52 合法和 12 sentinel。此处只做文本及数值表示对应检查，没有运行生产 helper、模拟 Core 或生成新预言。

## 正常合同核查

实际返回的 backend profile 包含 checked shift 与 call；其 direct 路径允许整数 scalar ABI。已读取的 examples 给出 core_admission + encoding_check 的 objective；workload v1 允许 64 个带 expected 的 u32 case。准备包沿用这条普通有限观察路径，不修改 scalar-call checker 的 opcode 范围、effects 或安装选择。

baseline/candidate 使用同一个 Core 和同一个 native artifact，验证的是这组有限输入的正确输出及正常链可达性。不能将同实现 encoding 重发射当作独立机器证明，也不能报告优化收益。原 unsigned scalar-call profile 不含 shift 的事实保持有效。

## 执行约束

固定 10 个 mutation 请求、稳定 key、原 64 词和全部限额；按已完成原 response 的真实 issued reference 替换准备占位，派发前保留完整实参。每步核对完整原响应及安装身份，失败或拒绝停在原任务上保留证据。accepted/unknown 仅观察原身份，不另起 key、扩预算或更换路径。

context 300 秒、native 共享 wall 10 秒、地址空间 256 MiB；0 warmup、1 repetition、1 candidate。完整完成时为两角色共 128 VM 入口调用和 128 native 入口调用。emit 与 encoding 重发射/链接的费用分别保留。CPU/RSS 或日志正文未由服务提供时记为未知，不从 hash、FFI 时长或默认限额推断。

原件收取沿 issued cursor、每页不超过 65536 B；客户端原定 16 MiB/512 页上限不构成删除服务器原件的理由。不得 adopt、切 slot、改变 runtime 配置，亦不得触及新64模型实验及历史 UNKNOWN 作业。

本文件是执行前审阅；后续原终态、逐词结果和完整费用另行记录。
