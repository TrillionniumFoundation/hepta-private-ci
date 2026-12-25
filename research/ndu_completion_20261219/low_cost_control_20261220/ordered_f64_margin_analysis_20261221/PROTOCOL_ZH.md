# 已保存 ordered F64 actor 的精确误差与 margin 分析协议

## 1. 状态、目标和固定材料

本候选目前只有源码、字节身份检查和 AST 语法检查；没有执行下面的分析、打开保存案例的数值数组、产生新的 actor 输出或预填 margin 通过数量。只有本源码连同 SOURCE_FREEZE 先发布、真实 Git 内容与 blob 回读成立，并由 root 另行授权后，才运行一次保存数据分析。这个运行不创建科学子进程。

原资格的固定发布版本为 `329c52d1ebef1f76b6e2a009d9407a3d2e99c7c3`，原 H 请求为 `1a29a3308ec-d253-58ca`。输入依据是已经保存的原件与原实际退出，而不是重新执行 native、旧 dyadic/RNE oracle 或浮点 actor。原实现入口可在 [固定资格源码](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/329c52d1ebef1f76b6e2a009d9407a3d2e99c7c3/research/ndu_completion_20261219/low_cost_control_20261220/ordered_f64_actor_qualification_20261221) 查阅。

`INPUT_BINDINGS.json` 固定完整 47 payload 加顶层 MANIFEST 的 48 项大小/SHA256，以及原 REQUEST、TOOL_START、TOOL_TERMINAL、TOOL_READ 四份退出/流记录。顶层清单 SHA 为 `965e483d3ee5611730a07ba9ff846cf8ece1203186f3b18fc9526b382427ed25`。三个 seed 为 1103、2207、3301；新分析不读取原 checkpoint 或其他样本，只使用原资格内保存的三个 2,328 B 参数文件和旧记录。

数学依据原样复用 `THEORY_ZH.md` 的 232 行证明，原文件 SHA256 为 `9801e7a75759059504ac8c8f65a103e0be9994947573cf4f1e9982aef6c286fb`。本分析既不扩充该证明的浮点假设，也不把它改写为真实生成器或 critic 的梯度保证。

## 2. 固定选取规则与完整来源门

先验证原 47 payload 的完整文件集合和全部字节身份，再核顶层、build、build/inner、worker、worker/inner 五份清单。build 与 worker 都必须有真实 Popen.wait 返回 0、保存的 waitid 正常终态、未 reap leader 的组所有权顺序、最终 ECHILD、空 observed、日志关闭和源身份前后相等。顶层 collector 必须同时绑定两阶段。原 H 必须是同一 job、succeeded/exit 0、complete/durable/confirmed、未 timeout/cancel，且 stdout 74 B/stderr 0 B 的 EOF、seen/stored 和完整流字节一致。REQUEST 中的原 publication 和两个 freeze SHA 必须相同。原工具私有回执不复制进公开结果。

保存记录须完整解压到 gzip EOF/CRC；固定 1,064 行必须对应 532 组 before/returned，另有 532 个 closure。每组按 ordinal、name、scope 连接；所有 accessible bytes、仅允许的 output 写入、拒绝不写、完整 fenv 保存/恢复、mmap 关闭计数均重新从保存记录核对。这是保存字节核验，不调用 C、FFI 或旧算术函数。

固定 300 份 comparisons 中，只依据 `legacy_f64_logits_available is True` 选择，且应恰好得到 60 案。任何 margin、winner、误差大小或动作差异均不能改变选择。该 60 案与实际原顺序全部保存；不从其他 240 案构造新的 F64 参照。

被选案须是原 retained_route 或 retained_remaining、成功状态 0、原 nearest_clear、RNE 且 DAZ/FTZ 关闭，完整 fenv 未变且已恢复。保存的 inputs 必须与对应 owned-before 角色的 offset/span 中 768 B features 和 2,328 B 参数相同，参数须与 seed 文件逐字相同。实际返回 out 32 B、旧 reference.output 和 comparison.ordered_output_hex 三者一致。579 个保存中间词必须有限，其最后三个词就是返回 logits；这里仅读取这些词，不重新进行顺序 RNE。

旧 route 记录中的 prescribed action 不能充当原 actor 动作：读取 `qualification_route_override.original_action`；fallback 则读取原 decision.action。完整 legal 菜单、旧 logits/probabilities 原始 F64 位型和原费用字段均保持来源绑定。额外的真实浮点 softmax 动作只是保存记录比较对象。

## 3. 精确计算与判据

所有 F64 位型由符号、指数、尾数直接解成 `Fraction`。支持 normal、subnormal 与 ±0；数值上两种零相等，但原字节保留。拒绝 NaN/Inf。不能先经 float、NumPy、`ldexp` 或宿主浮点计算再转 Fraction；特别是 η=2⁻¹⁰⁷⁵ 永远是有理数，不经过 F64。

设 96×3 参数按 row-major 存储：Wᵢⱼ offset=24i+8j，三个 bias 位于 2304+8j。对每个 legal j 计算精确实数 zⱼ=ΣᵢxᵢWᵢⱼ+bⱼ、Sⱼ=Σᵢ|xᵢWᵢⱼ|+|bⱼ|。固定 u=2⁻⁵³、η=2⁻¹⁰⁷⁵、γ₉₈=98u/(1−98u)，使用

\[
E_j=\gamma_{98}S_j+\frac{193\eta}{1-98u}.
\]

保存的 native qⱼ 解成精确有理数，记录 dⱼ=qⱼ−zⱼ 与 |dⱼ|≤Eⱼ。native action a 必须是同 legal 菜单上 q 的首 argmax。对每个其他 legal j 完整保留 qₐ−qⱼ、Eₐ+Eⱼ、严格大于和等于两种标志。所有严格不等式成立才能使用该有限输入的 exact-real 唯一 winner 保持结论；没有成立的案标为 inconclusive，并仍保存精确 winner 集及 ties。只有一个 legal action 时该条件为空真，单列 singleton_menu，不能计作非平凡 margin 成功。

严格 margin 不要求在数据上成立，不设置必须成功的数量。数学界或其已证明推论出现反例时，先把完整该案 CASES 行刷盘，再使分析失败；保留 pending、已完成行和 FIRST_FAILURE，不改变界、常数、输入或重试。普通 margin 不充分、等号、ties、与旧动作不同均不是删除案或失败运行的理由。

仅对温度 1、同菜单的理想实数 softmax(z) 与 softmax(q)，记录 R=max(d)−min(d)，纯 Fraction 上界 min(1,R/4)。另保存 min(1,maxᵢ≠ⱼ(Eᵢ+Eⱼ)/4) 与 min(1,Emax/2)，singleton 的 pair envelope 为 0。没有计算 exp/tanh，没有计算或冒充真实浮点 softmax 的 TV；这三列也不是 greedy Dirac 动作轨迹的 TV。

即使 affine 结果精确且严格 margin 成立，浮点 softmax 也可能增加平局：合法两动作 logits=(0,2⁻⁵⁴)，减最大值后两个正确舍入 binary64 exp 都可为 1，归一化后为 (1/2,1/2)，首 argmax 与精确 logits 的唯一 argmax 不同。该解析反例已在复用证明中保留，本运行不生成该新 fixture。实际旧 temperature、clip、exp、除法实现均不受本 affine margin 自动覆盖。

60 个保存输入的最大界只能描述这 60 个输入。轨迹 TV≤1−Πₖ(1−εₖ) 还要求所有可达公共 history 的统一条件界及相同转移核；这里不建立这些条件。效用 span×TV 比较须保持同一被积效用；不同运行费用另计。本分析不改变任何训练目标、预算菜单或部署选择。

## 4. 启动、身份、边界和真实退出

只用 `RUNTIME_BINDINGS.json` 中固定 CPython 3.12.16 可执行文件及声明的 67 个 stdlib 文件身份。声明范围不是完整 OS/动态共享库闭包。命令必须使用实际 `-I -S -B`、optimize=0，并在 Python 启动前传入从未存在过的独立绝对 `-X pycache_prefix`。源码入口首尾都检查该路径不存在。不能只在导入后才改 sys.dont_write_bytecode。

source 目录的文件集合严格等于八科学源加 SOURCE_FREEZE.json，拒绝 symlink、其他模块及 cache。先验证 freeze、全部源、runtime、实际 publication receipt，之后才导入同目录的三个 helper；不导入任何旧科学模块、NumPy、Torch、ctypes 或采样器。

```text
<fixed-python> -I -S -B -X pycache_prefix=<fresh-absent-cache> <source>/analyze.py
  --raw <closed-original-raw> --execution <original-H-receipts>
  --output <new-owned-output> --cache-prefix <fresh-absent-cache>
  --freeze-sha256 <actual-new-freeze-SHA> --publication <actual-new-commit>
  --publication-receipt <actual-root-receipt> --publication-receipt-sha256 <actual-receipt-SHA>
```

新 publication receipt 在真实发布后由 root 产生，schema=`hepta.ordered-f64-margin.publication.v1`。必须含 publication、source_freeze_sha256、actual_remote_head、actual_ls_remote_exit_code=0，以及 readback_checks 九项（八源和 freeze），每项有 name、bytes、sha256、content_equal=true、git_blob_equal=true。所有字段由实际发布/读取证据填写，不能预生成成功收据。原 329c52…资格的发布身份与这次新分析发布身份分开。

新输出必须不存在，与所有输入、source、receipt、cache 不重叠。启动时输出卷至少空闲 16 MiB。每条保存 JSONL 最多 1 MiB，每个解压流最多 128 MiB；科学 main 内部固定 120 s deadline，外层 root 另用有限硬超时及实际 Popen/H 退出收据。main 计时不含进程启动和顶层 import，不能称推理 latency。

所有来源及声明 runtime 在分析前后再核字节身份；先前输入校验失败也尝试记录末次身份，不能据内部 passed 字段代替实际 OS 退出。解析、身份或 I/O 失败都保留已有输出并退出非零，不自动重试。开头尚未建立输出的 bootstrap 失败由真实外层 stderr/exit 留存。

## 5. 完整输出

成功时保留 START.json、60 行 CASES.jsonl、60 行 CASES.csv、SUMMARY.json、RESULT.json 和排除自身的完整 MANIFEST.json；失败时保留 partial、FIRST_FAILURE 和能取得的所有身份，不声称完成 60 案。CASE 行逐条 write/flush/fsync；有数学反例的行也先保存。CSV 科学值仍为精确分数字符串；唯一额外显示列用纯整数向零截取八位有效数字，完全不用于判据。

每案保留 source row/ordinal/name/seed、完整 features 与 output 位型、参数文件身份、legal 菜单、每列 z/S/q/d/E、strict/equality、exact ties、旧 saved logit winner/rounded-softmax action 以及所有差异。SUMMARY 给全体、三个 seed 和各保存组，不筛除负结果；singleton、非平凡 strict margin、inconclusive、ties 分开计数。

所有计数均由未来唯一实际运行产生。数值分析的新 native/model/actor/RNG/optimizer 调用固定为 0；新模型或硬件性能结论、实际 softmax 全域等价、全局最优和 critic 梯度闭合均不在本协议范围内。
