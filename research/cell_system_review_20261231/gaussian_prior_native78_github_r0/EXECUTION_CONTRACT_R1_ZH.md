# Gaussian 纯先验迁移资格封套 R1 草案

## 范围和原件

只资格冻结的一次 prior edit 数值/ABI 算子，不写业务 owner、模型注册、journal、采用或恢复许可。原 R0 capsule `8879de37c0c11c1fe0f9ae1e8f44e1a1e336414c`、Core `44e83c6b1d1ce78e4edf05e9810537a7901f6cf3` 和二十件原字节保留。本控制片不执行候选，实际参考、官方编译、VM/native、训练和 owner 调用均为零。

R0 total=76 是原计划算术错误，不是已运行结果。固定案例没有新增：51 标准 + 13 同输入重复 + 12 ABI 拒绝 + 2 邻接 = **78**。28 成功 + 38 Core 拒绝 + 12 ABI 拒绝 = 78。78 个不同 ID、标准索引和布局全部在 `inputs/CALL_INVENTORY_R1.json`，不得自适应增删或失败重试。

## 两次独立准入

第一份 reference 工作流绑定自己的实际 GitHub SHA/run/attempt1，生成全部 51 输入，先完整保存每一输入及 manifest，再做一次有限参考计算。每个实际参考返回和完整输出先保存，再检查其冻结预期。所有 13 成功输出作第二路径的整数/有理数及 CPython binary64 舍入比对，完整 2178 个质量字均核对，128/136 按精确 `D_S` 检查相对误差严格小于 `2^-48`。初始/完整输入、实际常数、各返回、归档、资源和环境均在原件中；不是新训练、不是新历史轨迹。

reference 原终态和完整 artifact 必须独立读审。当前 `REFERENCE_ACCEPTANCE_TEMPLATE_R1.json` 的 accepted=false、archive/result/binding=null；native 工作流在此状态**拒绝准备**，不能仅凭 reference stdout 或来源相同进入原生调用。实际原 reference ZIP、RESULT、REFERENCE_BINDING 和外层资格确认须另以精确字节写入新冻结版本。不在本草案中虚构任何旧计算产生的 expected 字节。

第二份 native 工作流用新的实际操作身份启动两个互斥服务：先官方编译，原 invocation 已确认 exit0、原 cgroup 空且关闭后才启动原生阶段。原编译产物全 SHA/长度、CLOSED、原服务身份和 protocol 构成只读 handoff。原生阶段为新解释器，只有这一个已完整绑定 ELF，固定 78 次调用、0 warmup、0 自动重试。没有把旧 native 结果计为新调用。

## 科学定义

固定输入字算子使用每静态节点两隐符号共用的 `RN(RN(wp_new*wh_new)/RN(wp_old*wh_old))`；实际最终 ratio 每字在 [1/4,4]。输入节点 p/pneg/h/hn 全字节相同，正支持/域/原 S/世代都须通过原 Core。它不声称把已经舍入的旧轨迹变成新先验下 fresh native 历史逐 bit 重放。

额外只读 oracle 不导入 frozen reference_words 或 HIA，以 Fraction 解码和 CPython Fraction→binary64 路径计算产品/ratio/归一化字，并逐字比较全部质量；这是对 frozen integer/Fraction RNE 路径的独立舍入检查。确切 raw-lift 分母在 t>=2 使用保存字 `h+hn`，t=1 使用 1。同一输出另受冻结 exact_raw_lift 的有理等式交叉检查。两路径仍共享数学定义；不得称多个无共享假设的模型实现。

完整 17584 frame、两份 1712 模型及 64 外头原样绑定。48/112 的旧净收益 ABI 不复用为本任务；本任务是 **21072→17648，work0，borrow cap21073**。原 process/source/runtime pin 不提供业务权限。

## 资源（各原阶段单次）

| 阶段 | 进程 CPU soft/hard | AS | 进程 wall 触发 | GNU timeout / kill-after |
|---|---:|---:|---:|---:|
| reference | 120/125 s | 512 MiB | 180 s | 190/5 s |
| compile | 180/190 s | 2 GiB | 300 s | 315/5 s |
| native | 60/65 s | 512 MiB | 90 s | 120/5 s |

每个服务实际 cgroup 固定 CPUQuota=100%、MemoryMax=2GiB、Swap=0、Tasks=64、KillMode=control-group、RemainAfterExit=yes、RuntimeMax 对应原 timeout、Stop=5s。AS 是进程虚拟内存约束，不等同后代 RSS；cgroup 的总内存门独立保留。每阶段开始前实际 free>=1GiB。每阶段 raw<=64MiB、ZIP<=66MiB；整 artifact<=192MiB。控制 CPU45/50、reference 控制 wall290/native590，环境准备20/25CPU/wall90、保存件读者30/35CPU/AS512/wall60、保管30/35CPU/AS512/wall60。额外控制预算不扩大原 78 调用或原阶段预算。

控制进程与 systemd 新服务不是普通父进程 fork 的 CPU 硬限额继承关系；每阶段安装并读回自身 CPU/AS，真实所属 cgroup 另核。不借旧主机或 Colab/Kaggle allocation。拟采用新 GitHub Ubuntu24.04 attempt1、Python3.12.16，实际 Python/stdlib/动态库/工具字节在准备时冻结；尚无新真实调度/实例。

## 官方路由与计数

官方 Hepta 固定 dc7c2d68440cc030426054e19665b6f20a85290a 的250 Python/resource/pyproject 字节（3820564 B），来源索引逐 path/Git/SHA 核对。外部官方 checkout 仅用于复制这些冻结输入，后续不读可变 checkout。拒绝 ambient selector，再用隔离解释器与明确环境。原 helper mode 必须未选择；本片只 hosted direct，不是 B3、自举或生产推广。

官方调用上限/验收：assemble1、build1、emit2、compile1、verify6；保存进入和 return-event 两计数、所有 linker 命令、完整 Core/报告/ELF。Core 自写结构统计1064是无 terminator 的 operation 数；官方 `ops_and_terminators` 预期1234=1064+170。这些尚未获官方 parser/effects/loan 通过，实际失败保留，不能仅修改期望数继续。

## 监督复用与终态

从 ACT R3 2e0472dd2450a00726d1904c6b53736742c92c62 逐字复用 tool 至 stop_original 的十二个函数，包括 held original cgroup fd、original MainPID pidfd、InvocationID、原目录消失与替换拒绝、完整 cgroup.events 读取、原终态及 stop 边界。run_service 从原 run_native 做显式阶段参数变更，完整 diff 和函数体 SHA 另列；没有声称新服务已实测或所有失败分支已覆盖。

成功联合门：原服务外层0、原 pidfd terminal、实际 ExecMainCode/Status、原 InvocationID、原 cgroup 空/closed、RESULT/CLOSED/完整 ZIP、无失败文件；随后新只读 reader、工作流全部成功、原 artifact 完整取回及 API identity 复核。已有 RESULT 或全部数值返回不能覆盖控制/保管失败。超时是终止触发，含 cleanup 的真实外层时段另记。late FAILURE 同样拒绝。

每个 native 调用前完整 intent+实际 backing+range fsync；return 后全部 owned 字节及原 rc 先 fsync，再验收。正常 Core/ABI 拒绝要求所有 backing 不写；trap、分配失败、进程消失保留最后 intent/partial，不能记成普通拒绝、退款、重试许可或 owner 释放。32B 红区、零长 dummy、三组别名、三范围 extent/null/overflow、双向邻接均逐字核。相同输入重复不是组合幂等性。

## 当前状态与后继

本稿是可读控制源/两工作流草案，没有创建 Git refs 或发起 Actions。其 source-only 验证只能覆盖 AST/固定文本/案例 ID/监督复用，不赋予数值或原生资格。先完成根审和精确 reference-only 请求，再保全实际参考原件；native 的后继执行身份与参考接受字段仍为空。原 R0 以及所有历史结果保持不变。
