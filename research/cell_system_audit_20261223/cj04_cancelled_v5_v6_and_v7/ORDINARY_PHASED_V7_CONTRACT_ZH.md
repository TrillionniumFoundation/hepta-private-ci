# CJ04 V7：三段 ordinary 续验合同（尚未执行）

源仍为 555b6055d7ff17abf1e503821dd95f9839213511 / ca426884ddc476d3f5e091b69c0751b9f1121537、原36候选/95保护输入/11137物化文件。当前产品ae不属于本资格源。新增 Cargo/测试/native=0。

## 原命令和缓存

只拆外层 durable job：
1. 原 Worker2：codex-hepta-infer-worker-host --lib、原2项filter。
2. 原 Agentd5：codex-hepta-agentd --test sequence_shared、原5项filter。
3. 原 full3：同一条 just test 带 neuron/worker-host/agentd 三个 -p；不拆成3条可能改变feature统一行为的命令。

保持 --locked --retries 0 --test-threads 1、CARGO_BUILD_JOBS=1、default profile/features、Rust1.96。full保持原skip输出及实际native恰1项SKIP门。原Neuron5只继承完整原raw/JUnit/gate，不重开其targeted命令；原full范围自然包括库测试，此范围不删。

target始终为 /home/qian-qi/hepta-cell-fcf2-cj04-sequence-20261223-v1/cargo-target-v5。由Cargo按原编译器/锁/flags/profile判断已完成fingerprints/object是否可复用；不清理、复制或修改缓存。中断单元可由Cargo重编译。缓存命中不能当测试通过，也不预言节省多少时间。

## 三段身份和严格顺序

新入口 run_ordinary_phase_v7.py worker/agentd/full；每阶段只有一个原just命令。key依次为 fcf2-cj04-ordinary-worker-v7-20261223、fcf2-cj04-ordinary-agentd-v7-20261223、fcf2-cj04-ordinary-full-v7-20261223。入口不调用h，不自动启动下一阶段或重试。

每次root GO只允许该一个stage。后两个GO绑定前驱RESULT和真实job ID/request digest，以及原request/started/exit/exit.witness四文件；要求outer exit0、非cancel/timeout、完整持久输出、nonce/witness相同、实际argv/cwd和INVOCATION_ID一致。仅RESULT=PASS不足以前进。前驱全部STAGE_ARTIFACTS再次按hash检查，链始终绑定同一V7 request/source/session。

任意未知、取消、非零、原件变化或目录已存在均fail-stop。未知启动只能查原key/request，不另造key重投。原V5/V6两个RESULT仍缺失，不补造PASS。

## 累计7200秒

原已占用区间从原launcher创建时间到实际terminal计算：
V5=569610ms，V6=464404ms，合计1034014ms；新统一剩余6165986ms。历史编译、5项已通过测试及两次取消均保留并计入；不能因0新增测试称0计算。准备/只读诊断的工程费用另存，不抹掉。两份systemd原CPU与舍入memory峰值保留，峰值不相加。

Worker入口最先采样CLOCK_MONOTONIC，以该原origin+6165986ms创建唯一SESSION，绑定boot ID/time namespace/request/source。后两段只读同一截止，不续期；所有V7阶段间等待也计入。此口径是“原两段已观察ordinary占用+V7连续剩余窗口”，不是追溯恢复V5没有记录的原monotonic deadline。

新helper在命令前后、源guard后和结果写后检查同一截止，并用SIGALRM唤醒后重查整数monotonic截止。确认到期时保留EXPIRED原件，向当前自身原PGID发SIGTERM：必须PID=PGID且SIGTERM默认，绝不使用保存的他人PID。外层每job最多6166s、8GiB/CPU200/nice5；后续实际内部剩余更少。原runtime仍负责整个unit终止及权威状态。

调度、文件I/O和终止清理不是硬实时；额外清理/超支须保留实际成本并拒绝及时成功，不能声称物理执行绝不超过7200s。任何超时/取消后均不自动推进。主阶段结果必须同时有原件、共享截止检查和authoritative outer exit0，后来root复核/发布的时间不冒称实验执行时间。

## 范围与归档

两个取消actor/reason在原件中均未知，不归因。原797 sealed CLI只作既有fixture前置，不称555b/ae同头CLI。普通scorer/signer是功能夹具，不是任务收益/训练/RSI证明。native、fix/fmt等仍各自等真实结果后的独立GO。

包只收V5/V6完整stage及自身runtime普通文件、两份诊断/原日志/原状态、原request/GO/launch、36源快照、14旧+2新runner、新合同/请求/launcher模板/封包源码。每成员有源路径/bytes/SHA256/Git blob；打包前后原件核对。无target/大CLI/凭据/其他job。此前prepare/native独立包未冒称在此重新全收；本包没有未执行V7的成功产物。AST与打包仅工程检查，不是科学资格。
