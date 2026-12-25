# 原始 binary64 标量核：独立执行合同 v1

## 1. 冻结范围与新增前置

本目录只接线已发布的 `raw_f64_quantization_20261221` 四源与其数学稿，不修改它们。首次执行前须完成全部新源的静态审阅、身份冻结、Git 发布和发布字节回读。当前写源阶段禁止 import 候选、枚举案例、生成 Core、编译或原生调用。`common.py` 的唯一身份冻结入口另外授权，只哈希指定依赖和读取既有资格结果，不调用任何案例／Core／模型／编译入口。

固定前置为 Linux x86_64 little-endian、CPython 3.12.16、既有干净 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580`／tree `483bd62aa58ceab2330a82b7c8ecf1a1ebfb511c`、已核验 GNU ld 2.44 字节身份；不允许 `HEPTA_HIA_*` helper 选择变量。输入闭包包括本目录七源、原 scalar 四源及数学稿、固定身份 helper、固定 `ownership.py`、八个 compiler 文件、linker，以及既有成功 v2 的完整 65 成员和 MANIFEST。现有 18 actor 结果不是本标量资格的新前置，不会重跑；既有 v2 同样只回读身份与实际整体终态。

v2 必须符合原固定 RESULT/MANIFEST SHA，整体 passed／exit 0、driver 0、非 timeout、output_complete、最终 ECHILD、observed=[]，内层 437 项实际完成。不能改用旧 v1 的内部通过／外层失败记录。新 outer 必须在新的独立进程中运行；沿用已经实际资格验证的 Owner 类，不改其绑定，也不把旧 outer 脚本换 driver。

## 2. 两次构建和一个 worker

新 `outer.py` 启动唯一 `run_scalar.py` leader。driver 先以真实子进程执行 `build_scalar.py`，实际 wait 返回 0、完整输出 manifest 与 build RESULT 均通过后，保存不可覆盖的 BUILD_EXIT 回执及其日志身份，才启动唯一 `worker.py`。worker 重新核对该回执、发布 freeze、Core／object／shared／两 receipt；使用一个 shared 库中的五个固定导出。两次 `build_core` 分别为 object／shared；直接 native codegen、borrowed extent 8，既不使用 LLVM，也不宣称自举。

driver 的 build 返回 0 只允许本次 worker 使用刚生成的产物；不是外层生命周期资格已经完成。两个 child 都是新 outer 所有 leader 的后代。整体完成只能在新 outer 实际收回 driver、限定所有权清理和最终 ECHILD 后确认；任何内层 RESULT 不能提前充当后续集成的已通过资格。

worker 的 CPU 限额 60 秒、地址空间 512 MiB、core dump 禁用。新 outer 的 180 秒是 owned driver 的 wait 窗口，包含两次构建和 worker；启动前身份／发布检查、最多 5 秒 leader reap、最多 5 秒 adopted drain 和结束后文件 I/O／哈希另记，不能写成全部 I/O 的绝对截止。沿用 Owner 仅对自身创建且未回收的 leader 组操作；不向推测 PID 发信号，不承诺能终止任意逃离组的后代。

## 3. 固定案例与预期计数

重复位模式保留原 `scalar_cases.py` 案例身份和顺序，不去重，不按结果调整。先完整 mathematical_cases，再完整 buffer_cases。数学参照保留 Fraction 舍入和仅限有效有限值的 Python ldexp／round；无效位模式不先进入浮点运算。

| 组 | 调用数 | 预期成功 | 预声明拒绝 |
|---|---:|---:|---:|
| exponent_grid | 81,920 | 41,330 | 40 非有限＋40,550 域外 |
| midpoint_neighbor | 1,860 | 1,800 | 60 域外 |
| r54 | 20 | 20 | 0 |
| named_edge | 140 | 90 | 40 非有限＋10 域外 |
| buffer | 95 | 10 | 85 |
| 合计 | 84,035 | 43,250 | 40,785 |

五尺度调用数按 s=12/16/20/24/28 为 16,711／16,759／16,807／16,855／16,903；成功数为 8,554／8,602／8,650／8,698／8,746。全 u64 状态计数：0 为 43,250；Core 10/11 各 25；Core 12 为 80；Core 13 为 40,620；ABI `1<<32`／`2<<32` 各 10，`4<<32` 为 15。所有计数是执行前固定断言，不是当前已运行结果。

## 4. 所有权、保存与失败

所有参数指针只能来自本 worker 正在持有的 ctypes 分配；普通情况两个独立 64B 分配、源／目的在第 16 字节，其他布局使用一个 64B 分配。相邻、同址、正反一字节交叠都是明确自有切片；长度 9 的声明也有实际足够的自有空间。null fixtures 使用 None。不给 worker 传入任何外部地址；本组不伪造地址 wrap 用例。

每个案例先记录并 flush `before_call`：唯一序号、原案例字典、预期完整状态与参照输出、两侧分配的全部前字节及布局。随后调用 native，立即记录并 flush `returned`：完整 u64、分解状态、全部后字节、8B 输出与仅 ctypes 调用及返回转换的纳秒计时，之后才断言。成功只能改变指定 8B output，所有 guards／源区／其余字节必须一致；拒绝时所有自有分配完全不变。预声明拒绝属于资格成功需要验证的行为。

原记录采用 `cases.jsonl.gz` 流式保存，gzip 仅压缩原件、保留全部行；每次 flush 会刷新 Python／gzip 流，但不宣称逐例 fsync。若崩溃导致压缩尾未写完，保留原文件和 before_call，不补造 returned。首个未预声明状态、值或字节差异立即失败，后续不运行，不修源重试。保留实际标准输出／错误、子进程退出、开始／结束 UTC、独立时钟范围、完整成员身份与输入前后哈希；MANIFEST 不包含自身。

新 outer 的 RESULT 只能记录其观察到的 driver 真实退出和清理状态。最终整体通过还必须由调用工具的父层收集新 outer 自身的真实 OS／工具 exit 0；不能凭正在运行的进程已经写出的 passed 字段替代。异常和未闭合清理只保存 partial／failed，不称通过。

## 5. 解释边界

本次是五尺度标量功能资格，没有权重、模型、数据集、96 字段域、one-hot／used 约束、预算、NDU、动作选择、训练或性能比较。有限案例不等于所有输入枚举，一般数学理由沿用固定理论；原生时钟含资格测量开销，不能据此宣称 actor 加速。本输出只有全部 84,035 项、身份、实际退出与生命周期都闭合后，才可作为下一轮 96 字段融合转换的前置。
