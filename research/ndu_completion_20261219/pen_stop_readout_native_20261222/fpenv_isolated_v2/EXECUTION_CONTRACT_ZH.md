# PNPS 原生读出与同线程浮点环境：隔离八例执行合同 v2

## 本次可执行范围
本包在独立根 `/home/qian-qi/.cache/ndu-pen-stop-readout-fpenv-282018167c22-v1` 准备四个真实本地 crate、原 24 个 registry 依赖，编译原 `hepta-pen-pair-experiment` 的测试二进制，执行一次完整 16 名 inventory 和八个新增 PNPS exact 测试。旧八个 wire 测试只列名，不执行；原 live8、teacher、MiniLM13 均不重放。本包源码尚未编译或运行。

已成功的 live8 仅作来源前件：正常 ref `c6011160c8454a64a9d65131624dc05f34cda8f5` 的完整 RESULT、MANIFEST、两条 Owner receipt 与 Root review 均按固定 bytes/SHA 消费，并在末尾完整重读。原 science 的 H1 / QUALITY=false 保留。新八例不会成为已训练 HEADS/RISK 的质量证明。

## 源码、锁与独立目录
原四 bundle 完整验证 183 个文件 / 1,987,197 B，再在内存对 12 个确切目标验证父 pin、候选完整字节和最终集合，才首次写工作区。原 live8 的 186 / 2,036,676 B 与实际 RESULT 全集合比对；本次最终 192 / 2,101,739 B。新增源含原 v1 stop_readout / FIT，以及独立 observer crate。原 neuron 库 `forbid(unsafe_code)` 字节不变。新 unsafe 仅位于固定 observer crate；不以其他类型或伪 Digest32 替代原依赖。

Cargo.lock 只加入一个本地 package 与 neuron 本地 dependency，24 个 registry package 块保留原字。必须 `--offline --locked`、原 ci-test / 默认 features / target / -j1；不允许 lock regeneration、网络安装或替换实际编译器。当前完整编译 profile 与原 31 个外部输入均做首末核对。libc 与 libm 当前全文件 pin 是该 profile 的组成部分；未声称所有 OS 动态依赖密封。

只写新 `qualification_v1`：workspace、vendor、cargo_home、target、tmp、execution_artifacts 和结果。旧 live8 tree / target / cache / ELF 无写入、无执行。首次完整编译产物保全到独立普通单链接文件 `execution_artifacts/wire_tests`，而后测试使用该保全副本；Cargo 原始产物和保全副本仍须末次核对。保全上限 16 MiB，未知真实大小不预填。

## 同实际调用线程的 FENV 门
每个 exact 测试内部在调用原数值体前后各执行一次独立 observer snapshot，取得 Linux TID、fegetround 和 stmxcsr。不是读取父 Python 的线程状态，也不假设 libtest 的测试线程就是进程主线程。必须前后 TID 相等；fegetround=0；MXCSR 高位保留零，control mask 0xffc0 的值为 0x1f80：RC=RNE、FTZ=0、DAZ=0、全部 SSE exception masks=1。sticky status 0x003f 单列原值及变化，允许由原数值体产生。

16 个 snapshot 共 16 次 gettid、16 次 fegetround、16 次 stmxcsr，全部另记。observer 不写环境。原测试体成功、返回错误或可捕获 panic 后都会尝试 after；panic 原 payload 在留痕后继续抛出，首个数值/身份错误不会被尾部记录错误覆盖。进程被 kill/abort 没有虚构 after。端点相同不证明期间不存在瞬时修改；原固定数值体无环境 setter，仍保留这一观测范围。

新 F64 head/risk 顺序依然是 intercept、每坐标独立 `term = w * z`、再 `value += term`；没有 FMA/BLAS/fast-math。原 F32 `sum / 8` 和最后状态拼接、负零和渐进下溢不改。原 paid Emit 及其旧 F32 mul_add 仍执行并收费；不能用新头读取替代原 paid head。原库的历史 15 维实际用量从 session view.used 取得；新 21 维读出、观察、序列化、复制等费用分列。

## 原 Owner 与严格验收
只有十条命令：一次 Cargo no-run（210 s）、一次 list（10 s）、八个 exact（各 30 s）。每条使用未改的 live8 Owner，必须原 returncode、wait、ECHILD、双 EOF、group absent、first_error/cleanup_error 全部满足；Rust 断言 ok 本身不等于 Owner 关闭。总 work 540 s / final 580 s / H 600 s，8 GiB memory、CPU 200；所有准备、hash、扫描和尾部收件共享期限，不承诺这些独立最坏耗时可以相加后必通过。

list 必须恰好原八 wire 名与新八 PNPS 名，非空、无重复。每个 exact 必须实际单条 pass、0 fail/ignore、15 filtered，并有两条同线程环境记录和该例全部固定 word 记录。固定 17 个 word 行 / 192 对（384 个实际/预期整数导出）逐字核；总 native JSON 33 行。原 paid logits 的 60 对取同一资格内实际原 reference 调用比较；其他 132 对有固定整数预期。未把这些合成参数视作已训练权重 oracle。

入口仅在十条 Owner 全关、8/8、33 行、192 对、全源/vendor/compiler/输入首末、最终 strict disk、完整保全副本及 MANIFEST/H 尾部全部成功后可验收。末端写/close/读回失败可能发生在 RESULT 已写后，因此 Root 必须同时核最终 H、完整输出 manifest、stderr/late_error；不得单读先写出的 RESULT.passed。所有已有输出保留，禁止自动重试或覆盖新根。

## 有限预算与失败
BUDGET.json 将正常及单次失败前缀的父进程读量加 Owner stdout 预约保守计为 1781326271 B，低于原 8 GiB；普通 read_block 调用保守上界 20,000，实际硬门仍 200,000。原 write cap 1 GiB；正常父写上界 160 MiB。子 Cargo/加载器的读写不冒算为 byte_inputs 实测值。

新根逻辑磁盘 2 GiB，最多 96 次完整扫描，每次 20,000 目录/60,000 文件。原 10 s 只是扫描完成后的调度阈值，非连续采样、无最大间隔保证；收尾 strict 完整扫描必过。输出（含保全 ELF）总门 96 MiB、64 文件；RESULT 6 MiB / MANIFEST 64 KiB。首错停止科学循环，已尝试工作和已写前缀保留，不退还预约，不回滚或删除失败证据。

## 实际与未来授权
AUTH.template 的 approved=false、source_publication=null；Root 正常发布并逐字物化/回读后才可生成准确批准件。旧 live8 四件和 H 是已存在事实，不是未来槽。新 compile、eight tests、H、当前 FENV 实际均 null。真实 HEADS/RISK、calibration authority、独立 Python reference words、物理价格及跨语言逐 word 资格均 null；本次八例无需这些未来权重，也不得将 synthetic fixture 自动写入这些槽。

本包没有 HIA 原生浮点实现或性能结论。普通 StopReadout 的入口已加 before/after 包围，但本阶段编译/执行的是其测试 artifact；未来真实权重的普通 bin 调用仍需独立构建/授权/完整五条输出与 after/Owner 验收。
