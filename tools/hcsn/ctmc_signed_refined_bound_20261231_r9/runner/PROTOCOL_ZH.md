# R9 双输入执行包装：冻结资源与生命周期

## 执行前状态

科学源固定为 eb8256f6572f4146be4eb4d08a055a7d8a5c2fbe。该源已经根代理全文静审；本目录只增加执行包装，不改六个科学文件。此次准备只做源码写入、字节核对、AST 和差异核对，不导入科学模块，不计算新 jet、积分或参考。唯一科学请求预留为 hcsn-ctmc-signed-refined-r9-20261231-v1；必须在包装获根代理审阅放行后才实际派发。

## 两份完整输入和导入前身份

RUNNER_MANIFEST.json 绑定包装自身、科学 SOURCE_MANIFEST.json、六科学源和两份完整输入。父包装先逐项读回 SHA256，之后才创建科学子进程。因此 arithmetic/model/legacy_signed/refined_qualify 的第一次导入受外层源校验保护。

主输入为原 R7r2 v3 全部 1,252 节点，7,788,518 字节，SHA256 4d5d766fe30ece76b08e901910fecafac04949df2bb659871425a3421476a612，执行 UUID e1e31f18-0265-4134-aec4-204203ba2d3a。第二输入为原 R8 全结果，1,365,978 字节，SHA256 9bb02045eacf761508aa5c3f5320ea2946c7ec52009fc18a2e158408170a2d4f，执行 UUID 726c6f67-5ffc-472a-bd9b-a667a6d8548b。第二原件是固定历史拒绝和来源关系，不冒充新的 J0/J1。两输入均在执行后及归档后复核，不裁剪为摘要。

## 实际资源合同

沿用已审 R8 包装的资源与子进程控制：父程序入口安装不延期的 240 秒 SIGALRM，覆盖准备、子执行、采集和 ZIP 归档。科学内部 180 秒不变，子进程另有 200 秒 alarm，父等待子进程最多 202 秒。父 soft/hard AS 为 256/640 MiB，子 soft/hard AS 为 384/384 MiB；父 CPU 上限 240 秒，子 CPU soft/hard 185/190 秒；父单文件 64 MiB，子单文件 32 MiB。

父取当前可用 affinity 的最小核，缩为一个核；子继承同一核，且握手实际读回。未来 ROG 派发应在外层先选 CPU0，再读回父子均为该核。两进程 soft AS 之和为 640 MiB、hard AS 之和为 1 GiB；这些数值只描述父包装与科学子进程。H/provider 服务、额外监督进程的成本和限制单独报告，不能计为已经包含在上述和内。外层 H 若使用 1 GiB MemoryMax 与 260 秒 timeout，也须保存实际请求及权威收据。

输出使用 provider 指定的已有 canonical nonRAM 根，实际 mountinfo 与至少 256 MiB 可用容量必须通过。请求目录使用 mkdir(exist_ok=False) 独占，不覆盖旧目录。准备时间、源核验、原输入读取、归档与后续读取成本分别保留；180 秒科学时钟的具体起点遵循已冻结驱动。

## 创建、回收与未知

子进程设置并读回 PDEATHSIG=SIGKILL，在设置后验证父 PID，防止父亡竞态。start_new_session=True 创建独立会话；父保存 PID、PPID、PGID、start_ticks 并只对匹配的自有进程组发 TERM/KILL。子资源通过独立管道握手，父核对实际 AS/CPU/文件限制和 affinity。

调用 Popen 之前先落盘创建意图；Popen 返回前异常保留 creation_unknown，不能把 proc=None 当成已经确认回收。SIGTERM 进入 finally 的自有进程清理，240 秒硬 alarm 下若来不及写回，结果继续按未知前缀处理。任何 UNKNOWN 只恢复原身份，不发第二个科学请求。

## 科学接受与完整成本

父包装读取科学 acceptance，不用 exit 0 代替门判断。通过须同时满足原六个 0.02 通道门、6 个实际 primitive 门、384 个时间格、768 个通道中心、466 个新频格和真实中心 jet、1,536 个 J0/J1 输出；并逐项核对科学实际 started/completed/failed 与固定操作上限。成功路径 233 父叶、59,648 子格累加、119,296 显式相位请求及初始化计数全部核对。底层复运算和超越函数仍记录在原预算，不能用显式 phase 计数替代全部成本。

科学拒绝保留原状。异常或预算耗尽时保存实际前缀，不把未完成工作补为零。caught failure 会写最终结果；OS 强杀只能确认已落盘 PROGRESS，不承诺 RAM 中尚未落盘数组可恢复。两输入、科学源、manifest 和完整科学输出在自有子进程确认静止后才归档。最终 WRAPPER_STATUS 在 ZIP 完成后另写并单独保留；ZIP 不循环包含自身或最终收据。

## 正式计算优先与复现范围

优先使用 HeptaRuntime 的正式 Colab/Kaggle 输入合同。两完整输入总计 9,154,496 字节；主输入本身超过既有 privateCPU600 的 4 MiB 单件门，公共 profile 不支持外部引用。不得用 URL、拆件或隐藏压缩输入绕过门。实际派发时记录现行合同和当时的正式准入结果；历史 Kaggle 401 不当作实时事实。根审放行后，仅在正式路径不适配或明确提交前不可用时采用已授权 ROG。

本合同只评价同一三个 coarse 理想 CTMC、两初态和 [0,6/5] 全时间的固定充分界。它不升级为旧 F64 数值程序全时间误差、全空间结果、任意移动边界或训练优势。原 R7r2 档案丢失历史、独立 v3 身份及 R8 六门拒绝全部保留。
