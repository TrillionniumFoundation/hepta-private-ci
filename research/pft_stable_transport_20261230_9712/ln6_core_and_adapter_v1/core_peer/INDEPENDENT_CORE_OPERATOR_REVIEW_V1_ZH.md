# 六对整数 LayerNorm 核：独立静态审阅 V1

## 结论

已全文静态阅读核心 248 行、合成资格 280 行、operator 238 行、cleanup 102 行、协议 58 行和 source freeze。**未发现六对数学、F32 精确解码、整数位界、主要运算账本或七个手算 oracle 的阻断错误。** 外部来源边界也明确：binding 是需调用者证明的合同，不是核心已经验证的全模型不变性。

operator 有一处可精确定位的失败计数缺口 R1：文件 read 已返回、close 随后失败时，已返回字节会漏计。建议在唯一资格前作最小修订并另冻身份；不改数学核、不扩大测试范围。本报告没有执行任何核心、测试、operator、模型、参数读取或旧 suite，也不把静态接受写成实际资格通过。

## 阅读身份

| 文件 | B / 行 | SHA256 |
|---|---:|---|
| integer_envelope.py | 10737 / 248 | 31be27167b4738643b9b95e26719f8a818eabaff20831a4b9020fde13c166110 |
| test_integer_envelope.py | 12334 / 280 | aea272d9beb68ba1ba0ca4f0403478a74a65ddc7fb4d3c3a77de0256714088e8 |
| qualify_integer_envelope.py | 11558 / 238 | a84db879df2f671367a6960a4fa1c18d028f45314bc3a0fce7b2096a14ca12be |
| wire_process_cleanup_v2.py | 5292 / 102 | 68fb08f90bb11ba305aaaa8fdbe5a97405c7e351a927f03cb706cb5b55dcf8c2 |
| QUALIFICATION_PROTOCOL_V1_ZH.md | 6307 / 58 | 3c3c478d89aef282f4fc3c008d7f1c488ed155b1767cff308d83fc2343452dc2 |
| SOURCE_FREEZE_V1.json | 893 / 28 | bff8878cc5682fe510b397ea28245ef4bf27c446cc4191cf65b3ecfa63b1ac4b |

原文件未修改。独立证明依据仍是已审设计稿 43c28411… 与几何稿 f747fec…，不是重新运行它们的任何程序。

## 1. F32 位值、六对与量纲

核心 137–150 行直接读取 4 B little-endian word。有限 F32 的实数值写成 I·2^-149；subnormal 的 I 是 signed mantissa，normal 的 I 是 signed `(2^23+mantissa) << (E−1)`。指数 255 在数值运算前拒绝；signed zero 的数学 I 都为 0，但输入 hash 仍区分原字节。此公式涵盖全部有限指数，不使用 F32 或 F64 减法。

224–228 行先计算三行 `candidate−parent` 的精确整数差；153–193 行再对 outside 概念行及三条编辑行作六个无序 pair。outside slot 与可编辑 token ID 0 标签分开；前提是所有 outside rows 真正未变，其共同 logit 增量才可用一条零行表示。

每对令 u 为精确差，g/b 为 gamma/beta 的整数编码，t=u·g。实现的

\[
A=\sum u_i b_i,\qquad C=128\sum t_i^2-(\sum t_i)^2
\]

对应 `beta·v` 与 `P Gamma v` 的正确次序。它不是 `Gamma P v`，也没有丢 beta 项。Cauchy 给 C≥0，核心另作显式检查。真实的每对包围量为 `(|A|+sqrt(C))/2^298`。

每对只调用一次 isqrt，并验证 `q²≤C<(q+1)²`。平方时上下根同为 q；否则采用 q 与 q+1。每对的整数宽度至多 1，分别取最大后仍有 `0≤U−L≤1`：所有 hi≤各自 lo+1≤max(lo)+1。由于 L/U 非负，平方保持方向，`U²/2^599` 是温度 1 下 `M²/8` 的上界。M 的下界不能变成 KL 下界。

这个量是理想 centered diagonal LayerNorm 与 exact softmax 的条件界，不证明任意模型前缀达到几何极值，不包含 native LayerNorm/head 舍入误差。返回的两个 false 范围标记与这一点一致。

## 2. 位界逐项核对

令 `F=(2^24−1)2^253<2^277`。全部有限输入编码的绝对值至多 F。

| 量 | 独立上界 | 源码 bits |
|---|---|---:|
| 单个 F32 编码 | <2^277 | 277 |
| 一行新−父差 | ≤2F<2^278 | 278 |
| 两行差之差 u | ≤4F<2^279 | 279 |
| u·g、u·b | <2^556 | 556 |
| t² | <2^1112 | 1112 |
| Σu·b、Σt | 绝对值<2^563 | 563 |
| Σt² | <2^1119 | 1119 |
| 128Σt²、(Σt)²、C | <2^1126 | 1126 |
| q=floor(sqrt C) | <2^563 | 563 |
| q+1 | ≤2^563 | 564 |
| (q+1)² | ≤2^1126 | 1127 |
| |A|+q 或上根 | <2^564 | 564 |
| 最终 U² | <2^1128 | 1128 |

这里 1127 位的 successor square 是必要的闭端点处理；不能把它误降为 1126 位。`int.bit_length()` 对负数返回其幅值位数，符合这些有符号整数界。所有差、乘、和均先用 Python 整数精确计算后检查已证明的幅值界，不存在 native 整数 wrap 假设。

## 3. 主要账本独立计数

四 buffer 总解码数为 `384+384+128+128=1024`。三行原始差贡献 384 次减法；六对各 128 维，逐维贡献一次减法、三次乘法、三次加法。

| 项目 | 独立分解 | 合计 |
|---|---|---:|
| decoded_values | 384+384+128+128 | 1024 |
| subtractions | 384+6·128+6 次 C 差 | 1158 |
| multiplications | 6·128·3+6·3 个 s²/q²/(q+1)²+U² | 2323 |
| additions | 6·128·3+6·3 个 successor/lo/hi | 2322 |
| scale_shifts | 每对一次乘 128 | 6 |
| isqrt_calls | 每对一次 | 6 |
| max_comparisons | 首对初始化，其余五对各上下两次 | 10 |
| pairs | C(4,2) | 6 |

核心成功时同时比较 attempted/completed 与此固定表。该表不包含 hash、JSON、bit_length、掩码、对象分配、分支、isqrt 内部步骤等；协议已明确不能当作所有 Python 指令或实际耗时。四 buffer 的 4096 B hash 也不能当来源文件总 I/O。

## 4. 合成控制的独立性与范围

七个数值返回例没有调用核心的 reduction、decode 或 isqrt 来生成期望答案。

- 全零与 signed-zero 给 A=C=M=0。
- beta-only 的行系数为 0、1、−2、3，beta 首项 2，最大差为 5，故 M=10；整数分子为 `10·2^298`。
- 非零常数 ug 的 centered 投影为零，检查减去均值平方不可漏。
- 一个最小 subnormal 坐标给 C=127，直接用 `11²≤127<12²`。
- 两个相反 subnormal 坐标给 C=256，精确根为 16。
- 最大 finite 例令行系数为 0、2、−2、0，gamma 交替 ±F，beta 均 F。每对 s=0，A=128·差系数·F²，C=A²；最大包围分子为 `1024F²`，最终平方确实需要 1128 位。这还检查先做 F32 减法的溢出错误不会被接受。

19 个 binding/长度/类型拒绝、4 个非有限拒绝和 1 个非空 trace 拒绝，加上 7 返回，共 31 API 入口、24 预期拒绝。非有限控制的已完成解码分别为 0/384/768/896，attempted 多 1，isqrt 仍 0；符合源码顺序。非空 trace 在修改前拒绝。

正例 binding 取用了核心的 SCOPE/常量来组装，因此测试本身不构成对所有合同常量的独立 oracle；本次逐字协议/源码静态核对补足这一范围。主要账本的测试也引用核心常量，但本报告已独立展开上表。七个有限数值例不是全域穷举，也不是实际参数验收。

## 5. binding 与外部来源

核心严格校验六键、版本、word format、scope 的逐类型字面值、四个 lineage SHA 字符串以及四输入的实际 SHA。bool 不能冒充维数/bytes。规范 binding JSON 的 SHA 是身份摘要，不是签名或外部来源验证。

四 buffer 无法证明它们来自所称 checkpoint，也不能证明未给出的全部 body/outside/bias 不变。核心 241–242 行明确 `scope_evidence_verified_by_core=false` 和 `native_population_KL_guarantee=false`；synthetic lineage 明确人工来源。未来 actual adapter 必须核定相应 evidence，而不能仅提供四个格式正确 hash 就宣称来源完成。

## 6. 单次 operator、终态与成本

operator 在核 source freeze 与五源 identity 后才加载固定 cleanup，再创建唯一 child。child 使用 `-I -B`，RLIMIT_CPU 10/12 秒、AS 256 MiB、FSIZE 524288 B、CORE 0、NOFILE 32，并选择一个可用 affinity CPU。合成测试在主循环前装禁止额外进程与 socket 的 audit hook；核心和启动 imports 是已审固定源码，不把这种 Python hook 当恶意宿主代码的沙箱。

30 秒 wall 从 child_once 的日志创建/启动前开始；wait4 后再次检查 deadline，因此晚观察终态仍拒绝。每日志门为 65536 B；最终读取也单独检查。CONTROLS 门为 262144 B。主循环最多 1600 poll，finally 使用原固定 cleanup 的最多 5 秒/1000 poll owned-child reap。终态未知时完整 CPU/RSS 为 null，已观察 reaped 用量另列；cleanup 成功不自动成为资格通过。

成功还需 10 组全通过、31/7/24 计数、exit0、完整终态/成本、无 wall/log 超限、source 前后一致且 errors 为空。child 的 wait4 CPU/RSS 包含解释器启动、导入、控制、结果写出和退出；它不能再与测试内部 self CPU 重复相加。child wall 包含本函数启动前准备及 bounded cleanup。父 CPU/wall 只从输出目录创建后计到 receipt 序列化/写入前，不是整个 operator 的最终退出成本。

Reader 的账本只统计它明确返回的 source/freeze/artifact 字节，不包含解释器隐式 imports、stat、输出写入或物理磁盘读取。固定五源共 46228 B；正常前后各一遍加 893 B freeze 为 93349 B，再加实际 controls/logs。不存在把这一数值写成全部进程 I/O 的依据。

### R1：read 已返回但 close 失败时漏计返回字节

`qualify_integer_envelope.py` 43–45 行的顺序为：进入 `with`，执行 `raw=handle.read(allowed)`，退出 `with`，然后累加 `self.bytes_read += len(raw)`。如果 read 已成功返回 3 B，而 context close 随后抛出 OSError，最后一行不会执行；实际返回字节是 3，账本却仍为 0。这个反例只描述源码控制流，本次没有执行故障注入。

最小修正是把该累加语句放入 `with` 内、紧接 read 返回后；`reads_completed` 保留在 close 和 cap 检查成功之后。这样 close 失败保留真实已返回字节，同时仍不把整个读取标为完成。原 V1 源应保留，另冻修订与一项聚焦故障控制。若不修，至少必须把相应失败 I/O 成本标为部分未知；目前协议的无条件返回字节记录表述不能照用。

此外，最终 receipt 的序列化/长度检查位于写出 try 之前；stdout fallback 针对写出失败，不是覆盖所有进程级失败或任意超大错误对象的万能保证。固定合成正常数据与有界既定错误范围下没有发现会必然触发此路径的来源。外层仍应保留真实进程 exit/stdout/stderr，不能因缺 receipt 就认定未执行。

## 审阅边界与下一步

数学核和有限手算控制在上述固定身份上接受；来源条件仍由未来 adapter 完成。R1 为 operator 失败账本修订项，已交 root；本审阅未改任何作者源。唯一资格是否准入由 root 决定，实际终态、限制、成本与结果需以后独立读取，当前全部执行计数为 0。
