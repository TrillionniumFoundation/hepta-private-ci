# ROG 单种子缓存执行路径诊断：冻结协议

状态：源与编排控制已冻结；真实依赖／dispatch 资格未执行，模型前向未准入。

## 1. 解决的具体问题

既有唯一 ROG r3 四种子尝试在 seed 2941 的训练隐藏缓存身份门停止。它真实完成 100 次前向、0 次拟合；新缓存摘要为 5d97e29d1a974e0e9ac5284cd5b91c46070e25a6832f03e49dc897e52347faa3，原基线要求 a2fdae3e1a334b5af99f29ce9da6c70e953a50f12adde34dcf5b423f5795b5cd。源码、原 checkpoint 状态摘要与训练窗口顺序已核为相同。旧训练 89 项留存清单与 r3 实际 56 项输出中均未留存隐藏数组；当前不能由两个摘要推导数值误差或首个不同元素。

这是新的、有界诊断对象，不恢复、重提或更改旧 Colab／ROG 科学请求。它不拟合 readout，不运行验证／测试集，不替换原四种子 exact cache／moments／validation 门，也不把任意数值接近视为原资格通过。原 r3 失败与原 100 次成本继续保留。

## 2. 唯一设计与依赖资格

对象：b949-quadratic-cache-backend-diagnostic-20261230-r1。

使用已经安装并完整记录的独立 ROG r2 venv，Python 3.14.4、Torch 2.14.1+cpu、NumPy 2.4.6；完整 16,672 项安装文件清单仍绑定原 SHA c1c71247ebfc5bd8741efc2d846af4be21bf61f3387d491d984628bd1c3b4fd1。新对象不安装依赖。不要求它等于缺少原始 wheel／CPU 记录的历史执行环境；原环境不同这一事实继续公开保留。

A 与 B 各用新的 Python 进程，环境字典的唯一差异是 B 增加 ATEN_CPU_CAPABILITY=default。A 无该变量。两者均固定原 CPU affinity [0,1]，Torch 2 线程、interop 1、实际每个 BLAS pool 2 线程、float32 默认、deterministic algorithms 开启、grad 关闭。绝不通过改成 1 线程让资格通过。

先运行两个零模型依赖 probe：只导入依赖并读取版本、库配置、线程池与 torch.backends.cpu.get_cpu_capability()；不构造模型，不反序列化 checkpoint 或窗口数组，不前向；来源门仍读取其原文件字节并核 SHA。B 必须实际报告 DEFAULT，且 A 实际报告不同能力；不支持覆盖或两者相同都拒绝。此门在任何模型调用之前。后续 A/B capture 又在各自新进程中复验同一环境指纹。探针显示 DEFAULT 仅证明 ATen 的该项 dispatch 覆盖生效，不宣称所有 BLAS、libm 或内部内核完全改变。

官方依据：

- [PyTorch 2.14 CPU capability API](https://docs.pytorch.org/docs/2.14/backends.html#torch.backends.cpu.get_cpu_capability)
- [PyTorch 官方 CPU kernel README](https://github.com/pytorch/pytorch/blob/main/aten/src/ATen/native/cpu/README.md)
- [官方 DispatchStub 实现](https://github.com/pytorch/pytorch/blob/main/aten/src/ATen/native/DispatchStub.cpp)
- [PyTorch 2.14 reproducibility 文档](https://docs.pytorch.org/docs/2.14/notes/randomness.html)

源码链接 main 是机制参考，不冒称安装 wheel 的同一源码身份；本次真正准入依靠有效 runtime capability 观测和完整安装文件绑定。官方一般性跨平台复现说明不等于本案因果诊断。

## 3. 输入、调用顺序与停止条件

新对象以 create-only 方式从已只读观测的 r3 quadratic_work 复制 43 份原文件。SOURCE_INPUTS.json 固定路径、字节数与完整 SHA；原目录只读，不补全、不重构任何缺失输入。源码／数据在阶段前后逐文件复验，另调用原 input_gate.inspect_inputs，要求原 28 件科学来源／数据 pin 完整通过。此受控文件读取不是针对任意敌对文件系统交换的通用沙箱。

唯一种子为 2941，原训练窗口 100 × 8 × 64、int64、窗口总流摘要 a93989c64e4f9ba6e122a6748496852f858936aabf433521a2ea78fb66af1024。调用原 validate_windows 验原 ledger、800 行、章节偏移与来源内容；不重新采样。原模型源码、config 源码、严格 checkpoint load 与 eval/no_grad 模式不改。前后参数状态要求原 c76ac6a55f54fae3793122f5b318ec8b5ac0f6eb8c0fa659916782a697e499b2；所有参数 requires_grad=false、grad=None。

调用顺序固定为：

1. A/B 的有效 dispatch、依赖、线程与 affinity 前置门全部通过。
2. A 调用原 runner.cache_hidden 一次，输入为原 100 个 train batch，共最多 100 次前向尝试。
3. A 的原 cache_hidden 摘要与从新留存原字节重算的摘要都必须精确等于 r3 的 5d97e29d…，且完整 100 次、前后原参数状态相同。
4. 任一 A 门失败，立即结束；不启动 B，也不改 A 环境或重新尝试。
5. B 在唯一新进程中以指定 DEFAULT dispatch 调用同一原 cache_hidden 一次，共最多原 100 次前向尝试。
6. 比较已保存 A/B 数组，不再调用模型；保持所有输入／参数／来源／scalar hex／shape／dtype 同一绑定，写比较与终态。

总上限 200 次前向尝试；失败、取消或部分结果均不另开 key 自动重跑。0 次 encoder 更新、backward、readout 拟合、验证前向、test 前向及模型选择。A 不能复现 r3 时，结论是当前受控条件未复现，不得把 B 跳过写成 B 失败或把未完成次数记零。

## 4. 原字节与同次中间观测

每个实际完成的原前向通过只读 hook 在同次调用内保存返回 hidden 原字节。每批实际检查 CPU float32 [8,64,32]，按原 C 次序变为 [512,32]；labels 为原 int64 [512]。逐批记录输入／目标摘要、hidden 与 labels 原字节摘要、原 array_digest 的 dtype/shape 前缀与 pair 摘要。最终摘要仍按原 100 个 pair 的 32 字节摘要依次连接后取 SHA，不更换成 NPZ／ZIP 摘要。

每臂：

- labels.i64：100 × 512 × 8 = 409,600 B。
- hidden-000.f32 与 hidden-001.f32：各 50 × 512 × 32 × 4 = 3,276,800 B。
- 隐藏文件在每批 hook 完成后 flush/fsync；后续失败也保留已写前缀。
- 原 cache_hidden 返回的每一批再次与同次 hook pair 摘要核对；不是另做一轮前向。
- 源码中 feature_dtype 的旧常量报告不再代替实际 array.dtype 检查。

中间采集明确限定为 15 个已记录模块边界：embedding 输出；每一层的 drive 输入（已归一化）、drive 输出、time 输出、gate 输出、out 输入、out 输出、block 输出。所有注册 hook／pre-hook 都返回 None，不赋值原 tensor，不调用任何模型或模块；仅对 detach/CPU/contiguous 后的观测读出字节。它们处于上述每个既有调用内部，其时间和复制成本在同一个总预算中。

所有 100 批保留这 15 处的 dtype／shape／摘要。只有第 0 批另保留 15 × 65,536 = 983,040 B 中间原字节，位于 trace-first.f32，次序与 TRACE_SITES 完全固定。报告可以说“记录到的最早批／模块摘要不同”；只有第 0 批可以给中间数组的逐元素误差。未保存的后续批中间数组不能从 hash 推回数值，15 个模块边界也不是所有基本算子的完备追踪。不会在 200 次之后增加所谓首差异前向。

比较器只读这些留存数据，逐批重算原 hash 链，再报告精确不同 float32 word 数、首个 (batch,row,feature)、最大绝对差、以非零 A 为分母的相对差、排序 word ULP、零参考与正负零统计。非有限值拒绝，labels 必须原字节相同；没有 allclose 接收或新的容差门。第一处不同的观测边界只能限定当前采集粒度，不等同确定首个数学运算根因。

## 5. 具体资源、存储与监督

零模型资格独立 H 45 s、guard 40 s、CPUQuota 200%、MemoryMax 1 GiB、nice 15。它使用同一新对象的 qualification 目录，不允许调用 capture；其独立 request key 与完整 argv 固定在 H_QUALIFICATION_SPEC.json。

后续诊断 H 120 s、guard 从入口第一条 monotonic_ns 开始共享 110 s、模型工作／比较共享原入口 100 s。时钟不因阶段或子进程重置。后处理／逐件复验／最终清单仍在 110 s 内，H 参数本身不冒称已经观察到硬杀。

H cgroup 实读 CPUQuota 200%、MemoryMax 16 GiB、nice >=15。各进程继承 RLIMIT_AS 16 GiB、CPU soft100/hard105 秒、单文件 FSIZE 4 MiB、CORE0；CPU rlimit 是每进程，不是全树累计 CPU 时间上限。每臂原循环与 trace 检查实际 ru_maxrss <=1 GiB，这是观测到的进程峰值拒绝门，不是独立 RSS cgroup。数值预算 128 MiB 只涵盖显式核算的保留数组／输入／复制缓冲，不能将其改称 Torch 所有内部临时内存；外层实际 MemoryMax 与峰值观测另列。

完全复用已真实故障控制过的 SessionGuard b0ce7d8b… 与已修正环境清单次序的 reader d326eb77…，这两源原字节未改。每个子进程建立新 session；未 reap leader 持有、WNOWAIT、同信号 mask 内回收／清 ownership、全组收尾、未知 survivor 保持未知等语义保持。当前没有重跑六项既有 cleanup 故障控制，也不因此声称新执行已经成功。

正常两臂原字节总量 15,892,480 B（两份 hidden/labels 13,926,400 B 加两个第0批 trace 1,966,080 B），元数据／日志在同一实际总量门内。单文件 <=4 MiB；诊断输出总量 <=32 MiB、最多64文件，工作树64 MiB，原输入复制 <=3 MiB。完整收集 ZIP 上限34 MiB，按 literal allowlist 收集且独立 CRC/SHA 核验；该 ZIP 上限需收集时真实检查，不是当前未执行的产物。不得删除失败／部分原始文件以凑成功包。

## 6. 终态与证据接收

必须联合满足同一 H 作业 complete/durable/terminal-confirmed、exit0、FINAL.accepted=true、无 LATE_FAILURE.json，以及全部具体源／输入／安装环境／dispatch／A 复现／count／raw-chain 门。先写出的 FINAL 不能单独放行；收尾异常会有非0退出或 late-failure 原件。worker 已启动而无 capture 结果时，次数记未知；不根据缺结果推导零前向。

首版 13 个新纯标准库控制已实际通过；后继补完整工作目录预算门后的 14 项亦实际通过，结果单独绑定最终源；它们仅证明所覆盖的编排／字节函数行为，并未导入 Torch/NumPy，不代替有效 dispatch 资格、真实 hook/Torch 接口或任何模型结果。此前 r3 原18科学控制／guard controls 保留各自来源，不与本批控制合并为本次科学通过数。

RUN_DRAFT 的 run_admitted=false，H_EXECUTION_SPEC_TEMPLATE 的准入 SHA 是明确占位；没有已发布的 APPROVED_RUN 时，execute 路径拒绝。正式科学 argv 只能在根审阅准确源／真实前置结果后替换这一个完整批准 RUN SHA；不增改输入、source、阈值或 arm。

## 7. 可能结论与不成立的外推

- A 不等于 r3：本次环境未复现，B 未执行；应保留真实 A 原数组与成本。
- A 等于 r3、B 与 A 相同：本次这项有效 ATen dispatch 覆盖未显示差异；不能排除其他库、平台或历史环境差异。
- A 等于 r3、B 不同：证明当前冻结对象对这一个 dispatch 干预敏感；可以定位保存数据中的差异，不能认定它是历史根因。
- B 恰等于旧摘要：本设置复现该旧训练缓存字节。历史原始 CPU／二进制库身份仍缺，不能凭此声称历史就是这个配置。
- 无论结果如何，0 拟合意味着没有新的 readout 效果、四种子结果、BP 比较、基础模型质量或生产部署证据。

若要识别历史原因，还需原隐藏数组，或原实际 wheel／CPU dispatch／BLAS／编译配置环境的可验证身份。只有旧 Python/Torch/NumPy 版本字符串不足。


## 冻结前功能修复补记

show_config 的唯一有效 CPU capability 行必须与各自 API 观测相等；仅该已核值跨臂占位比较，其余完整配置逐字相等，原全文保留。同臂仍核完整原文。参见 DISPATCH_CONFIGURATION_FIX_ZH.md。对应后继16项标准库控制实际通过；旧14项只归07539，不代替真实wheel资格。
