# Native88 V5 已保存结果的独立诊断与下一实验差异

状态：只读源码和已保存 JSON/JSONL；0 模型、0 NPZ 数值解码、0 新候选构造/舍入、0 新科学执行。V5 原源、原负结果和原 job 均未改变。

## 1. 结论

V5 的过程完成与科学门失败同时成立。它完成88/88原生调用、1136提交positions，路由和父状态恢复正确；单位margin与跨历史环境的逐位门没有全部通过。下一包通过一次新的同进程父锚点构造和配对测量区分两种问题，旧失败继续作为独立证据。

不能把旧aggregate的 strict_1_over_5000_passes=0 解释为64个已计算最大差都超1/5000。源里的outside不等分支直接返回失败，并把max_abs_difference_exact置null。全部64记录均走该分支，本次metadata核对确认64个null。旧约束没有变宽，新包会完整计算全部50304坐标差再独立报告门。

## 2. 逐件已读范围与实际身份

已全文读V5的16科学文件（15 bound源和SOURCE_FREEZE），以及完整474359B主结果、72188B前向事件、165131B路由事件、303937B gate trace、44090B loader schema、324B process limits和27571B外层receipt。NPZ仅使用原结果中的身份字段；没有读取数组数值或重新推导margin。

| 原件 | 字节 | SHA256 |
|---|---:|---|
| GATED_NATIVE_RESULTS.json |474359|1848f9c93a0e04a302d772991750af155ea000dea6ac952dcc92526753284cfa|
| FORWARD_EVENTS.jsonl |72188|47c7b368fde1e377543afbf81b8df6706628a91a90a0d5d39e27aa3fd1638c43|
| ROUTE_EVENTS.jsonl |165131|d0d07146e90fb3226e965724b96e149486fe646e75ebb3d76bf30f075d445dad|
| GATE_TRACE.json |303937|0f7be5d52503ef6c4aedfde1dbf96cd84dae3e94f5c2b33d42c17aa91240d432|
| LOAD_SCHEMA.private.json |44090|f186fffdbfa5167ea90ef934e4a21de301f8a02ddf526db6b4390576ee9d33f1|
| PROCESS_LIMITS.json |324|8460abbeeaf90002b6a02db9095ecb8034c78a3d68aa231f679855b30fae5a16|
| OUTER_RECEIPT.json |27571|c534b9ddf04eae9d5de89a84e4c35524e41e708064e038cfc3f44005f7f1fa7f|

覆盖范围为上述固定字节，并非对整CI、全部硬件图或历史所有运行的重新认证。Root另有492项数组/保存记录审阅；本报告不把Root工作算成我重新执行的数值检查。

## 3. 元数据事实与不能推出的结论

- teacher 12中9个实际margin≥1；1、8、10号的精确margin分别131069/131072、523615/524288、1048341/1048576。
- 4条实际递归生成的tokens/EOS均正确，但包含每步单位margin的free门失败。不能用“序列正确”替代“margin≥1”。
- 12teacher与12free的对应hidden/logits payload SHA在V5内相同。这排除了把本次重复同prefix的三项margin失败解释成仅teacher/free随机差异。
- 64保护全部route=parent，64 argmax不变；历史hidden和outside逐位不等，完整父logitsidentity也不等。严格数值max尚未算出。
- 原近似full-KL均为有限小值：mean约1.1705005590431543e-8，max约7.986304133250061e-8。它们是binary64 exp/sum/log测量，不作严格保护门，更不是全知识保持证据。
- 76参数的六次完整状态观察与期望匹配，最终父状态逐位恢复。source/input/module before-after一致。没有BP、求解、构造或新RNE。
- 主结果保留变更检查错误0、完整capture和正常退出。stderr仍有原Transformers cache接口deprecated警告，未隐藏为“零stderr”。

这些结果与跨环境浮点求值漂移相容，但目前没有足够证据指定某条CPU ISA、BLAS调度或特定内核为原因。精确软件门固定Python3.13.18、numpy2.4.6、torch2.14.1+cpu、transformers5.24.1、tokenizers0.23.3、safetensors0.8.0和三类源SHA；x86_64/包版本/类文件不等于整个native算术图逐指令相同。

## 4. 与源码逐项对应

原gated_native_driver.py的pair_measurement在outside不等时不调用完整最大差计算；它产生passed=false、max_abs_difference_exact=null等字段，随后近似KL仍测量。因此aggregate只是统计这些布尔结果，不能补出未发生的数值计算。

原teacher和free使用kl_metrics.logits_metrics对实际完整native logits计算目标与最大非目标差；上述三个Fraction是保存记录，不是从理论候选分数倒推。

原kl_native.NativeEvaluator的152全局门只覆盖旧使用场景。新增176方案不能只改driver循环；本包显式新fork更改全局门、八stage捕获，并同步outer、NPZ和计数schema。旧文件原字节不修改。

原head pre-hook读取本次真实hidden，在完整50304×128Linear继续运行前复制三行。新包保留同一计算位置，同时增加明确parent反事实角色；匹配comparison不再调用旧early-reject函数。原finite/shape/cache/full-parent-restore门保留。

## 5. 16项独立metadata交叉核

完整forward call_id顺序、88 started+88 returned生命周期、每个returned事件与主结果完整记录相等；路由query/hook/主结果互相一致；hidden hash与输入shape一致；loader记录同一对象；所有stage状态匹配；source/input/software before-after；teacher/free捕获身份；64outside failure原因及64null最大差，合计16项全部通过。完整机器可读清单另附V5_METADATA_ONLY_REVIEW.json。

只读工具历史也保留：首次尝试把所有生命周期行当returned，出现KeyError hidden_sha256；第二稿误用不存在的validated事件名导致元数据检查false；按原真实returned事件修正后16项通过。一次超大文本输出被截断后，按固定32768字符分块完整读回主JSON并核总长度/SHA。它们是阅读/脚本schema修正，不是科学失败或科学重跑。

## 6. 成本口径

主结果inside-child、final receipt前的self user11.29278s/system0.738873s、wall15.274581250000011s与peakRSS690500KiB是较早截止。外层wait4完整child CPU12.660027s、wall16.216325038s，RSS同690500KiB。Root汇总的science phase CPU12.841415s已含该child；全部7phase CPU30.619201s已含science，不能再把其中层次相加。

当前审阅仅有文件读取、hash、JSON/JSONL解析与源码AST元数据成本，不算新的前向。新包也把setup、anchor前向、精确Fraction/gcd/RNE、全部paired前向和收尾放入同一有柄wait4成本内，避免只报告构造显式计数或前向计时。

## 7. 已准备的最小科学差异

新namespace rankone_matched_baseline_robust_v1。固定12当前父teacher→一次target-only闭式reserve构造→冻结12patch→12teacher、64保护与至多12free的父/候选配对。完整176/2272上限，tau=1/64仅构造参数，实测margin仍≥1。原1/5000、argmax、64parent route/full raw equality、4EOS、完整restore以及历史负面门均保留。

所有新结果必须区分 matched、historical 和 combined。matched_pass_historical_drift是一个有历史失败的结果，不能改叫所有门通过。原64已暴露开发集身份不变；本包不提供新泛化、去中心化性能、foundation完成或历史权重唯一恢复的结论。
