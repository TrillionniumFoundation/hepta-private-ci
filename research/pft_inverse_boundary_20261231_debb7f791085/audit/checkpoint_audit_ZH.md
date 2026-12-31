# 当前真实 checkpoint 与训练链只读审计

审计日：2026-12-31，America/New_York。当前调度状态样本为 **04:21:28**；其余配置、源码、头部和工件读取分别取得回执，本报告不把它们描述为跨进程原子快照。

## 结论

**当前模型路径、配置、源码、父 adapter 和最新候选已经连成可核对的实际证据链。现存 116 份 job 都从同一父候选开始；114 个已完成 job 不是 114 次累积权重更新。** 同一个训练 episode 内优化器跨 epoch 连续，下一 job 重新加载配置父候选并创建优化器。

调度状态记录 **114 completed、2 failed、0 running、0 admitted**。trainer 服务 active 不等于正在进行训练；当前新训练准入因可用内存低于 8 GiB 被拒绝。最新候选没有得到 forward trial，future observations 为 0，因此不能把它登记为独立性能成功或性能失败。

所有公开数值及字段见 [CHECKPOINT_PUBLIC_PROJECTION.json](CHECKPOINT_PUBLIC_PROJECTION.json)。完整操作回执保存在私人证据集中，公开投影不包含账号、主机地址、绝对安装路径、权重数值或未经本轮验证的母权重整文件 hash。

## 1. 当前 loaded 配置链

仅读取基础 unit 文件会得到旧配置。实际 `systemctl --user show` 显示有 drop-in，当前 loaded ExecStart、WorkingDirectory 和 PYTHONPATH 指向以下链：

| 环节 | 本轮可核对证据 |
| --- | --- |
| 当前 trainer | active/running 的 guard 入口；未启动新的训练 worker |
| guard release | `d0cd7ea3c18b9eaef9c28559a812785830c042f0fa829b7b29db67895890d9e1` |
| guard 配置实测 SHA-256 | `b6760d5a84266efc7e70e174a4b87139763fc59d824f6b42839cfb172b5334e0` |
| trainer 原配置实测 SHA-256 | `ffde1187e1fc0d28c893328920ae0f6a6a70615adad51fadcdfc85287bd54527`，与 guard 声明一致 |
| evaluator 原配置实测 SHA-256 | `eba10ebcc1abdfa047144bc9cf252c7a9720c9fc4b2f44d99b9d1787fdf59bb1`，与 evaluator guard 声明一致 |
| 两者引用的 resident release | `08082d837b9c3d27ed2dc8dd1c87250536880120abec26a9861f983e7c08e223` |
| guard 源码验证 | common、resource guard、live source、COMGR cache、value priority 五个文件的实测 hash 全部匹配配置 |
| resident 源码验证 | model、resident_model、integrity、resident 四个关键文件的实测 hash 全部匹配原配置 |

guard 源码先检查 original_config 的 hash，并逐项核对原配置指定的 runtime 源码；随后将其 learn/scripts 加到模块路径，导入 Supervisor，并把 original_config 交给服务构造函数。这解释了 loaded guard 如何连接到下游源码。早期扫描到的 ce779e… 等 release 是历史存在的文件，未用作当前实例的默认身份。

这是一条 loaded 配置、磁盘源码与工件的证据链；本轮没有检查运行中 Python 进程的内存映像，也没有做完整运行时重构建。

## 2. 母 checkpoint：已读元数据和头部

母 manifest 的 schema 为 `heptatrader.laya-base.v1`，记录的上游为 convaiinnovations/laya-multilingual，revision 为 `e4e9ddf21a7b1903b7acffd8814ad4307bf63a67`。本轮从现有授权文件读取，没有重新下载上游权重。其 canonical manifest identity 与父候选 base_id 一致：

`24a87544b623b73d2a94e8e7110c7e640e1b1d88f15f234540ef252a4ed29af7`

| 项目 | 实测值 |
| --- | ---: |
| model.safetensors 文件大小 | 643,835,514 B |
| 文件 mtime（纽约时间） | 2026-10-06 20:34:48 |
| 仅读取的 JSON header | 17,504 B，另读 8 B 长度前缀 |
| tensor 数量 | 170 |
| dtype 分布 | 169 个 F16，1 个 F32 |
| 按 header shape 汇总的标量元素数 | 321,908,998 |
| header offsets 越界 | 未发现 |
| 读取期间文件身份/大小/mtime/ctime | 未变 |
| 母文件完整 SHA-256 重算 | **未做** |
| 母 tensor payload 读取/下载 | **未做** |

321,908,998 是 safetensors 头部对所有 tensor shape 的乘积求和，作为状态标量规模使用；不是本轮已加载模型后对 `named_parameters()` 独立参数对象进行的重新计数。170 个 tensor 也不表示 170 个训练层。

本轮没有发布 manifest 中声称的母权重整文件 hash 作为“新验证 hash”。公开投影中的 full_file_sha256 为 null，full_file_sha256_verified 为 false。已验证的是小 manifest 自身、header 自身，以及它们与配置/父候选的元数据关系。

encoder 小配置记录 ModernBERT、hidden size 768、22 层、12 个 attention heads、vocabulary 256,000。部分实际 tensor schema 为：

| tensor | 存储 dtype | shape |
| --- | --- | --- |
| scorer.1.weight | F16 | [768, 768] |
| scorer.3.weight | F16 | [1, 768] |
| act_head.0.weight | F16 | [256, 772] |
| act_head.2.weight | F16 | [2, 256] |

当前 loader 源码在执行前会核验完整快照，并将规定的浮点参数用于 FP32 运行。这里的存储 F16、运行配置 FP32 和“本轮没有执行完整 forward”是三个不同层面的事实。

## 3. 父 adapter 与最新候选是两个工件

当前固定父候选的 candidate_id 为：

`76d6b1bf3d1b00505277c88a6d93159f3f17fe2511a65f21fc99647cf56b8ff6`

其 candidate canonical identity 验证通过，base_id 与母 manifest identity 一致。**9,572 B 父 adapter 的完整 SHA-256 本轮已重算并与 candidate 声明匹配**；仅读取这样的小工件，不涉及加载母模型。

| 父 adapter tensor | dtype | shape |
| --- | --- | --- |
| model.scorer.1.A | F32 | [2, 768] |
| model.scorer.1.B | F32 | [4, 2] |
| model.scorer.3.A | F32 | [1, 768] |
| model.scorer.3.B | F32 | [1, 1] |

父 adapter 共 4 个 F32 tensor、2,313 个标量元素，mtime 为 2026-10-06 22:11:42 纽约时间。它是当前配置选定的训练起点，不应叫“最新完成候选”。

最新已完成候选的 candidate_id 为：

`8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`

这个候选仍绑定上述同一父候选，其输出 generation 为 3，候选文件 mtime 为 2026-11-04 17:17:07 纽约时间。本轮验证了候选 canonical identity 和 **9,988 B 最新 adapter** 的完整 hash。该 adapter 有 6 个 F32 tensor、2,379 个标量元素，新增：

- model.act_head.2.A：[1, 64]；
- model.act_head.2.B：[2, 1]。

历史候选记录报告 3,968 个有效权重坐标改变、2,251 个 factor 参数改变；这是不同计数对象，不能相互替换。其历史 `pretrained_base_unchanged=true` 声明已读到，但本轮没有重算母权重完整 hash 或重放训练，因此没有把该历史声明升级成新的完整证明。

## 4. 为什么能确认跨 job 不累计

结论不只来自配置中出现 `initial_parent_directory`。

1. 当前 Supervisor 构造函数读取并检查配置，保存到 self.c。
2. 正常新 job 构造处直接读取该配置父目录中的 candidate.json，取得 parent_id；job 的 parent_directory 和 parent_manifest_sha256 由同一目录产生。
3. worker 对 job 的父 candidate_id、manifest hash 和 adapter 做核对，验证母 base identity，然后重新加载并 restore 该父 adapter。
4. worker 为这个 job 新建 AdamW；没有恢复前一 job 的 optimizer state。
5. episode 模式在同一个 job 内复用优化器跨多个 epoch；最终记录明确 optimizer_reset_between_epochs=false、optimizer_reset_each_job=true、completed_jobs_are_cumulative_updates=false。
6. 本轮还遍历了当前 control/jobs 下 **116 份正规 JSON job 记录**，读取 2,678,118 B，116 份全部解析、0 跳过。**116/116 的 parent_id 都相同、父目录都相同、job generation 字段都为 2。**

job 的 generation 字段继承父 generation（源码缺省值为 2），worker 输出 generation=job generation+1。因此最新输出是 generation 3；不能把 116 个 job 的 generation=2 误写为 116 个输出候选都标 2，也不能解释为进行了 116 代递归更新。

这里的覆盖范围是当前这一个 retained jobs 目录与已核对的普通调度路径。报告没有声称遍历了其他归档、其他服务或所有历史部署。正常 future promotion/registry 不参与该路径的 parent 选择；当前 canonical owner 配置状态是 NOT_ENROLLED_NOT_IMPERSONATED，endpoint 与 registration 都为空。

## 5. 当前训练与评测进度

在 04:21:28 纽约时间的 scheduler 样本中：

| 状态 | 数量 |
| --- | ---: |
| COMPLETED | 114 |
| FAILED | 2 |
| RUNNING | 0 |
| ADMITTED | 0 |

这组数来自当前状态文件；116 份 job 元数据核查与总量一致。它表示 retained 研究作业的调度统计，不是 114 次独立性能提升、114 次晋升或 114 次累积模型更新。

当前状态为 `HOLD_NEW_TRAINING_RESOURCE_OR_SOURCE`，等待阶段为 NEW_TRAINING_RESOURCE_PREFLIGHT，worker_lease_acquired=false。对应资源准入记录为：

| 项目 | 观测 |
| --- | ---: |
| MemAvailable | 3,640,549,376 B，约 3.39 GiB |
| 必需可用内存 | 8,589,934,592 B，即 8 GiB |
| admit_new_worker | false |
| 原因 | HOST_AVAILABLE_MEMORY_BELOW_8GIB |
| 中断已有 worker | false |
| 跨角色新增重 worker 上限 | 1 |

因此 active 服务可以持续检查状态，同时没有任何新训练 worker 正在运行。没有改内存阈值、绕过 gate、清锁、重启服务或停止其他进程。附带系统诊断不构成对某个应用造成内存不足的因果证明。

最新候选登记为：

- training_state=COMPLETED；
- state=NO_FORWARD_TRIAL；
- reason=NO_CONTINUOUS_OPEN_WINDOW_FITS；
- future_observations=0；
- trial_allocated=false；
- registration_is_performance_result=false。

候选的状态仍为 REQUIRES_INDEPENDENT_FUTURE_EVALUATION。不存在 forward trial 与观测，意味着这条记录不能给出独立泛化或实际收益结论，也不应该被改写成一次性能负结果。

## 6. 可只读评估到什么程度

本轮已经完成安全的小规模只读评估准备：定位当前配置、实际母模型 schema、父/最新 adapter 身份，以及真实训练/评测状态。完整模型推理没有执行，新 holdout 结果也没有产生。

当前源码 loader 有显式 CPU 加载分支，生产训练默认要求指定 ROCm GPU；存在 CPU 分支不等于当前研究已经通过该分支或可以绕过资源准入。现有单层 weight_linear_forward 的 F32 合约也不能直接等同于完整 F16 checkpoint 的端到端推理。

下一次科学评估需要明确新试验的模型/adapter、连续观测、冻结 baseline 与 holdout，并在正常资源准入下执行。应使用独立实验产物目录与只读模型源，保留完整快照验证及成本。HCSN 七坐标轨迹是否对应这些真实 scorer/action 参数，仍需单独建立绑定；本轮证据链没有自动完成该数学与任务接口。

## 7. 复核范围与证据存储

本轮没有训练、没有 forward、没有修改生产模型，也没有读取交易账号凭据。所有新远端进程均为有界只读目录/配置/source hash/header/小工件身份检查，并获得明确终态与完整持久日志；旧 unknown 任务没有重放。

公开投影保留核验过的计数、身份、范围与否定项。完整私有 receipts 位于 runtime_sources/checkpoint_*.private.json；CHECKPOINT_PRIVATE_MANIFEST.json 给出逐文件大小和 SHA-256。公开投影以 manifest digest 承诺该证据集合，而不暴露其安装路径或账号细节。

