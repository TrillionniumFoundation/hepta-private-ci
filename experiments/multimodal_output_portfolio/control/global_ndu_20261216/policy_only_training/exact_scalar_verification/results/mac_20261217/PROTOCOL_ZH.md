# 严格标量模块：唯一 Mac 标准库工程验证协议

状态：前瞻源码候选。尚未 AST、import、执行验证、调用 H、分配云资源或启动训练。原 teacher 训练、原结果读取器和 accepted 字段均不改变。

## 1. 固定目标与来源

目标是验证固定模块的有理 exp/log/sqrt 包络实现、16×64 配对顺序和拒绝边界。输入全部由本协议的有限合成公式决定，没有实际训练回报、数据集、模型、sampler 或 RNG。

- 主模块 executed_scalar_reference.py：Git blob d797abc1679362e844f1251bda79dde2a30891e3，8100 B，SHA256 6259ce48c7b36f171a436a404eb5ad58c3ac950e7636f9774b8771df3b2def0f。
- 辅助模块 static_baseline_auxiliary.py：d48744c03790f44fc60de40bf40ae367abf7b8a9，4065 B，SHA256 3786d4621160051ad2d4deceae342002d251aba07e1352ee0410aff178eb4ed4。
- 数学说明 EXECUTED_SCALAR_REFERENCE_ZH.md：c2b79935dafff4d4651ad912f0425dada1b56973，12657 B，SHA256 eaa1d02686db7121365bf61843e3bd78f283ae9d7deef193bb55ebf04d06908f。
- 验证器 verify_exact_scalar.py：3b572395ad26f39e2d7c993fff28844a117052cf。
- 监督器 bounded_runner.py：789fb380b4f4e74d97034d054c45b05a0154e9f0。

原三文件位于 experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/posthoc_review/。新门位于 experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/exact_scalar_verification/。stage/snapshot 均复制原始字节；module和auxiliary经同次读取的 hash 核验后 compile，不从不受控 sys.path 导入它们。

## 2. 固定工作量

| 组 | 预声明输入/计数 | 关键检查 |
|---|---|---|
| decimal_enclosures | 10个exp、6个log、9个sqrt，各用110及170位，共50行 | 向外Decimal参照被有理包络包含；格点平方根另验精确平方不等式 |
| full_fixed_cohort | 唯一candidate1024、incumbent1024、static16；主模块完整调用一次 | 2048个实际baseline访问索引、2个均值和半径、8个边界pair；同结果的2项辅助算术 |
| comparison_signs | 正、零均值、负三个精确interval输入 | 下界分别3/8、-1/8、-5/8；严格正性和accepted=false |
| f64_words | 6词：+0、-0、最小正subnormal、最小正normal、原lower、1 | 独立IEEE754整数位分解、准入快照、hex分数编码 |
| domain_rejections | 36个固定非法输入 | 错profile词/类型/长度、非有限、越界、非Fraction算术域与逆序interval |

exp输入是 -1、-7/10、-1/2、-1/64、0、1/64、1/2、7/10、1，以及 -(7/10)×原lower的精确F64值。log包含 t=1/9、1/3、1/2、3/4、15/16 的 log((1+t)/(1-t)) 与 log40。sqrt输入为 0、1、4、1/4、1/9、2、3/7、2^-200、(1-2^-80)^2。

subnormal组只验证字的准入和精确编码，不对极小x执行超高精度exp。固定110/170位不是覆盖所有合法subnormal的exp数值研究；不据有限case宣称全域实验验证。

完整cohort按p=0..15、r=0..63，i=64p+r：

- candidate[i]=(16+((p+r) mod17))/64。
- incumbent[i]=((2p+3r) mod13)/64。
- static[p]=(p-8)/64。
- 固定覆盖四个词：candidate[0]=1.0、candidate[63]=-0.0、incumbent[1023]=原lower、static[15]=1.0。

除明确profile词外均为可精确表示的二进制有理数。全部2064个实际输入hex在调用前保存；这些是工程输入，不能称独立采样、heldout或真实训练成绩。

## 3. 独立参照与配对观测

Fraction到Decimal的转换分别在ROUND_FLOOR/ROUND_CEILING中计算。Decimal的exp/ln/sqrt使用ROUND_HALF_EVEN结果，并分别向next_minus/next_plus扩一个可表示邻点；随后转成精确Fraction做包含关系，不以两个精度结果“很接近”代替区间条件。exp(0)、sqrt(0)按精确值处理；subject平方根上下端相同的case用精确平方恒等式和Decimal夹住该格点。

Python 3.9官方Decimal文档说明其舍入和相邻数API：[decimal文档](https://docs.python.org/3.9/library/decimal.html)。实际门必须记录系统Python3.9.6、decimal版本和libmpdec版本；本工程参照依赖该标准库契约，不声称独立证明libmpdec实现。数学全域保证来自已冻结证明，有限case只检验实现与独立参照的一致性。

完整cohort的独立utility来自Decimal内建超越函数，不复制主模块的32阶Taylor或atanh32项实现。均值与半径的后续组合用精确Fraction。临界均值下界、半径上界及相减符号逐项核验。

为发现仅总和不能发现的配对置换，唯一完整调用临时用透明只读索引记录sequence包装原_comparison的baseline。原函数仍执行全部运算；incumbent必须访问0..1023，static必须按p重复64次。记录完整2048索引及0/63/64/1023边界pair，随后恢复原函数。包装器不改变输入值、权重或运算公式。

辅助模块仅消费这次已返回的结果：incumbent原半径不变，static半径精确除2；两者再减1/(10·2^52)做eta-word目标转移。核调用前后原报告字节摘要相同。没有第二cohort、第二次主模块执行或新增概率保证；所有accepted仍false。

## 4. Mac 资源合同

| 项 | 固定约束与真实含义 |
|---|---|
| 平台/解释器 | darwin，/usr/bin/python3，版本恰3.9.6；-I，optimize=0 |
| 计算 | 一个串行标准库child；不导入Torch/NumPy，不安装依赖，不请求GPU/网络 |
| CPU | child RLIMIT_CPU soft45s/hard46s；实际started.json读回 |
| 优先级/core | nice15、RLIMIT_CORE=0；实际读回 |
| 父期限 | 60s，从监督器首个计时点（源读取之前）贯穿child、cleanup、hash/inventory、receipt和最终stdout；晚到不得成功 |
| 清理 | 失败或leader退出后仍核原process group；必要SIGKILL，单次共享2s仅用于失败清理，不重新启动原计算 |
| 内存 | child wait4完整峰值RSS和parent观察峰值分别不得超过256MiB；Darwin ru_maxrss单位字节。这是观察拒绝阈值，没有硬AS/cgroup保障，也没有CPU affinity保障 |
| 输出 | 整个新task保留文件总16MiB；stage输入及源≤1MiB；child单JSON≤2MiB、合计≤11MiB；stdout/stderr各≤1MiB |

16MiB计入stage文件，run_01在写最终inventory/receipt前预留3×512KiB，覆盖两份最终JSON及一次failure-only原子替换临时文件。超出容量、版本、资源、源身份、数值或最终期限均是失败，不自动扩大预算或重新运行。

普通Mac不支持Linux systemd MemoryMax/CPUQuota，本请求不传这两字段。监督器不会把256MiB误当RLIMIT_AS。parent自身RSS是在指定发布点观测；child的完整峰值由原PID的wait4收取。若外层超时杀死监督器、缺少receipt或无法证明原group消失，只能记未闭合，不以外层进程退出替代child清理证明。

## 5. 唯一执行身份与stage

- 新idempotency_key：ndu-teacher-exact-scalar-verify-20261217-v1。
- 独立task目录：/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-exact-scalar-verify-20261217-v1。
- 冻结stdin bundle≤1MiB；薄bootstrap核整个bundle SHA，再create-only建立task/staged，核每个文件SHA/bytes/Git blob，保存原stdin及stage receipt后exec固定监督器。
- 外层正常h_process_start仅在root审阅发布后调用一次：host=mac，executable=/usr/bin/python3，args=[-I,-c,冻结bootstrap]，cwd=/Users/qianqi/HeptaRuntimeTasks，nice=15，timeout_seconds=90。
- 90s只包住stage/解释器启动及失败收尾，不把门内60s延长为成功期限；原请求断线或unknown时只按原job/key对账，不换key、不重放、不手动删目录重跑。

精确内部argv由冻结bundle给出：/usr/bin/python3 -I <task>/staged/bounded_runner.py --source-dir <task>/staged --output <task>/run_01 --runner-sha256 <固定runnerSHA>。

## 6. 必须保留的原件与成功条件

保留input_bundle.json、source_stage_receipt.json、全部staged原始源码、run_01/source_snapshot、stdout.txt、stderr.txt、artifact_manifest.json、receipt.json。diagnostics保存started、verification、synthetic_input_words、arithmetic、module_result、paired_reference、auxiliary_result共7份JSON。没有逐pair庞大有理数列表；8个边界pair和全部索引是必要诊断。

成功同时要求：原外层process exit0、supervisor receipt passed、child exit0且已reap、原group消失、源before/after/snapshot一致、5组固定计数及2个辅助比较通过、资源/输出/最终期限通过。只看到模块arithmetic_complete或任意一份passed不构成全部成功。

失败保留已有原件、实际异常和退出码；源或阶段创建失败可能没有child verification，由outer原job的stdout/stderr说明。无任何失败可静默改成通过、补造缺失结果或引发自动二次执行。

本协议截至候选交付仅有源码/静态审查。实际数据独立性、totalized payoff、连续law误差和模型质量依然未被本门证明；原训练和统计接受状态保持原样。
