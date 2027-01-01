# R9/R10 已保存实际结果的独立字节与 Fraction 重核

## 结论与范围

固定审计截止为 `e5f6da5ac7034e53327618f78b5b4ba0e2cc4abf`，两次原始算术执行的源码提交为 `b508b6d24e9c84212f4b894fddcac2b29e5eed1b`。它们已有真实成功回执，不能继续记为 source-only。

独立脚本 [recheck_saved_r9_r10.py](recheck_saved_r9_r10.py) 实际执行成功：**282 项检查通过，退出码 0**。完整结果见 [R9_R10_SAVED_RESULT_RECHECK_V2.json](R9_R10_SAVED_RESULT_RECHECK_V2.json)。只使用 Python 标准库、整数和 Fraction，没有导入原 compiler/helper/solver，也没有新科学模型或 provider 作业。重核窗口约 0.0407 秒，只是本检查器写出结果前的时间。

本次重新打开的是八份固定源码/结果/回执文件。字段字节取自原 RESULTS 的 hex，再独立核对一次转换、SHA256 和原回执 manifest；没有在本次重核中重新打开四个原始 .bin 文件或原配置文件。R8 的原始 ZIP/实际字段和完整计算日志另有先前独立归档审查。本报告不把本次结果扩大为独立 ODE 重证明、原解析 Lipschitz 定理重证明或已接入实际 runtime。

## 1. 固定来源与执行身份

八份输入的字节数、SHA256 和 Git blob 均重新计算，并与脚本 PINS 一致；检查前后的八份文件也逐字节一致。核对内容包括：

- R9 编译器真实字节与结果中的 before/after SHA。
- R10 编译器、其 R9 helper 真实字节及各自 before/after SHA。
- 固定 R8 RESULTS 的真实 SHA 与 R9/R10 的前后输入 SHA。
- 原 R8 记录的十二项源身份 before/after，以及 rate_core、qualify、FIELD 的固定身份。
- 两份 wrapper receipt 到对应 result 的 UUID 和真实文件 SHA；wrapper UUID 与 result UUID 是不同层次，不能误要求它们相同。
- 原 runner 的 4,466 字节与 SHA256 `c1a016e585e0a6d2bdd56c398f3dfda770d722ee290b8d58aa29245c35db22d7`。
- 原 receipt 的单次尝试、退出码、accepted、资源约定、零新增模型调用和未 adoption 记录。

| 项目 | Wrapper execution ID | Result execution ID |
| --- | --- | --- |
| R9 | `a2c0b9be-53e8-4945-91ec-e3baa2a0d40b` | `c67ec576-6107-41c0-b209-03827b407f4e` |
| R10 | `da743902-7eea-4cd5-bd46-cb392a3e81d1` | `6f37ed61-5609-4d68-8c80-bdfc545e01a2` |

两份原回执的 provider 均为 `local_saved_data_arithmetic`。本审查不据此补称某一云 provider 或物理机器身份。未提供的 START/STDOUT/SUMMARY/配置文件仅保留其原回执身份，没有冒称逐文件打开核验。

## 2. 两种格式分别绑定各自的真实 R8 查询

F64 绑定唯一且位于最后一项的 accepted-for-F64 root query；F32 绑定原实际写入 F32 值之后的独立 query。两者分别核对实际 c 字节、SHA、精确有理数、重置距离 \(a=17/20\)、正 mean 区间、rate 区间及其倒数关系：

\[
\nu\in\left[\frac1{h+\mu_+},\frac1{h+\mu_-}\right],
\qquad h=\frac15.
\]

F64 的 \(c=-1944656781398585/4503599627370496\)；F32 的 \(c=-7244411/16777216\)。没有把 F64 的 mean/rate 包围错误复用于 F32。原 R8 的两项目标误差和原门也重新核对。

新检查器用独立整数/Fraction 编码器计算 IEEE nearest-even，不调用原 compiler 的转换函数。它同时核对原程序实际使用的“有理数→binary64 carrier→最终格式”字节，并确认本次这些具体字段与直接舍入到最终格式相同。后一个检查只覆盖这些实际输入，不能泛化为所有 F32 转换不存在 double rounding。

## 3. R9：实际权重、四个盒顶点与固定点残差

冻结参数为

\[
a=\frac{17}{20},\quad h=\frac15,\quad M=\frac{201}{1000},
\quad U=[1/4,7/10],\quad r^*=(1/2,1/2).
\]

从这些参数独立得到

\[
R=\left[\frac{245}{4299},\frac{265}{303}\right]^2,\qquad
L=\frac{4322271250000}{53060661801}.
\]

先核对实际输出的六个字段：两个 bias、四个 \(W\) 元素，F64 共 48 字节、F32 共 24 字节。随后对每一行枚举 \(R\) 的全部四个顶点，以实际解码权重计算 drive；最小/最大值与原区间逐项相等，且均落在冻结 \(U\) 中。

对实际字段重新计算

\[
q=\max_i L\sum_j|W_{ij}|<1,
\]

\[
\epsilon_i=e_{\rm R8}+L\left|
\theta_i+\sum_jW_{ij}r_j^*-u_{\rm R8}\right|,
\qquad
E=\frac{\max_i\epsilon_i}{1-q}.
\]

这里的 \(\epsilon_i\) 是指定目标的静态残差上界，不是将带噪异步轨迹的初始误差设为零。已核对逐行 drive、舍入偏差、行增益、残差、最大值、\(E\)、与 \(R\) 相交后的固定点区间，以及原来冻结的两个门。

| 格式 | 实际 \(q\)（展示近似） | 分量误差上界（展示近似） | 原冻结门 | 结果 |
| --- | ---: | ---: | ---: | --- |
| F64 | 0.16291810555286143 | \(1.0588202922674626\times10^{-12}\) | \(10^{-8}\) | 通过 |
| F32 | 0.1629181132910562 | \(1.2604282711718554\times10^{-6}\) | \(10^{-5}\) | 通过 |

判定全部使用精确有理数，上表小数不参与 gate。该结果支持一个已写入字段的两单元静态收缩构造，前提是原 R8 包围及对应解析映射/Lipschitz 条件成立。没有新增网络 forward iteration、耦合随机轨迹、异步运行实测或实际 Agentd 学习循环。

## 4. R10：保留原 c，使用实际时钟字段和固定物理 h

目标 rate 是 \(2/5\)，物理 \(h=1/5\) 保持不变，因此目标非 refractory mean 为 \(23/10\)。从各格式自己的原 mean 区间一次构造

\[
s_{\rm proposal}=
\frac{23/10}{(\mu_-+\mu_+)/2}.
\]

核对实际字段包的首段 c 字节与对应 R8 原 c **完全一致**，以及实际解码的 s 位于冻结正盒 \([1,3/2]\)。实际 s 为：

- F64：\(1438649880965575/1125899906842624\)；
- F32：\(10718777/8388608\)。

按实际 s 重新计算

\[
\mu_{\rm phys}\in[s\mu_-,s\mu_+],\quad
\nu_{\rm phys}\in
\left[\frac1{h+s\mu_+},\frac1{h+s\mu_-}\right].
\]

这里不能用 \(\nu_{\rm original}/s\) 代替，因为物理 h 没有随 s 缩放。分母严格为正、端点顺序、实际目标误差、clock 转换误差、\(c/s\)、\((8/25)/s\) 和冻结门均精确匹配原记录。

| 格式 | 实际 s（展示近似） | 目标误差上界（展示近似） | 原冻结门 | 结果 |
| --- | ---: | ---: | ---: | --- |
| F64 | 1.2777777777777777 | \(7.230349710111292\times10^{-13}\) | \(10^{-9}\) | 通过 |
| F32 | 1.2777777910232544 | \(5.826095692439628\times10^{-9}\) | \(10^{-7}\) | 通过 |

这是在已保存 mean 包围上完成的一次字段编辑及精确区间传播。它没有新 ODE 求解、optimizer、随机路径或 forward network 执行；也不自动证明有时变耦合、重置误差、离散仿真误差时仍成立。

## 5. 计时、资源与新增成本的准确口径

已直接审读原 run_saved.py，并用 AST/源码位置检查其计时结构：

- wrapper timer 在 imports、配置读取和 receipt 目录创建之后启动；
- timer 在最终 manifest 遍历及 EXECUTION_RECEIPT 写出之前结束；
- compiler 自己的计时也在最终结果/summary 序列化之前结束；
- RUSAGE_SELF 只有一次采样，是进程累计 CPU 与峰值 RSS，不是该 wrapper 计时窗口的差值。

| 原执行 | Compiler 部分窗口 | Wrapper 部分窗口 | 累计 user CPU | 累计 system CPU | 峰值 RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| R9 | 0.089397820 s | 0.252706039 s | 0.322157 s | 0.176059 s | 14,680,064 B |
| R10 | 0.023611217 s | 0.071088804 s | 0.118951 s | 0.048439 s | 14,942,208 B |

因此不能将 0.2527/0.07109 秒称为完整端到端时间，不能将累计 CPU 与该窗口直接相除解释为并发度，也不能据此声称耦合神经系统吞吐或训练加速。原资源记录是单进程、单 logical CPU affinity、256 MiB AS 上限、CPU soft/hard 20/25 秒、16 MiB 文件上限；本次没有重新测量原操作系统资源。

新增成本是保存数据上的字段构造、字节写回和有限精确算术验证。它复用了原 R8 求解成本；“新增 ODE=0”不代表产生原 R8 基础包围没有成本。

## 6. 可复核方式与本检查器记录

准备一个证据根目录，按脚本 PINS 的八个相对路径放置原已发布文件；其中 R8_RESULTS.json 是固定 R8 RESULTS 的本地别名。脚本会先拒绝任何长度、SHA256 或 Git blob 不符的输入，再执行算术检查。

~~~bash
python3 recheck_saved_r9_r10.py \
  --source-root /absolute/path/to/frozen/evidence \
  --output /absolute/path/to/new_audit_result.json
~~~

原输入只读，输出必须是不存在的新文件。本报告对应最终检查器 SHA256：

`57b6ca556af3df43cb4b8dce5488d5c61330619c8a90913fd92eaaff3231dc0e`

最终结果为 45,229 字节，SHA256：

`13734eb1126ee304a25d440d66fdee84284a71fb09d6fa1db6e1c8a8f3791359`

本地首版检查器的 CORE_SHA 常量发生转录遗漏，59 字符的常量在第 41 项身份检查拒绝，尚未进入 R9/R10 字段核验。其源码与失败 JSON 已保留；失败 JSON SHA256 为 `4d7795acbf5f62bfcee5ef1c30fee6a3a84a382a4dbcc01952fdf4c1d344c81e`。仅将该常量恢复为原 R8 已公开的完整 64 字符身份后，使用新输出文件执行得到上述 282 项通过。没有改动原科学输入、任何原门槛或原执行回执。
