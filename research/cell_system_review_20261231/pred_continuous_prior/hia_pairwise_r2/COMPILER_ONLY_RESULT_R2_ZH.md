# Gaussian HIA pairwise R2：生成器修复与官方编译资格

## 结论与范围

R2 已在固定 Hepta 编译器 `4959d90065628ef211531e7272e74d4f980d11b3` 上实际通过 assembly、Core verifier、机器码生成和 GNU ld 链接。共享库为 **67,816 字节**，SHA-256 为 `ae8bb3b9e9fb3597aeb64a5063799e50e4d8ca1f030a19a0b942422d9d81d7c1`。

本结果关闭 R1 已观察到的无返回值指令语法错误及后续编译阻塞。它不授予 VM/native forward、数值正确性、owner、adoption、daemon 或 RSI 资格。原 Gaussian 云任务仍为独立的 UNKNOWN 记录，没有重投或合并计数。

## 修改

基线为 hepta-private-ci `ddf18b23484bf197618cf3c1876fe23469cec716` 的相邻 `hia_pairwise_r1`。原生成器在 `typ is None` 时省略赋值左侧；官方 assembly 要求无输出指令也使用 `_ =`。本轮修改生成器，并以 R2 名称保留新版本，原 R1 文件和失败记录完整保留。

图保持 1,340 行与原指令顺序。除模块名 R1 → R2 外，只增加 60 个 `_ =`：36 个 store、12 个 void call、8 个 loan.end、4 个 owner.drop。R2 source 为 62,859 字节，SHA-256 为 `a43572787cc9d2d1830befbf4603941106e6ce673c6b0947a40eaa91d711a510`。profile selection 与 reference digest 同步更新；原 scalar reference 未变。

原生成器重新渲染与已发表 R1 原图逐字节一致。新门禁还调用固定 parser，对保留 R1 源重新观察到 line 518 的同一错误。这是独立负对照，并非未公开的原 R1 私有 runner 的完整复现。

## 实际调用与产物

| 范围 | 进入 | 成功返回 |
| --- | ---: | ---: |
| R1 负对照 assembly | 1 | 0 |
| R2 assembly | 6 | 6 |
| R2 Core verifier | 12 | 12 |
| R2 machine emission | 2 | 2 |
| R2 compile | 1 | 1 |

这些是 profile 记录的真实官方 API 调用次数，不是六个数值实验。profile 内部反复解析与验证固定 reference；compile 也重新 emit，并要求与输入 image 完全相等。两条 linker 子命令为版本查询和共享库链接，均正常返回 0，使用官方 parent-death guard。

生成 Core 为 16 个函数、147 个 block，SHA-256 为 `d71b8c398542838e644249282be1e51c214ea1b2d39def5912d8b59351458e44`。机器码文本为 53,488 字节。Core、object、text、ELF、profile、exports、borrowed-buffer sizes 与 linker 身份均绑定到官方收据。导出为 `gp_seed` 与 `gp_step`，各声明 17,584 字节 borrowed-buffer ABI。

## 外层验收与复核

执行 job 为 `1a2d0ba71db-5600-21e`，外层 durable succeeded，exit 0，未超时、未取消、没有自动重试。接纳同时要求外层成功、完整 CLOSED 文件清单及不存在 FAILURE。独立读取任务重新核对 CLOSED 中 12 个文件的完整长度和 SHA-256，并确认 runtime job identity 一致。原包随后通过带 immutable version 的分块读取复制到本地，再次通过整个 ZIP SHA、CRC 与逐文件 CLOSED 校验。

`COMPILER_ONLY_R2_RAW.zip` 包含精确 runner、完整输入 manifest、R1 原图、R2 overlay、原 scalar、生成器、Core/object/text/ELF 和原始官方收据。文件为 770,708 字节，SHA-256 为 `4d2f9dbb0e18a1d796b008dcf4097d45d7f41f5bbf9f439e0cf124f46889ba61`。原始参数包含执行目录与进程标识，不含凭据。

编译器 base 的 6,341 个文件和 candidate 的 6,343 个文件在前后逐项核对内容、大小、类型和 mode；Python executable 与 linker 也在前后核对。主进程使用 `-I -S -B` 且禁止优化模式；拒绝非空 HEPTA 外部实现选择器，仅允许监督器的 `HEPTA_RUNTIME_JOB_ID` 元数据。官方 linker guard 子进程使用 `-B -E -s`，没有宣称其继承主进程的 isolated/no-site 设置。

门禁为 150 秒 wall deadline、120 秒 CPU 软限、2 GiB 地址空间和 32 MiB 输出预算。成功收据记录的检查阶段约 2.855 秒，不作性能比较。该包络固定源码、解释器和 linker；没有声称封闭整个 OS、动态链接器、标准库与 libc 状态，也不是整体编译器形式化证明。

## 下一资格切片

独立 R2 数值协议应先更新仍绑定 R1 profile/source digest 的 model packer，再冻结原规则、模型与输入，对新 ELF 做 VM/native 完整帧对照。compiler-only 的所有 VM/native/model/owner 计数为 0，后续结果须另立身份。原 UNKNOWN 云任务不能由新实验填补。

## 固定来源

- [R1 生成器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ddf18b23484bf197618cf3c1876fe23469cec716/research/cell_system_review_20261231/pred_continuous_prior/hia_pairwise_r1/generate_reference.py)
- [R1 官方失败记录](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/ddf18b23484bf197618cf3c1876fe23469cec716/research/cell_system_review_20261231/pred_continuous_prior/hia_pairwise_r1/COMPILER_ONLY_FAILURE_R1.json)
- [固定 assembly 实现](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_agent_assembly.py)
- [固定 native producer](https://github.com/TrillionniumFoundation/Hepta/blob/4959d90065628ef211531e7272e74d4f980d11b3/hepta/hia_program_native.py)
