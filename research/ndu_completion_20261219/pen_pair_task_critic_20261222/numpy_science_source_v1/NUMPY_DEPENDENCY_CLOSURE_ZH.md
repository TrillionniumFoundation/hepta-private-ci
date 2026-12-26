# PEN science-only NumPy epoch：依赖闭包与最小后继

状态：SOURCE ONLY。未运行 Python、NumPy、Rust、资格或模型；所有新运行时实际字段尚待 Root。
原失败：Root 报告 science H 1a2b173359b-d253-2dcfa 启动 exit 127；旧 recovery 根不存在，0 model。这里只记录父消息，不伪造尚未读取的失败原件。
合格 build 的正常引用：16e8545ee1f0c6daf5579c4169d5e187571d1d94。原 data：4859a5202773a46abf2224fa6bfa193d5556d764。

## 1. 科学依赖与删除 Torch 的准确范围

| 已冻结文件 | 实际作用 | 非标准库依赖 |
|---|---|---|
| pen_pair_data.py，3ebc2bf77ef5547b6a719f5e274731aa00453265 | 原 ZIP/分组/去重/真实标签；本后继不再执行 data | 无 |
| pen_pair_critic.py，6c241e3130bb28a6cd6ced4d7a377ed2a72f62ad | 512×193 单次 ridge、顺序 F64 评分、同 μ 精确计数 | NumPy |
| test_pen_pair_core.py，9d47eef2cec2ce0902742c2707c166f97dce699e | 原固定 8 算术/格式资格 | NumPy |
| pen_pair_verify.py，5150e3dbbdd4f4aac245beb70a10b3a86d83aa98 | 实际 Rust receipt/逐字输出与操作计数 | NumPy |
| pen_pair_science.py，e5215e3017c999596c5434eafb35dddf3f849325 | 原 8 例→teacher→fit→freeze→test→两次认证 exp | NumPy |
| interval_math.py，e602cbbee55e7abc69d06f7057bfe49cd2abddd1；canonical_reward_math.py，1b926e1f14bbcb2d86b2a1bdf468bc0bcb640aaa | 原有界有理外包 exp(-5/2)、exp(-5)，每个一次 | 无 |
| pen_pair_transport.py、byte_inputs.py、owned_command.py、pen_checks.py、worker_checks.py、build_profile.py、pen_prepare.py、pen_pair_build.py | 固定 I/O、原 Owner、旧 build 只读准入 | 无 |

科学四核及上述薄核没有 Torch import 或 Torch API。pen_pair_science.native 只通过原 owned_command 调用已保全 inference 二进制；模型参数、loader、point/portfolio 前向在 Rust 进程内。Python 不重新编译、不改二进制、不执行 Torch forward。

旧 run_pen_pair.py 的 science 分支确实 import torch，检查版本/CUDA/HIP，调用 set_num_threads、set_num_interop_threads、use_deterministic_algorithms，并在末尾复查。这些只属于旧数值 epoch 的环境合同。旧 rescore_runtime.py 又强制旧 14 个 critical 文件与 torch.classes/torch.ops 两个虚拟别名。因此不能仅去掉 import 后仍称同一旧 Epoch。

recovered_runtime.py 的 Reader、metadata、links 是 stdlib-only 有界读原语；其模块级语句只定义 Path/常量/函数/类，没有访问旧 recovery 根。新 epoch 仅复用这三个原语和 same，明确不调用 current_installed_metadata、epoch_facts、runtime_check，不读取旧 EPOCH_BINDINGS 或旧 recovery 文件。旧源原字保留，不能把其中历史资格声明升级为新 NumPy 资格。

## 2. 必须保持的科学与实际父项

- 原 data_run_v1 完整 DATA_MANIFEST/原 INFERENCE/LABELS/DATA_RECEIPT 复用，0 新 data 请求。
- compile_run_v3 保全 inference 的独立 nlink=1 副本仍是唯一科学执行程序；原 8 wire tests、原 4 Owner 构建命令和实际成功 H 只读准入。
- 原 build SOURCE_FREEZE.json：4511 B，SHA256 31b1d074cdf975938dffb994583d8ca6351a19fb811384a14a92f318b64a912c，blob f464cadfebe78bfd5c5da766a7fa2510a08deaa9。此身份与新的 science freeze 分别保存并检查，绝不要求二者相同。
- 原模型 10664 B / 2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74；原三菜单 (8,4)/(6,6)/(4,8)、λ=1、512 fit、128 calibration、256 exposed test、两次普通 fit exp 与两次认证 exp 保持。
- 原 5888 sessions / 35328 point / 5888 paid head、2 native Owner 调用、15 维工作上界及 48 MiB 输出/52 MiB 科学目录/600–480–540 秒保持。
- 冻结 actor α=1/8 不属于该 science 函数，本后继不调用 actor update，不改其数学。
- 新 epoch 可以产生不同 F64 拟合值；它是新实际执行身份，不能声称与不存在的旧运行时或未完成的旧 science 逐位相同。Rust 对当前 critic 的顺序 F64 逐字门照常生效，不放宽为 allclose。

## 3. 最小当前运行时发现材料

Root 已提供七个固定文件的发现材料；本包提供单次有界 probe 源码，由 Root 执行并完整核收，作者未执行、不安装包：
1. 实际 executable / sys.prefix / sys.exec_prefix / sys.version，以及显式 site-packages 和标准库搜索路径。
2. 保持原 NumPy 2.3.5 版本条件；若实际只有其他版本，当前模板拒绝，另立明确版本后继。
3. Python 可执行文件、NumPy __init__、_core._multiarray_umath、linalg._umath_linalg、实际 BLAS 库、libc/libm/loader 等使用文件的完整 bytes/SHA256、显式 symlink 链与 metadata。绝不能猜旧 inode、ctime 或 package 路径。
4. 当前 BLAS 实际无参整型线程数查询的库路径/符号/ABI；未知则字段为 null，不能把环境变量或 CPU quota 当已测线程数。本次候选入口要求该实际查询可用并为 1。
5. 所有额外 native 数值映射文件都必须在新的 critical 集合里；首末仍核完整 sys.modules、映射文件集合、kernel executable 与完整 SHA。原 /proc/maps 文本地址可不同，集合/身份门不弱化。
6. new runtime profile 与发现 H/normal publication 由 Root 作为独立输入绑定，科学源 freeze 不嵌未来未知 pins。

新 profile 是新 epoch，旧 CURRENT_PROFILE_1/RUNTIME/EPOCH_BINDINGS 不用作通过条件。新核仍复用旧 Reader 的单链接、nofollow、全读/EOF/首末 stamp、异常收尾以及 rescore_runtime 的两遍映射/模块门、2 GiB/16384 calls/4100 opens、8×512 reader 分片和 before 后预留完整 after 的算法。

## 4. 动作和保留边界

新源码/科学输出采用独立 create-only 路径；本包没有 build/data dispatch，没有 Rust 修改或编译，没有旧目录清理/覆盖/重试。失败保留首错、已写 shard、Owner receipt、输入 after、epoch after 和晚期输出错误。质量失败仍作为真实科学负结果保存。

这解决的是缺失解释器导致的启动阻塞。它不证明真实 critic 质量改善，不把新的 Python 数值身份当成递归 NDU、物理费用或独立泛化结论。任何未知 runtime、BLAS、实际 H 或完整 build 接受槽都必须继续为 null/false，直到 Root 提供并核定原件。

## 5. Root 当前系统发现与 probe 硬绑定

Root 新实际系统发现 normal ref 220ff8a65faca589fe43caea34f1e124fee76f52，SYSTEM_NUMPY_DISCOVERY.json blob2897dc3a942e0458ff1285c4bb6300d84a5f8a19：4081 B / 5df9223b9f7828590652bce4611fb954122008677ebdecf9c13428c5a48fa8d2。Python 仍是原 /usr/bin/python3.14 pin，系统 site=/usr/lib/python3/dist-packages；version.py 明确2.3.5、git_revision=c3d60fc8393f3ca3306b8ce8b6453d43737e3d90。同版本不等于旧 venv 的二进制、链接或 BLAS epoch。

probe 将六份完整 file_info 加 version.py 合成七个导入前硬 pin；原 file_info 的 version 字符串在 Python 用整数解析，ns 不经 JavaScript Number。version.py 的 metadata 在本 H 新建，完整原字节仍必须等 Root pin。所有新发现的普通映射文件及模块代码在 import 后完整两遍 SHA/stamp；动态发现部分不冒充 import 前已核。最终 profile 包含所有普通 native 映射的当前 pins，供之后 science 前置全核。

线程发现仅针对实际已加载且 basename 含 openblas 的最多4个文件，使用 RTLD_NOLOAD 与唯一 openblas_get_num_threads。ABI 的一级来源为 OpenMathLib/OpenBLAS v0.3.30 cblas.h blob83686f7433345191193813d825b2616da2963f58，第18行声明 int openblas_get_num_threads(void)。这条声明不是当前 BLAS 版本的观测。若当前对象不导出该符号则记 unsupported，无别名猜测、setter、重试。完整 BLAS/LAPACK/native 映射另行列明供 Root 审。机械 thread-ready 字段不替代 Root 对实际后端的准入；未知不写成1。

probe 只调用源导入、元数据/全读、线程查询及 RNE 查询。显式模型/fit/认证 exp 计数为0，不声称 NumPy 导入与内部库初始化没有数值或物理工作。无 numpy.linalg.solve、无8例资格、无旧科学重放。

science 源复用同一新 epoch 核，discovery=False 时不允许未知 ordinary native mapping。probe 仅在显式 discovery=True 的单次发现模式允许把新 loaded 集合纳入两遍 SHA；两种模式分别写入结果，不混用。

## 6. 新 probe 的失败与工作边界

probe 120 秒 H / 90 秒工作 / 110 秒收尾，MemoryMax=512 MiB、CPU=100%；这些是请求上限，不是已测 RSS/墙钟。原 Reader 的数值 epoch 独立保留 2 GiB、16384 read calls、4100 opens、2048 文件及4096 modules。普通源码/输出读写使用原 byte_inputs，只把该进程的 READ_CAP 收紧为32 MiB、READ_CALL_CAP收紧为1024、WRITE_CAP收紧为16 MiB，不改任何原函数。最终 profile≤256 KiB、result≤8 MiB、manifest≤64 KiB，summary≤128 KiB。

导入后已完成 before 的任何失败均触发尚未尝试的 after；失败的原 snapshot 或 query 不重放。首错优先，后续 cleanup 单列。创建输出根后 fsync 已有父目录；各原 write_new 保持 create-only、完整读回和文件/目录 fsync。最后两报告的实际字节/calls 在 stdout 的 final_byte_IO 中保存；较早的 RESULT.byte_IO 只声明该文件写入前的计量。若收尾写失败，没有自动扩大帽或覆盖重试，stdout 保留 WRITES 前缀与 cleanup。

新的 science 使用相同源码目录但独立 AUTH/输出/H。其运行时输入只可能来自成功 probe 的原 profile，Root 必须先全读其原件、确认完整 BLAS/native 闭包与查询语义后填写 runtime_H、runtime_publication 和完整 profile pin。probe 内部 actual=true 只表示现场捕获的身份；它不是 Root 审批。
