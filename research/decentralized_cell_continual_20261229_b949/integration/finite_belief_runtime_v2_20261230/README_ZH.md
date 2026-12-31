# Finite belief V2：Runtime 前置与 RUN 待审材料

状态：**READY_FOR_ROOT_FINAL_RUN_REVIEW_SCIENCE_NOT_EXECUTED**。本提交只保留实际运输、环境及监督控制；资格运行、28 次 update、8 个整数参考均仍为 0。没有在 assistant 本地导入科学包、构造案例、调用原 update 或参考，没有重提旧 quadratic 未知作业。

## 首先阅读

- EVIDENCE_INDEX.json：实际作业、原日志、源码身份与控制索引。
- RUN_DRAFT.json：精确解释器、全部科学 argv、冻结源、限额与接收门；run_admitted=false。
- SCIENCE_START_TEMPLATE_NOT_DISPATCHED.json：唯一后续 Runtime 调用模板。它仍有待根批准的请求 SHA 占位，不能当成已派发请求。
- transport/finite_runtime_guard.py 与 transport/finite_runtime_common.py：本轮有界监督和原件保留源码。其控制模式已经在 Runtime 实际执行，科学模式未运行。

APPROVED_RUN.json 未创建。实际 post-control 检查同时确认 SCIENCE_LAUNCH_INTENT.json、science-output-r1 和 SCIENCE_OUTPUT_ORIGINALS.zip 均不存在。批准以后必须使用另行冻结的真实 APPROVED_RUN 原文和 SHA；源码内的 create-only launch intent 与 Runtime 的稳定请求键阻止新键重跑同一资格。

## 冻结源与真实 staging

原 47 件包由 43 件审定源及 4 件 metadata 组成；原件不改、不重贴执行标签。原包仍来自已提交的 finite_belief_transport_v2_20261230。

| 项目 | 完整身份 |
|---|---|
| ZIP | 139029 bytes；4999ab087c4801469df363dba0666cd872550891d16fa20a2760bd2857ccf359 |
| SOURCE_FREEZE_V2 | 2b1a24363ef39d49be046b4e9a3e0388d740b3a8e0aa361f1109e16d32bce201 |
| 运输成员 manifest | 8f15f7455e9bc1d1e65f65f2cf1dd2f5b41f92ab583120b2fbf4ae9930e6ace9 |
| literal allowlist | d37d95ec97fd55c94de9d9e9831388cfe112b25fb0ddaa65ba7b28120bb49b2a |
| 实际 staging 读回 | dde7e2526eda025526fe4c9342ec6803d0b143d87f697f8c62178e81a458c6c2 |
| 环境原件 | 46eec3a17fa6070ea8acab0713ef0e7b3dbd538afa41547e498b671798eb14de |

实际 host 为 rog。source_root 为 RUN_DRAFT 中 root 加 /source；这属于既有 ROG Git 项目的新任务目录。上传由 Runtime 的 create-only binary_write 完成，全部 47 件重新读回，共 383944 bytes。文件设为0400、目录0500；没有留下未列 Python shadow 文件。STAGING_READBACK.json 保存完整逐件 SHA。资格自己的 output 在 source 外，使用全新 science-output-r1。

## 资源选择依据

实际 evaluate 作业 1a2c9aaf0c7-13a23-57 退出0，三项 Colab CPU 观测为 ready、active runtime count 0；这不是分配保证。三项 Kaggle 观测返回401 UNAUTHENTICATED，原诊断保留，没有切换账户重试某个失败作业。

现有显式 Colab private-v1 只接受固定 wall60、CPU45/46；它的 hard46 无法容纳冻结入口要求的 CPU60/65。private600 要求原 timeout600，owned1560 还绑定专用 encoder 源码和输入名。未修改安装配置，也未把私有 child 合同改装成公开合同。对应完整观测和实际安装源码读出保留在 OBSERVED_* 与 PROVIDER_EVALUATION.json。

因此此最小 CPU 资格准备使用 **HeptaRuntime 托管的 ROG**。它仍通过同一 Runtime 的 durable process 接口，不是 assistant-local 科学。

## 实际解释器和限额

环境作业 1a2c9ae5c12-13a23-7b 实际退出0，原完整记录为 ENVIRONMENT_PREFLIGHT.json。

- 实际 Python 3.14.4，isolated=1、no_bytecode=true。
- 入口为 RUN_DRAFT 的 SDK venv Python，解析为 /usr/bin/python3.14。
- 实际解释器7477160 bytes，SHA256：52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41。
- 已实际设置并读回 affinity=[0]、AS soft/hard=268435456、CPU soft/hard=60/65、FSIZE soft/hard=2097152。
- 外层 Runtime cgroup 实读 cpu.max=100000 100000、memory.max=536870912。外层512 MiB供监督与保留使用，不能写成资格自身的256 MiB地址空间限制，也不能把RLIMIT_AS写成RSS测量。

上述是环境前置，不是科学 ENVIRONMENT.json。正式资格将仍执行原入口自己的 resource 和 module-origin 检查。

## 实际监督控制

两项控制只创建等待进程，不导入任何资格源码，不构造任何概率输入或参考。

| 控制 | 实际作业 | 实际终态 |
|---|---|---|
| 原 session 同组90秒终止 | 1a2c9b6ed72-13a23-d5 | -9；Runtime未标timeout；原stderr记录90.00010350800585秒 |
| Runtime110秒触发加原8秒宽限 | 1a2c9b70220-13a23-d6 | timed_out，124；父子孙主动忽略TERM，随后由原Runtime结束 |

第一项 stdout1008 bytes、stderr120 bytes；第二项 stdout1011 bytes、stderr0。所有字节由带独立游标的原 process_read 完整取回，终态均报告 output_complete、output_durable、无截断。对应 failed/timeout 是控制的预期终态，不是资格失败或28例结果。

两组各有真实父、子、孙，保留实际PID、boot_id与start_ticks。后续 job 1a2c9b9c3aa-13a23-fe 退出0，CONTROL_SURVIVOR_CHECK.json 逐一确认六个原PID路径均已不存在，不只是看一行exit code。

原 Runtime 的 runner.py 已实际读取：47411 bytes、SHA256 0af32c1592056e9e8eae1ad6b6a20e78dfd5d44fd22a35cc0fa53fedc736710f。原实现先TERM，再经过8秒宽限KILL。故最终模板使用timeout110，为120秒协议预算保留该宽限及观察余量。控制的创建与终态记录时间差118.757秒；这是记录时间差，不能包装为零误差的物理硬实时保证。

独立90秒guard从模块START计时，在原 Runtime 创建的session/group内运行；资格子进程不脱组。计时覆盖科学、源码读回及ZIP归档，成功路径没有disarm。发生期限时杀原整组。原科学60秒持久deadline及CPU/AS/FSIZE不改。

## 原件接收与失败

科学完成之后仍须同时具备：原Runtime exit0、原资格child exit0、QUALIFICATION.passed、TERMINAL_GATE.passed、精确正常111件名单、包含自身容量的完整ARTIFACT_MANIFEST、47件源前后相同、实际ZIP CRC和全部成员字节相同，以及归档后/报告后90秒期限门。

资格实际文件硬帽仍128件、每件2 MiB、包含manifest合计32 MiB。141项是允许名称全集，不是允许141个实际文件。运输ZIP最多在32 MiB原件总量外允许64 KiB容器开销，单独声明；它没有提高资格目录容量。原stdout/stderr另留，失败也保留已存在输入、raw results和partial；不覆盖较早passed字段，不为补齐计数执行第29次update。

这里保留的是完整有限合成核的功能资格前置。自然kernel error、learned-prior error、calibration coverage、physical cost仍未知；没有模型、Native、权重更新、NDU策略或owner权限的新增通过主张。

## 临时执行器丢失

完成Runtime控制后，assistant临时执行器再次offline。没有为此重跑控制。所有原件已经通过Runtime读取并保存在函数store；本提交直接用Git API持久化这些确切原文及base64原件。ROG原目录、原作业及日志保留。此提交不创建workflow，不触发科学，不更改仓库主线。
