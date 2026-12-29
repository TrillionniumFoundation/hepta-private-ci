# 一次验证入口与资源合同 V2

所有数值/model case 目前 UNRUN。只允许 Root 审阅后在已验证的新 CPU 环境中发起一次独立 entry；不复用旧参考或失败环境，不自动换 key/retry。当前包无 H 请求，不授权实际模型执行。

## 预定 case 与最多调用

| 顺序 | case | 原模型初始化 | attempt F | attempt B 尝试/成功 | oracle F/B |
|---|---|---:|---:|---:|---:|
| 1 | 手算 mean-before-flow、零事件、私有 membership、一次 fee；纯元数据 3 stub/4 checks | 0 | 0 | 0/0 | 0/0 |
| 2 | 两公开组 shared-body global gradient、完整参数 oracle、重复消费拒绝、外部输入改写隔离、报告别名隔离 | 2 | 1 | 1/1 | 1/1 |
| 3 | flat profile 正共同标量 | 1 | 1 | 1/1 | 0/0 |
| 4 | 参数修改后拒绝，保原 value | 1 | 1 | 0/0 | 0/0 |
| 5 | 非空 .grad 在 forward 前拒绝且不清空 | 1 | 0 | 0/0 | 0/0 |
| 6 | row 顺序变化在 forward 前拒绝 | 1 | 0 | 0/0 | 0/0 |
| 7 | 第一个真实节点计算后声明异常，保部分图 | 1 | 1 | 0/0 | 0/0 |
| 8 | 原 backward 内私有 Tensor hook 声明异常，保实际梯度前缀 | 1 | 1 | 1/0 | 0/0 |
| 9 | 14 项结构/参数依赖/终值域拒绝 | 0 | 0 | 0/0 | 0/0 |
| 10 | 1 次明确外部 RNG draw 后拒绝，不 reset；放最后 | 1 | 1 | 0/0 | 0/0 |
| 合计 | 10 case，8 original attempts + 1 oracle | 9 | 6 | 3/2 | 1/1 |

V2 在原 case 内增加 5 个 checks，不增加 case。纯元数据 3 个 summary stub 分别模拟正文+观察双错、观察单错、正常观察；报告别名回归使用原已捕获 attempt 的报告，并将 baseline 编码成不可变 bytes 后再修改另一份报告，避免两份别名一同改变造成假通过。没有额外模型初始化、F/B、RNG draw 或数值 oracle。按原 20 参数 tensor 的静态维数，即使故障前全部 20 梯度都出现，整次 checks 上界为 187，仍在原 256 帽内；故障实际前缀不预填。

总真实模型 forward 最多 7，backward 尝试最多 4（完成最多 3）。这不是 7 个不同数据实验：6 个 original forward 属于预定接口/故障 case，1 个 oracle 属于独立 fresh clone 对照。无 optimizer step、数据下载、HAR fit、CLIP 编码、旧参考入口或候选反复调参。每个 Classifier 初始化依原代码 torch.manual_seed(0)，9 次均是预注册新 fixture，不是在 failed attempt 内恢复 RNG；模型本身的 RNG 消耗只允许发生在初始化，capture/value/backward 期间前后状态必须不变。

case 8 不假定 autograd 执行顺序，也不要求异常前某特定参数一定已累积。它逐一比对真实 live .grad 与 retained snapshot，必须保留已到达 logits/terminal 的梯度、root 与首错，且缺失的 input_projection 梯度不伪填。后续重入拒绝。case 7/8 的故障只在测试私有实例接缝注入，生产模块不新增 callback 或故障 API。

独立 oracle 的实际模型、logits/objective/seed、已发生 F/B 次数、梯度前缀与 RNG 另存；异常不会重新运行 oracle，也不会补原 tape。数值 tolerance 固定 rtol=3e-7、atol=3e-11；手算值另用固定 absolute tolerance。不会根据运行结果放宽。

## 硬结构范围

核心最大 rows=16、每行最多 16 事件，tick 0..16、原始 ordinal 0..depth-1；trie nodes<=128、membership refs<=1024。输入 CPU float32/64，B<=16、T<=16、F=9，元素 finite/abs<=8；CPU eval 原 hcsn_full，width64/layers2，head 输入192输出6，最多64个参数 tensor / 100000 parameter words，最多64 buffers / 100000 buffer words。

本次模型验证固定 CPU float64、B=4、T=4、F=9，6类，固定 NumPy 2.3.5 / Torch 2.9.1+cpu，Torch num_threads=2。预定模型/attempt 初始化前有明确计数门；原 attempt 每条路径只允许一次 forward/一次 backward。没有 CUDA、模型编译或 JIT。由原固定维数静态相乘得到 20 个 named parameter tensor、35078 parameter words（不是实测计数）；运行时仍报告实际 shape/bytes。
验证必须在只材料化这 12 件源的新私有目录内执行；不继承 pyc，入口使用 python -B。普通 import 的解释器字节码内部步骤不算模型编译或另一次模型入口。

候选源 7 件 + 原依赖 5 件，入口 pre/post 全读。单源文件<=100000 B，freeze<=65536 B，全入口 source 实读总帽600000 B，读量和 close/metadata/first-error 都保留。最多256 checks、64 rejection observations、10 cases、8 attempts、1 oracle；每 attempt 至多32个重复调用记录，计数不清空。

内部时限150秒，case/断言边界检查，不声称可中断单个 Torch/native 调用。建议外层独立 H180秒、CPU200%、memory2GiB、stdout/stderr各4MiB，由 Root 最终冻结请求；超时必须保原 prefix，不能重派或推断未完成部分。结果文件 create-only、源树外、<=2097152 B，输入输出固定源保留，程序不安装依赖/联网/改源/改环境/RNG恢复。

这些是本研究验证的资源边界，不是精确 FLOP 账单，不冒原200M EpisodeCounter，也不把身份读取/快照/复制称为零成本。H 实际时间/内存需在正式执行单列。纯树手算的 tensor 运算不是模型 forward；其所有输入、路径和拒绝都固定在 case 1/9，未重复旧数值参考。

## 完成判据

entry 0 时状态 SOURCE_ONLY。唯一实际执行需：
1. 源 freeze 外部 SHA、12文件 pre/post bytes 与 metadata 全相同；原依赖不能替换为重写 body。
2. 新环境版本和真实 import 成功；旧损坏 ROG 环境不作为证明。
3. 10 case 全部完成、所有 checks PASS、14 结构拒绝及状态拒绝按实际消息匹配；失败前缀不删除。
4. 实际模型计数与表中精确成功计数匹配；8 attempts 中已声明故障保 FAILED，只有两个 original attempt CONSUMED，oracle另记。
5. 完整 RESULT、H identity、原 stdout/stderr 与终态都保留；H非零/unknown或结果缺失不得资格化。

任何 unexpected exception 在外层保 complete=false/current_case/first_error/已有cases/checks/model工作。catch/finally 不运行模型或数值 oracle；源后验只做原文件读取。报告保存/close失败使入口非零；未保存完整文件时可从 stdout 的 report_failure 原 prefix 观察，但不能称验证完成。
