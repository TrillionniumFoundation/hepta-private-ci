# 冻结 learned readout 的 HIA 原生化

本阶段保持原七参数模型和原评价记录不变，将其两个读出权重、一个偏置实现为 **51-op、单块、两个 unsigned 参数**的 HIA Core。确切 object 与最终 ELF 通过了独立模型的全输入精化检查，并完成 **262,443 次实际调用，0 差异**。其中 16,472 个合法返回与原 hard-state、one-hot、F64 仿射读出逐位一致。

## 原模型保持不变

原模型 SHA256 为 `501850f0df6a6f2a8fa16f3a296cfdd47c27bff34ed0571905397731d2e0bcd4`，来源为已发布 `memory_hold/TRAINED_MODEL.json`。使用原 `gate.read_weight` 和 `gate.read_bias`，没有采用 `heads.memory` 等事后拟合 head。

三个参数的精确值为 `(9015750,8992902)/2^23`、`16617873/2^35`。对现有 Q12 槽值 `p`，原读出为 `y=(W*p+16617873)/2^35`，新 unsigned 入口返回 `z=2^55+2^16*(W*p+16617873)`。消费者检查拒绝 sentinel 后，以精确整数去偏再除以 `2^51`。合法域 `z` 为 `[33609739125456896,38450033050320896]`，与 `2^64−1` 拒绝值分离。

`THEORY.md` 给出掩码、负数修正、显式 wrapping 算术、全状态合法性和原 F64 路径等价推导。`REVIEW.md` / `REVIEW.json` 为独立只读审阅，固定实际读取的源、契约和参数身份。空槽数值为零时仍返回 bias，调用者须另检 validity；返回一个数值不能解释为该事实已知。

## 实际独立机器验证

使用 HeptaRuntime 当前发现的 catalog、compiler、backend 和 validation profile。先做 Core admission，再由直接后端生成实际 object/shared ELF，随后独立 checker 读取这两个原始映像。没有 LLVM、C/Rust 代码生成或外部汇编器；shared 链接使用身份已记录的 GNU ld。当前选用的是 hosted compiler，不能称整个编译/Agent 服务已经 HIA 自举。

| 对象 | SHA256 |
|---|---|
| 原候选 JSON | `31378ff4e3996c392dc54936657d24e465a87ba74ab3936d6f9dddc60ef34750` |
| canonical Core | `504de7d3b4a5158fcfddb7272536c759c1d74ee56a5d9e764be8a223438b9b53` |
| object | `b83e581ac4719d836a9425de919149be945f8fd4d104c4da0b36c31d0009bb03` |
| shared ELF | `11f10cc6319dc452ef3228286a242adce3a875aac48b401b586e96e58f5210de` |
| 原生证明证据 | `5722654effd68a11d5a3e7a98bcd1bc1a115e89de4e913cf0a09e0fb5c5990e4` |
| 验证回执 | `1d66259efa6e8ad226343300e091063f36b150c020b1f6af925e0d876ce09b98` |

非空调用者前提为 SAT，内存越界、SysV 破坏、缺少终止结果、Core/最终映像行为差异四项均为 UNSAT。五份实际 SMT 查询完整回收并检查 SHA256。`producer_reemission_used=false`；验证模型耗时 4.883526 秒，Z3 4.15.4。模型记录 239 条指令、657 个符号执行步骤、1 条 Core 和 16 条机器终止路径。

ELF 为 13,728 字节，text 为 1,517 字节，函数 frame 为 496 字节。模型观察最大栈用量为 552 字节；调用者 16 KiB 活栈前提仍保留。证明范围是指定 Core/x86/ELF 模型，Python checker、Z3、真实 loader/调用者及硬件模型的可信条件没有被本阶段证明。原构建回执中的 `backend_refinement_proved=false` 和 `native_execution_qualified=false` 是构建时的记录，保持原意；后续验证与执行使用自己的独立记录。

## 实际资格与原查询

执行前固定源与输入于 `execution_1/EXECUTION_FREEZE.json`，SHA256 `339e31377fb367667b4ef2ea79e78b4d4eed9ad3908a0d805d660d8643ad3b2c`。配置主机实际允许 operator 执行；Linux x86_64、i5-3230M、CPython 3.12.3、glibc 2.39。使用独占目录及一 CPU 配额、256 MiB 上限、nice 15、60 秒超时请求，不更改生产 slot。

| 类别 | 实际调用 |
|---|---:|
| 两槽各自全 16 位字 × 两种 validity | 262,144 |
| 双槽合法边界与两个地址 | 72 |
| 高保留位 | 180 |
| 非法地址 | 15 |
| 未查询槽的越界值 | 16 |
| 未查询空槽的非零 `+1/-1` | 4 |
| 原先保存的 episode 查询 | 12 |
| 合计 | **262,443** |

`attempted=returned=journaled=262443`；16,472 合法、245,971 拒绝，整数及 F64 不一致均为 0。另有 12 个宿主类型/范围拒绝，没有进入 native 调用。请求日志 4,199,088 字节、返回日志 2,099,544 字节；压缩分片均小于 512,000 字节，已从实际主机按版本固定分块回收，压缩和解压后的完整 SHA256 均核对。

实际循环和日志同步耗时 **2.092528 秒**，CPU **2.072245 秒**，进程峰值 RSS **18,944 KiB**；supervisor 创建至终态 **4.796 秒**，退出码 0，stderr 为空。编写、交互、网络传输等完整外部成本未计全，不据此宣称净性能收益。

原 12 个 episode 只用于工程对应性检查，不新增独立科学评价样本。它们在此前阶段已经评价过，原目标仅用于结果评分，未参与门或 readout 返回。三个 profile 的结果如下：

| 原 profile | 查询数 | 已存 payload 正确数 | 原 affine readout 的本子集 MSE |
|---|---:|---:|---:|
| overwrite schedule | 4 | 4 | 0.001684446558637317 |
| dense interference | 4 | 4 | 0.002388567587442691 |
| marker corruption | 4 | 2 | 0.6871947175489043 |

这些值是原来固定的前四条查询，不代替 64 条总体结果，也不与别处 identity-read / refit-read 的指标混合。原生化保持了非零读出误差和两个污染错误。

独立 `verify_saved.py` 不导入生成器/资格实现、不调用 ELF 或 solver，用 exact Fraction、signed-byte 状态解释重新检查全部 **262,443 条保存记录**、16,472 个 F64 结果、完整单槽覆盖顺序和 12 个目标评分。实际只读检查通过，记录在 `SAVED_BYTE_REVIEW.json`；该检查本身新增 native 调用为 0。

## 失败、修正与复现

独立源码审阅发现资格脚本初版把已完成 query 数硬写为 12；在首次执行之前已改为实际完整记录数，并分别保存计划数和实际调用数。还补入未查询空槽非零的四个有限检查。原/新源身份与精确两处 diff 范围在 REVIEW 中。模型、Core 和数学契约未改变。

首次传输请求因为 executable 没有使用绝对路径而被运行时拒绝，没有创建作业；以明确 `/usr/bin/python3` 的新请求完成传输。之后本地收集曾因单个命令参数过长被操作系统拒绝，改为独立 64 KiB 分块写入后校验完整日志。实际 native 作业只执行一次，没有把传输重试计为新实验。原始过程保留在私有回执，公开的 `PROCESS_OBSERVATIONS.json` 保留真实身份、终态与上述修正。

仓库根的只读复核入口为：

```bash
python3 tools/cells/native_memory_readout_20261228/verify_saved.py --check-manifest
```

真正再次调用 ELF 的入口是 `qualify.py`，须在满足同一 Linux x86_64 调用及实际执行权限的环境中另选不存在的输出目录，并重新记录成本。只读复核不会加载二进制。

`PUBLIC_FILES.json` 精确列出新公开字节。原模型、SMT、数值结果、ELF、journal 分片均保持原字节。BUILD_RECEIPT 仅对六个绝对构建机路径作明确公开投影；原始 hash 与公开 hash 分别记录，原私有 preimage 不声称可从投影恢复。所有 scoped proof 与实际运行身份独立保存。

当前门、MEM、readout 三个局部核都有相应执行证据；本阶段 readout 的输入是此前原生回放已保存的最终状态，**没有把分阶段证据冒称为一次新执行的三核组合流水线**。原始特征/地址/payload 解码、validity、会话与owner接线仍由调用者负责；完整 encoder、原生训练和普通 Agentd 学习闭环仍需独立完成。
