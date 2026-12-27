# Theta 三个保存端点的配对核验：待审冻结封套

本封套只读已经完成的三份逐例 safetensors 与原 RESULT，不载入模型，不执行前向、反向、优化或新的端点选择。它准备重新核对同一批已曝光的 10,000 个 CIFAR-10 测试例；不能把三臂合计 30,000 条保存预测说成 30,000 个独立样本。

## 输入与范围

三个 640,304 字节的逐例文件，以及原 7,353 字节 RESULT，均按完整 SHA256 固定。全部来自已经逐成员验证并存入 Library 的 1,998,298 字节 metadata 原档；两份新模型 checkpoint 在另一个远端归档中，尚未完成 Library 转存，本计数任务不读取它们。原档已经保存原科学 v1 失败、v2 的固定 10 步每 window 轨迹、输入和源码身份，以及完整实际结果。

准备阶段只做文件完整哈希、容器头字段检查及读取既有聚合结果；没有执行保存 logits 的 argmax、混淆矩阵或配对计数。当前三个原正确数是 8,512、3,964、5,875，取自原结果，作为必须重现的核对门。

## 固定算法

读取器只用 Python 标准库。它拒绝重复 JSON 键、非有限 JSON 常量、意外 tensor 名称、错误 dtype/shape、不连续或重叠的 payload、额外尾部及变化的文件身份。严格要求 logits 为 F32[10000,10]，labels、predictions 和 indices 为 I64[10000]。

indices 必须恰为 0..9999，三臂的 labels 和 indices 原字节必须一致。每一个 F32 logit 原词必须有限。argmax 直接使用 IEEE binary32 的整数符号/幅值顺序，+0 与 -0 相等，只在严格更大时替换索引，因此保留首个最大值。没有把 logits 转成 Python float 再比较。保存 predictions 必须逐例等于该 first-argmax。

预声明输出是：三臂的 10×10 混淆矩阵（真类为行，预测为列）、三对 2×2 正误转移、每对预测不一致数、八种 original/baseline/refined 联合正误模式，以及原模型正确能力的保留和重构恢复计数。三对次序全部固定；不作显著性检验、不挑最好类别/迭代、不据结果调整任何端点。

读取器阶段四个完整输入在前后各哈希一次，共 8 次完整输入哈希；启动器另有 4 次输入身份预检，分开计数。容器解码 3 次，有限 logit 原词检查 300,000 个，argmax 30,000 行，三对正误计数合计 30,000 行，联合模式 10,000 行。失败不虚报完成计数。

## 资源和唯一启动

实际准备环境为 CPython 3.12.16；解释器绝对路径与整个可执行文件 SHA 均已固定。子进程用 -I -S 和单独进程组启动，bootstrap 在运行读取器之前设单核 affinity、CPU soft/hard 5/6 秒、地址空间 256 MiB、输出文件 1 MiB 与 32 个文件描述符限制。CPU/AS 是每进程限制。

启动器不使用 preexec_fn；子进程创建后，父进程才降自己的 CPU soft/hard 至 5/7 秒，避免错误继承较低 hard limit。父在 Popen 返回后等至多 15 秒，超时杀原进程组并最多等待 2 秒回收。哈希预检、Popen 本身和回收不冒充被 15 秒总 wall 覆盖。写入前保留 64 MiB 存储门。

LAUNCH_INTENT 采用 O_EXCL，输出目录必须全新；没有重试或换 key 的逻辑。原 stdout、stderr、失败 RESULT（若生成）及最终执行回执保留。启动前必须提供完整 SHA 绑定的根审阅文件，其 approved=true，并包含 envelope_sha256、protocol_sha256、worker_sha256 与本封套完全一致。

## 当前状态

0 次读取器/launcher 执行，0 模型/优化/新科学结果。源码只做 AST 语法检查。早期纯准备版本重复计算完整文件 hash 的实现已在正式交审前改为一次计算、复用摘要，旧源和对应身份文件逐字保留于 pre_review_identity_correction；差分保留。没有读取行结果或据结果修改方法。

Root 可审阅通过后填 EXECUTION_REQUEST_TEMPLATE.json 中唯一两个 approval 参数，并按其精确 argv 执行一次。本代理当前不执行该核验。

