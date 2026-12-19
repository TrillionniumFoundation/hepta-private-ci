# 独立双 mask：7 棵真实回归树的单独执行合同

## 目标与固定来源
本包只运行已审 `be27b009e295701a2de08c59b3c66a54096434a8` 的 `run` 一次，测试文件原字不变。新 tree 为 `cd472046eb84b70b31dc956e13eb642cf0cfffc2`，旧 tree/model/codec 为 a7a224/51e8c4/1e6ede 的完整固定原件，完整 40 位针见 PLAN。
其双 mask 科学/测试语义沿独立 peer `fab19238e5a0cc82d5dda5d94cf353b31283a12a`；本次新增的是 292 行执行 wrapper，而不是另写科学或替换旧训练 source。
这是与 V2 单树 exporter 完全分离的新 task/run_01 和正常 PROCESS。不得把这 7 树计入、重放或扩大 V2 单树的 60 秒资源窗口。

## 固定计算及实际计数
唯一固定 fixture 用真实 NeuralMedia 的零参数构造器与测试中的显式常量写入；不调用 initialized、manual_seed、randn、encoder、optimizer、训练 bank 或真实 checkpoint。
旧接口两树、explicit all-to-all 一树、video-to-text 与历史 coupled 对照两树、等 h0 不同 input-availability 两树，合 7 树。原五个断言组及 8 种非法 mask 保持。
预定 model initial 7、head 532、policy 63、advance 56、codec emit/decode 各 532；合法/STOP/失败路径没有过滤。全部 7 树每树原 73 canonical 叶仍由原 fixture 断言。
另有已获 ROOT 明确同意的 fixture scoring：evaluate_tree 3 次、payload quality 228 次、terminal joint_quality 219 次；targets 是该 fixture 自身生成的 4 个初始 decoded 输出，仅用于旧/new 数值与序列化等价，不读取 train/eval cohort。
wrapper 的透明计数器在原函数调用前记 attempted、返回后记 returned、原异常记 raised，保原参数/返回值；每次入口/返回检查同一 deadline。initialized 入口被拒绝且必须计数 0。成功须全部实际计数精确等于 PLAN。
旧/新算法源码均不改。钩子只在单独新进程内生效，并在成功或失败 finally 恢复。原 fixture 完整结果原字规范 JSON 保存，不把预定次数冒充已完成。
Torch 默认 RNG 状态在 fixture 前后完整原字保存并要求相同；这加上固定源码/禁止 initializer 门限定本 fixture，不声称证明所有第三方导入过程从不初始化内部状态。

## 来源、生命周期与资源
单独正常 PROCESS 为 desktop、固定原 Python 3.12.3、Torch 2.14.1+cpu、-I -B -u、不允许优化模式。outer 60 秒/1 GiB/CPU100/nice15；cooperative 50 秒、START+55 alarm、CPU 仅收紧至≤50/51；不提高 RLIMIT_AS。
CPU affinity 从原 allowed 收紧到一个 CPU，Torch 与数值库线程为 1，deterministic algorithms 开启。实际峰值 RSS/是否在时限内完成保留 null；显式输入字节和 tensor 大小不作为 RSS 证明。
固定原解释器完整 SHA、runtime_lock 全字与五定义源在首次模型定义加载前完整读取核对；自身 source/PLAN 也核外部固定 SHA。九个独立输入路径精确 8,117,116 B，小于 16 MiB。
成功前九路径各再完整读取一次，共 18 次显式读取；不包含第三方/OS import I/O。逐件完整 SHA/长度/七项 stat 与 O_NOFOLLOW/regular/nlink1 保证当前逐件观察，不是原子快照或未来 lease。
runtime_lock 原字仅绑定已知声明，本 wrapper 只额外核 sys/Torch 版本；它不是完整安装闭包认证。1 GiB 外层硬限制和正常任务来源由 ROOT admission 负责，wrapper 不虚构实际 cgroup 观测。
输出独占新 run_01：O_EXCL、完整写、flush/fsync，随后独立整文件 SHA/stat 回读，最终也回读新 manifest。路径最多 16、总 1 MiB、最终 report/manifest 预留 96 KiB。
正常成功 13 文件的上界：8 原件副本×64 KiB + 2 RNG×64 KiB + test result16 KiB + verification64 KiB + manifest32 KiB = 770,048 B，小于 1 MiB。CREATE 仅新 runner/tree/tests/PLAN 四件，不覆盖旧 science 目录。
完整原件指此次 source/plan/runtime、五定义、RNG 原字、结果/计数与 manifest；532 payload 都在实时测试中生成并解码，但没有逐一保存 payload 或 head tensors，不能把其 hash 当另存的全原字。
失败保留已写 prefix、实际 attempted/returned/raised、primary error 与另列 publication_error。完成验证后若出版失败，最终退出非零；接收者必须合核正常 H 终态/完整 stdout/manifest，不能单凭已写的 passed 字段。
正常出版门为 START+58，仍受 CPU/alarm/外层 60 秒；硬杀或介质错误可能来不及写最终记录。没有自动 retry、下一任务或重派；成本只记录 final 出版前 SELF rusage/墙时，不给未知后续费用补零。

## 验收边界
本包仍为 prepared，未执行 AST/import/Torch/科学/测试/H，实际结果均 null。ROOT 正常派发后，完整 13 原件、终态、退出码及所有计数/输入后核/出版成功共同决定实际通过。
合成固定 video 特征导致原 text 字节 y→x 是真实数值接口回归，不是自然样本训练、模型质量、全模态泛化或部署权限证明；旧四臂/有限树 oracle/生产 owner 与后续训练均未因本包自动通过。
