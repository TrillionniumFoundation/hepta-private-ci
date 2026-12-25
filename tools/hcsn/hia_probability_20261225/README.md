# HIA Q30 paired 概率目标检查器

本目录将 20 类、10 pair 的**绝对概率目标可行性**写成显式 HIA 整数/布尔程序，并已在现有 HIA 运行时完成实际 VM 和直接 x86-64 native 对照。不是训练器或投影器。公开 JSON 是保留原始验收身份的脱敏派生视图，不是新的执行回执。

## 已执行结果

`native/VALIDATION.json` 是最终原始验收的公开派生视图；`original_raw_sha256` 绑定私有归档中的原始 bytes：

- 1,925 个 typed 输入：实际 HIA VM、实际 ELF shared image 和 Python 任意精度整数参照全部一致；834 个接受，1,091 个拒绝。
- 6 个错误 arity / 超范围整数 / bool / null 输入在解码层和实际 VM 被拒绝，没有传给 ctypes 隐式截断。
- 源码 round trip、Core admission、Core/object/shared image 哈希链接均通过；零不一致、零堆分配，最大 VM 步数 315。
- 包括 simplex 顶点、随机有效目标、随机参数突变、INT64_MIN/MAX 冗余边界、负重构概率、奇偶错误、错误质量和 10Q 累加压力例。
- 从编译/链接调用开始、包括随后 VM、native 和记录整理的观测区间耗时 87.956945 秒。该数值不是 native 每次调用耗时，不支持训练加速或运行时性能比较。

工作负载 `frozen/WORKLOAD.json.gz` 固定保存 1,924 个 typed 输入及 6 个 codec 输入；两个 qualifier 都显式追加同一个 10Q 压力例，因此最终 typed/native 数为 1,925。观察行保存在 `native/OBSERVATIONS.json.gz`。

实际执行环境为已有的 Linux x86-64 release，提交
`321daf28ef230a532f0f382469a9f6fc4f4fa249`。解释器与包根属于已授权的现有安装；公开视图移除本地个人绝对路径。
实际加载模块及其 SHA 在最终验收中逐项记录。直接后端 profile 为
`hepta.hia.program.direct-linux-x86_64.v1`；由 HIA 直接生成机器码和 ELF object，GNU ld 只链接生成的 object。未使用 C/Rust/LLVM/汇编器回退。编译记录中的 `native_emitted_not_executed` 是编译时状态；后续独立 qualifier 已实际调用该确切 shared image。

`BUILD_LOCAL_API.json` 是本任务记录的现有库 API 调用观察，不是 MCP issuer receipt。它保留原后端声明，不把实际有限输入测试升级成普遍后端正确性证明。

## 精确整数合同

设 Q=2^30=1,073,741,824。每个 class 的整数计数为 P，概率为 P/Q。每 pair 使用

```text
A = P_plus + P_minus
D = P_plus - P_minus
sum(A) = Q
```

它与浮点正交坐标的关系是 `a=A/(sqrt(2)*Q)`、`d=D/(sqrt(2)*Q)`。程序没有把无理数 1/sqrt(2) 表示为一个“精确 Q30 整数”。

唯一导出 `accept_paired_q30_20` 接收 61 个 i64：

```text
mass, (A_0,D_0,L_A0,U_A0,L_D0,U_D0), ..., (A_9,D_9,L_A9,U_A9,L_D9,U_D9)
```

返回一个 u64：1 接受、0 拒绝。接受必须同时满足：

1. mass=Q；上下界有序，输入落在自身区间。
2. 0≤A≤Q、−Q≤D≤Q。
3. A+D≥0、A−D≥0、A+D 为偶数。
4. sum(A)=Q。

区间端点允许全部 i64 范围，只执行比较，不对极端端点取绝对值或取负。进入 checked arithmetic 前，所有坐标已限域；加减绝对值至多 2Q，累加至多 10Q<2^34，均严格小于 i64 上界。数学充要性与不溢出论证见 `PROOF_ZH.md`。此处没有声称机器算术的形式化证明或后端 refinement 已完成。

## 身份和产物

| 对象 | SHA-256 |
| --- | --- |
| HIA source | `8d3f7c2bf367ba5ef40dafbe7b2b9bb886349ff3b09bf12aa0b0d9a8773acccc` |
| admitted canonical Core | `8a23070c1f68ed997c0bf7921cb8b9692a702d6de099ab4fcedb42dc5a10e5e7` |
| 12,672-byte object | `ba1ab4973dec778c8e2f114facba656ad2c070249d195b865fb21c61d0b6b5ce` |
| 21,920-byte shared image | `055975fedfcee3502d077741818dd25a053164318e974e375173b01702e7fd6b` |
| public qualification view | `8978e07888d272d3a3e192e41316dc6f0aeb001b7250deae4c0997d3fd31e4bb` |
| original raw qualification | `df36c371fb84ec34be07b36e26b85a674d796ae91b4779d820def8fbd5deedbc` |
| public build view | `d983dddd15c4683582a1f7e5fdb64d619ac44dbbbd1f1af9e3a945183996a4f3` |
| original raw build | `5325ea705c6aa789cd3667ea75f3c3754ac6b6150020faa282cb956bb14616a9` |
| decompressed workload | `6d419452ede365b771bd73c3dfd62451bcc223c3a6cf5bf087b82a198acaa8c2` |

机器 text 为 11,880 bytes，函数 frame 为 3,696 bytes。完整 Core、object、shared image、构建观察和逐例观察均保留。native qualifier 从打开的 regular inode 重新核 SHA 后加载 `/proc/self/fd/...`，并在执行后再次核验 object/image。Linux loader、libc、硬件及后端实现仍在信任边界内。

## 复现

在具备相同已授权 HIA package 和 Linux x86-64 ABI 的环境，先指定 HIA_PYTHON、HIA_PACKAGE 和 PRIVATE_NATIVE_OUT；原始验收输出保存在任务私有目录，不能直接作为公开记录发布：

```sh
"$HIA_PYTHON" -B native_validate.py \
  --package "$HIA_PACKAGE" --prepared frozen --out "$PRIVATE_NATIVE_OUT"
python -B public_view.py \
  --raw-build "$PRIVATE_NATIVE_OUT/BUILD_LOCAL_API.json" \
  --raw-validation "$PRIVATE_NATIVE_OUT/VALIDATION.json" --out public-staging
```

`native_validate.py` 和 `public_view.py` 都不覆盖既有输出。qualifier 设置 CPU 180 秒、地址空间 512 MiB、禁止 core dump，并为链接器使用已有 parent-death guard。准备源程序和固定工作负载可用 `python -B prepare.py --out fresh-frozen`。

`public_view.py` 是确定性的公开派生步骤：保留 runtime commit、全部已加载模块 SHA、Core/object/image/工作负载/逐例观察 SHA；用占位符移除个人运行路径，并将命令捕获的十六进制输出换成其原始 bytes 的 SHA 与字节数。每个公开记录同时保留原始记录 SHA、派生脚本 SHA；公开 validation 的 `native_build_receipt_sha256` 更新为公开 build 的 SHA，原始 build SHA 在 `original_native_build_receipt_sha256` 保留。公开记录的 hash 与原始记录不同，不复用 issuer ID，也不声称重新执行。

`check.py` 和 `SOURCE_QUALIFICATION.json` 保存最初在不含 VM/native 模块的公共源码快照上执行前端 admission 和任务自有子集解释器的历史结果；该解释器明确不是实际 HIA VM。其当时的阻塞状态已由本目录最终 native 验收取代。没有重写旧观察来伪装当时已执行 native。

最初两次 MCP discovery 返回的是已有失败 job 的缓存；当前 filesystem 检查和新的只读 discovery 已确认现有运行时可用。连接记录也由 `connection_view.py` 投影为公开视图：只保留资源类型、状态和 catalog/profile/manifest 摘要，移除内部 host、job/request ID 与 artifact URI；`original_raw_sha256` 保留原始身份。该结果在 `CONNECTION_OBSERVATION.json`。本任务未改 runtime profile、权限或生产安装。

## 与 HCSN 方法论的边界

本检查器可以作为整数 wire 的目标准入步骤，检查已生成或已量化的绝对 paired 概率目标。它不接收 residual T，不计算 base+T，不保证更新后网络输出仍为 simplex。

连续概率多面体的投影/linear oracle 仍在 `probability_write_20261225`。连续可行点不保证存在符合所有整数区间和奇偶条件的 Q30 格点。量化覆盖、Q30 目标生成、QP solver、网络训练和动态神经算子均未在此 HIA 化。有限用例相等也不是普遍后端翻译证明。本目录没有 production adoption、native/BP 速度比较或训练优势声明。
