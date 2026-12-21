# HIA Q48：三条 65,536 行完整原生累积流

## 本轮结论与证据范围

此前的 [wide accumulator 核验](../hia_q48_wide_accumulator_20261221/README.md) 已检查单步算术、代表性状态、拒绝边界和生产数值范围的源码推导。本轮补充一个具体缺口：从零状态实际连续走满 65,536 行，而不是只把合法大状态直接作为单步输入。

本轮在已配置的 desktop 主机上重新执行先前生成的**同一份 HIA 原生 ELF**。三条冻结流共完成 **196,608 行、589,824 次原生标量调用**，每一行都与 Python 无界整数对照。另一份不导入运行器、不调用原生库、不模拟双字加法的脚本，利用分块前缀的闭式整数值回放全部观测记录，也通过。实际结果分别在 [result.json](evidence/frozen_run/result.json) 和 [independent_replay.json](evidence/frozen_run/independent_replay.json)。

这是三条完整固定轨迹的数值互操作证据。它没有建立任意输入序列的全输入原生等价证明、生产 owner 状态事务、行来源证明、通用 i128 API 或训练速度优势。此前的 HIA 源码、测量原文和 wide 报告均保持不变。

## 冻结输入与实际输出

定义 \(M=2^{27}\)、\(P=M^2=2^{54}\)、\(B=2^{64}\)。每条流从 \((h,\ell,n)=(0,0,0)\) 开始，表示 \(A=hB+\ell\)。输入定义在运行前写入并记录 SHA 的 [protocol.json](protocol.json)，其准备阶段文件记录见 [prepared_sources.json](evidence/prepared_sources.json)。

| 冻结流 | 输入顺序 | 行数 / 标量调用数 | 实际终态 \((h,\ell,n)\) | 观测值范围，包含初态 |
|---|---|---:|---|---|
| all_positive | 65,536 行 \(x=M,y=M\) | 65,536 / 196,608 | \((64,0,65536)\) | \([0,2^{70}]\) |
| all_negative | 65,536 行 \(x=-M,y=M\) | 65,536 / 196,608 | \((-64,0,65536)\) | \([-2^{70},0]\) |
| positive_negative_positive | 16,384 行 \(+P\)，32,768 行 \(-P\)，16,384 行 \(+P\) | 65,536 / 196,608 | \((0,0,65536)\) | \([-2^{68},2^{68}]\) |

\(2^{70}=1180591620717411303424\)，\(2^{68}=295147905179352825856\)。第三条流在第 16,384 行为 \(+2^{68}\)，第 49,152 行为 \(-2^{68}\)，第 65,536 行回到零；全部中间状态均有记录，并逐行核验。上述值来自实际原生输出，随后与整数参考对照，并非仅根据预期终态判定通过。[结果证据](evidence/frozen_run/result.json)

全正流观察到 64 次正向低字回绕，全负流观察到 64 次负向低字回绕，分块流各有 32 次。这些计数根据相邻输入/输出低字计算，是外部可见的表示变化；它们不是对机器内部进位指令执行次数的探测。[逐行回放结果](evidence/frozen_run/independent_replay.json)

## 真正执行了什么

使用的 HIA 源码是前一阶段的 [accumulator.hia](../hia_q48_wide_accumulator_20261221/accumulator.hia)，SHA 为：

~~~text
b93079c3285d278be4d2d08e119c6f91f733f3c66602aa6b9fd80470b2873de2
~~~

本轮通过公开的 hia_read 从原始 emit 的精确 artifact 引用读取 ELF 字节，经 base64 原样解码、create-only 写入 [native/q48_accumulator.so](native/q48_accumulator.so)。读取和导入信息保存在 [native_import_receipt.json](evidence/native_import_receipt.json)、[native_write.raw.json](evidence/native_write.raw.json)。ELF 为 13,768 字节，运行前后 SHA 一致：

~~~text
0c9af046f22e18146e9fd144ce82810e3fc3863b913045ccc367a7652ce80b6e
~~~

运行主机实际为 Linux x86_64、LP64、glibc 2.39、Python 3.12.3。运行器检查 ELF64/小端/x86_64 标识、标量 ABI 宽度和 artifact SHA，然后通过 ctypes 调用真实导出函数。没有重新实现核心乘积、进位或边界验证来代替 HIA；Python 的大整数计算仅用于参考值和宿主表示解码。

~~~c
uint64_t q48_accumulate_word(
    int64_t hi, uint64_t lo,
    int32_t x, int32_t y,
    uint32_t n, uint8_t word
);
~~~

每一行固定旧输入元组 \((h,\ell,x,y,n)\)，分别调用 selector 0、1、2。三个返回值全部取得并通过整数对照后，才更新宿主的 \((h,\ell,n)\)。selector 1 返回高字的无符号位模式；宿主用 \(v\ge2^{63}\) 时减去 \(2^{64}\) 的规则恢复有符号高字。这是单标量 ABI 的三次纯函数封装，不是服务端的一次原子状态更新。[实际运行代码](run_streams.py)

此次新增执行身份是：

| 操作 | 真正的新执行身份 | 完成状态 |
|---|---|---|
| 原生三条完整流 | desktop job 1a299309e79-d253-42a4 | reused=false；exit 0；output_complete=true |
| 独立整数回放 | desktop job 1a299316ce7-d253-42ac | reused=false；exit 0；output_complete=true |
| 读取原生制品 | hia_read request r-94f18f610e2491dee0ca9f631603a3cebc2db92a8d755195867379a6c0144802 | completed；完整 base64，无下一页 |

对应原始工具记录见 [native_run_launch.raw.json](evidence/native_run_launch.raw.json)、[native_run_status.raw.json](evidence/native_run_status.raw.json)、[native_run_output.raw.json](evidence/native_run_output.raw.json) 和 [replay_launch.raw.json](evidence/replay_launch.raw.json)、[replay_status.raw.json](evidence/replay_status.raw.json)、[replay_output.raw.json](evidence/replay_output.raw.json)。

这是一次新的 host-native 执行，复用已生成的 ELF；**没有新建 hia_evaluate 请求**，没有把过去的 evaluator 缓存记录算作新运行，也没有取得新的 signed native lowering_refinement 回执。此前的 emit 记录中 native_execution_observed=false 只表示“发出制品”本身不执行制品；本轮 native_run 的实际执行证据单独保存。

## 全部观测的精确保存与独立回放

每一行保存旧输入及实际取得的三个返回字。记录格式为 little-endian、无填充的 struct 格式 <IqQiiQQQ，共 52 字节：

| 字段 | 宽度与符号 | 来源 |
|---|---|---|
| input_n | u32 | 同一旧输入元组 |
| input_hi | i64 | 同一旧输入元组 |
| input_lo | u64 | 同一旧输入元组 |
| input_x、input_y | 各 i32 | 冻结流输入 |
| returned_lo | u64 | selector 0 实际原生返回 |
| returned_hi_bits | u64 | selector 1 实际原生返回 |
| returned_next_n | u64 | selector 2 实际原生返回 |

三份 gzip 文件总计 1,561,493 字节；解压后总计 10,223,616 字节、196,608 条完整记录。每份压缩文件与解压记录流都有 SHA，见结果文件。原始大整数使用二进制字段保存，汇总 JSON 中超大整数使用十进制字符串；没有经过 JavaScript Number 的整数 round-trip。

| 轨迹文件 | 压缩字节数 | 压缩文件 SHA256 |
|---|---:|---|
| [all_positive.trace.bin.gz](evidence/frozen_run/all_positive.trace.bin.gz) | 497081 | 513743c0efc80f161c7363e257a038185b72232a81a7a88d3862c92827f0aba1 |
| [all_negative.trace.bin.gz](evidence/frozen_run/all_negative.trace.bin.gz) | 542912 | 21fc3a78e54597b81c312a775c6df4788df854735db4e8b6718c03faa9d5b1f2 |
| [positive_negative_positive.trace.bin.gz](evidence/frozen_run/positive_negative_positive.trace.bin.gz) | 521500 | 1a977c06f4e611284d80e7a47b94b52624f832d7cb4fa6ae37887df19b4f7998 |

[verify_traces.py](verify_traces.py) 不导入运行器；对于每个固定块中的第 \(j\) 行，用
\[
A_{\mathrm{before}}=C+jxy,\qquad
A_{\mathrm{after}}=C+(j+1)xy
\]
独立计算前缀值，其中 \(C\) 是此前完整块的精确总和。它检查每行旧状态与上一行原生输出连续、输入符合冻结计划、每个原生输出解码后与前缀公式相同、行数和边界正确、文件长度和 SHA 正确，并复核报告的终态、极值和回绕次数。回放本身不产生新的原生调用。它是独立参考实现，不是独立第三方认证。

三个完整流均只使用 \(x,y\) 的边界幅值，不能覆盖任意 Q24 输入组合或所有低字位模式；上一阶段的代表性单步与拒绝测试继续承担其原有范围。源码层的一般双字算术推导仍见 [wide README](../hia_q48_wide_accumulator_20261221/README.md)，不能把此次三条有限轨迹替代为全输入机器码证明。

## 复现

在 Linux x86_64 LP64 主机、本目录下，使用新输出目录执行；默认写入采用 create-only，已有证据不会被覆盖。运行器和回放器都拒绝 Python 优化模式，验证条件使用显式异常而非依赖 assert。

~~~sh
python3 run_streams.py --plan protocol.json \
  --library native/q48_accumulator.so --out evidence/new_run

python3 verify_traces.py --plan protocol.json \
  --result evidence/new_run/result.json \
  --output evidence/new_run/independent_replay.json
~~~

结果中的墙钟值包含 Python 检查与压缩轨迹写入，仅记录该次执行的持续时间。没有控制性能比较，不据此声称 HIA、权重编辑或训练获得速度优势。

## 冻结标识

| 文件 | SHA256 |
|---|---|
| protocol.json | f3e4d5c46fd1345f3ea6d7877d8a79fad44618dcce953e1d8542ade96a35299f |
| run_streams.py | d159cd77dc170044e119c1824f1cd5241a97fbe77163647c99bc8373efefd17a |
| verify_traces.py | 2188ec1cdff61318b50e1697ae771bcdd95ce3419de7ddb86f128e4ed76db7ec |
| evidence/frozen_run/result.json | f10bf592bbd48094fb9f110dabcc4b314c55a3be7b702f01979168c3d5eb8844 |

全部交付文件的 SHA 见 [MANIFEST.sha256](MANIFEST.sha256)。不把 h 工具的临时锁文件纳入交付。
