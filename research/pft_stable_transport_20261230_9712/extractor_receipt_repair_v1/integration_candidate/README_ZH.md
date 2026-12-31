# 真实 Laya checkpoint 的冻结特征提取

本模块调用已经冻结的原部署 `load_verified_laya(..., enforce_gpu=False)`、
`ResidentDecisionCell` 和 `encode_rows`，在隔离 CPU 事件中提取真实前向中间量。
原部署六个源码文件保持逐字节不变。新脚本不创建优化器，不写模型或生产服务。

## 已完成的验证与执行状态

`metadata_preflight_v3` 已验证六个部署源码、base manifest 的规范身份、两个
adapter 的文件与 candidate 身份、32 个构造样本、16 个保护输入及 1 个开发输入。
该事件没有导入 Torch，模型载入与前向次数均为 0。它不构成真实模型运行结果。
真实执行只有在外部 admission、依赖安装和 root 冻结计划完成后才允许启动。

开发输入与另一个历史已应用训练区间重叠，因此本模块始终记录
`independent_evaluation_qualified=false`。保护与开发数据严格只有输入字段；
开发标签不读取、不传给后续编辑器。构造集标签单独作为 `training_labels`。

## 两个父模型与计算计数

两个父模型各自重新载入相同的完整 base，再通过原接口恢复各自 adapter。
配置父模型保留原四个 tensor 的 mask，最近保留父模型保留原六个 tensor 的 mask。
配置父模型的 action adapter 为原 `ResidentDecisionCell` 初始化的零有效增量，
输出中仍记录其真实因子，以便重放；这不改变原四项 artifact mask。

每个父模型分别对 32 个构造、16 个保护及 1 个开发输入做 batch-one FP32 CPU
前向，完整完成时为 **2 次模型载入、98 次完整前向**。每个载入、编码、前向、
参数完整性检查与序列化阶段记录 wall/CPU 时间。R2 修订分别记录 attempted、
API-returned 与 validated；原 model_loads/full_forwards 是 API 返回数，新
validated_model_loads/validated_full_forwards 才表示相应检查完成。后续序列化
或完整性失败不会抹掉已有计数，也不会仅凭计数完整就宣告整项任务成功。

原 base 参数保持其冻结属性；adapter 的原 `requires_grad` 属性保留，以兼容
原接口基于该属性定义的 `trainable_state`。整个执行禁止梯度并使用 inference
mode，结束时复核 base 哈希、所有 adapter tensor 哈希以及全部梯度均为空。

## 捕获位置与输出格式

每个父模型输出一个 `*.features.private.npz`，含三个 partition：

| 数组后缀 | 形状 | 位置或用途 |
| --- | --- | --- |
| `features` | `[n,7,768]` | 实际 `scorer.3` 输入，已经通过 GELU |
| `scorer1_input` | `[n,7,768]` | 实际 `scorer.1` 输入，已经通过 LayerNorm |
| `scorer1_preactivation` | `[n,7,4]` | 实际 `scorer.1` 输出的可编辑前四行，GELU 之前 |
| `scorer1_base_preactivation` | `[n,7,4]` | 同一次前向中原 base Linear 输出的前四行 |
| `logits`, `probs` | `[n,7]` | 完整前向价格 logits 及 softmax |
| `action_input` | `[n,772]` | 实际 action 首层输入 |
| `action_prelinear` | `[n,256]` | 实际 action 末层输入 |
| `action_logits` | `[n,2]` | 实际 ACT / ESCALATE logits |
| `pooled` | `[n,768]` | action 输入中的固定 pooled 表示 |

另外保留 token IDs、offsets、marker positions/mask、qtype、精确顺序的 row IDs
和私有原始输入 JSON。原编码器拒绝截断，最大 token 数 1024；保护和开发 JSON
均通过字段白名单检查。所有捕获来自同一次完整前向，不另跑 encoder。

共享 `head_weights.private.npz` 包含原 `scorer.3`、action 两层的 base 权重与偏置，
`scorer.1` 前四行 base 权重/偏置及两父模型原 adapter 因子。层范数顺序固定为
`scorer.1`, `scorer.3`, `act_head.2`。范数来自恢复父模型后的原 `norm_report`，
以 FP32 有效权重合并后再转 FP64 的结果为参考。

只保留四行 preactivation 已足以研究原 profile 的 rank-two 四行编辑：该编辑
只改变这四行的 GELU 输出，其余 764 个输出直接使用真实 `features`。这样既保留
准确的非线性 head 重放所需信息，也不重复保存不可编辑的 preactivation。

V3 额外捕获原 `scorer.1.base` 的真实前四行输出。FP32 中从完整 preactivation
减去旧 adapter 不能唯一恢复 base 输出；仅重算四行 GEMM 的舍入也可能与原完整
GEMM 不同。保留实际 base 分支后，候选可以只替换原 adapter 分支并沿原次序相加。
每个父模型仅增加 5,488 字节张量载荷，不增加前向次数。V2 文件保持不变。

`binding_json` 为 canonical JSON 的 uint8 数组，绑定 base/candidate/adapter
身份、源码与输入 SHA256、partition row ID 顺序、原 tensor mask、dtype/device、
提取脚本身份及外部 admission receipt 身份。共享 head 的 binding 是两个父模型
binding 的映射。后续编辑器必须核对这些关系，再进行实际 FP32 suffix 重放。

## 真实资源 admission

`verify_admission.py` 不签发 admission。它在任何模型 import 前，核对外部
wrapper 的已留存 receipt 与实际同 PID / `/proc` starttime、冻结源码与计划、
当前 cgroup 成员关系、8 GiB memory.max、one-CPU quota、单核 affinity、nice 15、
继承的 RLIMIT、主机 MemAvailable，以及跨 exec 保留的任务锁。

任务锁检查读取 inherited fd 的现存 FLOCK 记录，并用独立 open 的竞争请求确认
锁已被持有；检查器不会补发锁。锁只属于本任务，不占用生产训练 lease。
wrapper 的 900 秒绝对 monotonic deadline 跨 exec 继承，child 使用剩余时间，
不会重新开始 900 秒计时。H 进程外层 timeout 为 960 秒。

私有 CPU600 的模型编辑阶段与这里的 base 特征提取是不同事件。完整 base 已在
获准的 ROG 路径中，本模块不将它拆分上传以回避 Colab 输入上限。

## 文件预算

`ARTIFACT_BUDGET.json` 是基于声明形状的字节预算，不是模型实验。
按最大 token 数与绑定信息上限估算，单父特征 NPZ 上界 3,054,715 字节，
共享 head 上界 975,710 字节；两父、head 和 256 KiB terminal 预算共
7,347,284 字节，低于总 8 MiB，且每个输入文件低于 4 MiB。
实际序列化仍逐文件与总量检查；任何越限都会失败，不截去科学数据来通过限制。

公开源码、说明和预算可进入 Git。原始输入、adapter、运行计划、特征、head 和
含路径的 terminal / admission receipts 留在私有证据包中。

## 终态与依赖准入修复 R2

当前 extractor SHA-256 为 `a71e425c7db438b4e1dca0b0f8409ee38dc152626b2d63663dc9696ea8231563`。
新的 `RECEIPT_REPAIR_QUALIFICATION_V1.json` 记录一次标准库有限资格：22 案例、108 断言通过，模型/前向/科学库导入均为 0。历史 `VALIDATION_SUMMARY.json` 原字节保留，其 metadata-only 结果不升级为本版本的真实模型资格。

终态文件失败时至多尝试一次独立 64 KiB stderr JSON，保留首次请求状态和部分计数，不覆盖部分文件；回退自身失败仍退出 1，未知字段由外层终态承接。64 KiB 不代表整个 stderr 的总上限。

新计划必须提供完整非空的 `expected_package_versions` 六键：torch、laya、transformers、tokenizers、safetensors、numpy。在本模块科学库 import 前核对实际 distribution metadata；`--validate-only` 仅核锁格式，依赖验证标志仍为 false。完整成功要求三个模型计数均为 2，三个前向计数均为 98。真实版本值和外层资源准入不得用资格夹具替代。

此前 V3 的 98 次真实前向及 491 项内容核对已另存于 `../live_checkpoint/ACTUAL_V3_CONTENT_VERIFICATION_ZH.md`；本修复未重跑、改写或替代那些历史工件。后续冻结器继续以原 terminal 与 binding 的实际 extractor SHA 关联历史输入，不能把新脚本身份倒填给旧工件。
