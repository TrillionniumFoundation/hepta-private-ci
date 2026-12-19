# Decimal/CDF 与 row mass 唯一工程门

状态：前瞻冻结候选；没有 AST、import、数值执行、H调用、CI触发或训练。
本门只验证新 strict_intervals 与 partition_rows 的必要实现边界；
不重跑旧 exact-scalar 门，不运行16prompt/160row的主coarse计算。

## 1. 固定执行闭包

| 文件 | Git blob |
|---|---|
| strict_intervals.py | 44ce191bc6aa9abd3ad7816218f32cae67a0b1bc |
| partition_rows.py | c3e5c74bf0b0dd675aad08f984d28cd745a5e6c8 |
| STRICT_INTERVALS_PROOF_ZH.md | 22c9b232a7ae303bd400ba345ad2a69d873f90b5 |
| verify_strict_intervals.py | 6077922082e0dec9707ae0bc76c50302fd7cc620 |
| bounded_runner.py | 94e3a0f1bdc478b6aa5db10f2cf4a8efacb9f2ca |

前3件在 control/global_ndu_20261216/policy_only_training/bounded_class_partition/；
新门的verifier/runner/协议/bundle/bootstrap/RUN在其 primitive_verification/。
完整根是 experiments/multimodal_output_portfolio/。
机械source_bundle.json保存全部同一原始UTF8源码和身份，不引用任意sys.path文件。
Verifier先同次读取/hash，再compile这份raw；row只导入已注册的固定primitive。

## 2. 五组有限输入与成功谓词

| 组 | 固定工作量 | 条件 |
|---|---|---|
| exact_arithmetic | 4对区间×4则=16；8标量；1恶意caller context | 精确Fraction角点被包含；精度3/ROUND_UP/Inexact陷阱不影响结果 |
| transcendental_enclosures | exp4、ln3、sqrt4，共11 | 独立160位Decimal向外参照被80位外包包含 |
| normal_cdf_enclosures | 14正点、14对称负点、0、5非点区间，共34 | BBP包在Machin中；独立Mills连分式CDF包在source外包中 |
| positive_row_extrema | 4个小盒LP；1非cohort物理row | 全顶点极值等于向外LP输出；83CDF、4常值子函数组与跨barrier分箱有效 |
| domain_rejections | 16个固定非法输入 | 对应TypeError/ValueError/ArithmeticError，不能静默接受 |

标量包括1/3、-7/9、1e-9000和超过80位的精确小数；不把Python float当实数输入。
超越函数：exp{-80,-1,0,80}、ln{1/3,1,80}、sqrt{0,2,4,1/7}。

CDF正点与固定深度：
0.5→65536；0.999、1、1.001、3.999、4、4.001、7.999、8、8.001、
9.999、10各32768；10.001→1024；12→512。
总427520个ratio层（包括每点的初始深度层）；14次独立正点参照。
负点由该已算参照精确对称，不再重算连分式。
区间固定[-12,12]、[-1,1]、[1,4]、[4,8]、[3.999,4.001]。

BBP仅160项，尾界为64/(15*(8*160+1)*16^160)。
连分式根据正积分递推而非待测Taylor，初始r_N∈[0,N/x]，
反向用上下端点与分母的相反舍入；所有参照使用固定160位。
这些是真包络、不是“两个精度很接近”；仍依赖同一Decimal库正确舍入契约。
若预定深度不足或源外包未包含参照，保留失败，不加深/加精度/换点。

四个LP固定在verifier源码，参照枚举全部盒角及质量超平面顶点，
不重复待测按权重排序分配。唯一物理row为gap=1/2、encoded=(0,0)，
七个plus payoff权重全1；它不是训练输入、heldout或主16prompt网格。
常值子函数检查概率质量，不能用加权M值代替概率归一。

16拒绝覆盖float、bool、NaN、Infinity、非ASCII字符串、超大有理表示、
舍入前逆序、Decimal逆序、Interval端点、跨0除、log0、负sqrt、空交、
空row、负child和不可行mass。没有抽样或新增自适应case。

## 3. 资源与唯一身份

- host=mac，/usr/bin/python3恰3.9.6，-I -B，optimize=0。
- idempotency_key=ndu-bounded-partition-primitives-20261217-v1。
- task=/Users/qianqi/HeptaRuntimeTasks/ndu-bounded-partition-primitives-20261217-v1。
- parent whole-phase60秒，从监督器读源前到最终receipt/stdout之后。
- 一个串行stdlib child，RLIMIT_CPU=(45,46)，nice15，CORE=(0,0)。
- child wait4峰值RSS与parent发布点峰值RSS均观察拒绝阈值256MiB。
  普通Mac不声称硬RSS/cgroup/AS或affinity；不传LinuxCPUQuota/MemoryMax。
- 失败及leader退出后仍核原process group；必要SIGKILL并共享最多2秒失败清理。
  这2秒不延长成功期限，也不重新启动计算。
- 外层正常h_process_start timeout90秒，只覆盖stage/启动/失败收尾。
- 总保留task16MiB；stdin bundle及staged留存≤1MiB；
  单JSON≤2MiB、日志各≤1MiB；inventory/receipt/失败替换预留3×512KiB。
- 无Torch/NumPy、无安装、无模型、无外部网络、无显式RNG。
- 超预算、断线、unknown、源不一致、失败都只按原job/key取回，
  不换key、不自动重跑、不清目录伪装首跑。

实际Mac envelope要保留原 h_process_start/job/digest 和全部原始stdout/stderr；
bootstrap成功只说明stage，不说明工程结果。stage经create-only、bundle/hash、
逐源码身份核验后exec固定监督器。父60秒不包括bootstrap早期stage，
外90秒明确负责这部分，不把它说成60秒全请求硬期限。

## 4. 原件与判定

task保存 input_bundle.json、source_stage_receipt.json、全部staged源；
run_01保存 source_snapshot、stdout.txt、stderr.txt、artifact_manifest.json、receipt.json；
diagnostics保存started、verification和五组JSON。
每完成一组先落盘；失败保留已完成组与异常/traceback，未完成组不得补造。
包含检查失败的异常同时保存actual/reference两端，避免丢失未完成组的失败点。
输入、CF深度、LP盒与精确期望全部由已保存源码和组JSON决定。

成功必须同时有原process exit0、supervisor passed、child exit0/reaped、
原group消失、源before/after/snapshot一致、实际资源合格、固定5组计数完整，
以及最终发布/打印后仍未超60秒。任一单独passed或CI绿色不能替代全链。
外层杀死监督器或最终receipt缺失不构成已证明child清理。

本门不计算真实teacher成绩、不验证采样独立性、不改accepted、不声明模型提升。
通过后才可运行另一个固定coarse profile；后者240wall/180CPU只是另案，
其12208CDF/160row/2064term结果不能由本门代替。
