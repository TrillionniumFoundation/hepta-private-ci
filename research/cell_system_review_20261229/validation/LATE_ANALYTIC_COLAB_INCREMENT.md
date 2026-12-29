# 解析构造 R2 后续 Colab 成功：固定 17bc5b84 增量审计

## 1. 固定范围、清单口径与结论

**截止固定为 `17bc5b840e93e931f7163784ef8764cffd7c4472`，不追随后续 main。** 本次审计 `47bb63e2d91d9511447086115368cbf6d1381b4c` 新增的 `research/hcsn_rollover_theta_20261229/cloud_analytic_portable/` 全目录，并只为来源、R1 失败和数值比较补读直接关联的历史源／结果。该目录从 47bb63 到截止提交字节未变。

实际 Git 清单需要纠正一个计数：**47bb63 新增 13 个文件、8,285 行文本及一个包含在这 13 项中的二进制压缩文件；该目录不是 17 文件。** 新 R2 manifest 是 **16 份源／输入文件**；**20 份**属于原 `cloud_three_qualification` 的 R1 混合批次。本次均已核验，未将两个清单混用。截止提交另有 HIA、NDU 和随机风险说明增量，不纳入这次云端解析资格审计。[commit]、[M]、[R1M]

**结论：固定公开材料支持记录“原样的解析 R2 入口已在 Colab CPU 实际执行，41 个唯一 checks 全部通过”。** 内层科学结果、入口退出码、两层 stdout、冻结源码、provider 终态与收集摘要一致；不是只根据 `COLLECTED` 或控制命令成功推断科学通过。初次启动控制接口的超时仍是真实失败观察，原 R1 科学失败也继续有效。[R]、[E]、[O]、[C]

本报告与 [STOCHASTIC_PORTABILITY_INCREMENT.md](STOCHASTIC_PORTABILITY_INCREMENT.md) 并存。原报告截止 `359ec021398d9a3ed51a0a3189682d4694173b02` 时“未取得 R2 云端成功”的历史判断不改写；本报告单独补充后来归档的成功证据。本次仅使用 Git blob、内存解压／AST、JSON／日志字段、哈希及已保存数组的标准库比较，**没有运行 job、replay、qualify、模型、积分、训练或新实验，也没有查询／分配／释放新的云资源**。唯一写入是本文件；typed update、HIA 冻结目录及其他 root 报告均未修改。

## 2. 原 20 源与新 16 源：实际执行身份

|项目|原三入口 R1 批次|本次单入口 R2|
|---|---|---|
|执行源提交|`32528c196ee265ecb0bd835e0e3dc9c51b3a5ce5`|`707912548aa705b49e1f7451bd194346991e4b6e`|
|manifest／内嵌 snapshot 文件数|20／20|16／16|
|未压缩提交 job bytes|209,708|196,188|
|未压缩 job SHA-256|`ffa941965d091ee29b88f008293bff7e10c5d3a5cd1666366e064c6688e61cfa`|`a3e01d7702cb152388fd79df515a9cfdbdf88686ed86b41ac25c146defb922c3`|
|snapshot bytes|528,410|499,999|
|snapshot SHA-256|`df738bace92d99f3074dff743157c4e890f9e3d2a0b049a8dd6a38e1f6b59843`|`d17d25f42412f3beb5cf9893d9e5043a51f32ebd6f384f217101cbfae576f6cf`|
|执行入口|analytic R1、opposed、theta R5|仅 analytic R2 `qualify.py`|

本次分别从两份 `job.py.gz` 的 AST 读取字面量常量，解码 base64/gzip snapshot，逐文件检查内容、byte size、常量 SHA、manifest、RESULTS 中的 source_sha256，并与各自历史执行提交直接比较：**原 20 份全部一致，新 16 份全部一致**。R2 的 16 份还全部与本次截止 17bc5b84 相同。R1 目录 10 条 checksum、新目录 12 条 checksum 均匹配实际固定字节。[M]、[J]、[S]、[R1M]、[R1J]、[R1S]

R2 的 16 份是 analytic 的 `compiler.py`、`qualify.py`、`FROZEN_BANK.json`，加 13 份旧实验只读材料。两次运行清单共有的 16 路径中，**只有 analytic compiler／qualifier 从 R1 换为 R2**；其余 14 份字节不变。新清单未增加其他来源，而是省去原 R1 包里的以下四份：

- `tools/hcsn/calibrated_operator_r11_20261031/numerics/kernel.py`
- `tools/hcsn/hx_opposed_20261229/model.py`
- `tools/hcsn/hx_opposed_20261229/qualify.py`
- `tools/hcsn/hx_renewal_20261229/model.py`

这与新任务不再执行 opposed／theta 资格的范围相符。13 份旧材料的 before/after SHA 完全相同，且逐项匹配新 manifest；旧 selection lock 还被读取用于输入和旧锚点比较，不能把“只读”误解为完全不参与资格检查。没有调用旧 selection 的 select/evaluate。[D]、[Q]、[R]

新 manifest 不是用 R2 身份覆盖旧失败：旧 R1 manifest、RESULTS、EXECUTION、归档 compiler／qualifier、旧本地结果与 R2 本地结果，在 `359ec… → 17bc…` 之间均未改变。本次 R2 云端包装结果是另一个新增工件。

## 3. Driver、replay 与执行门

R2 解压 job 的前缀恰为三个字面量赋值：`FROZEN_GZIP_BASE64`、`SNAPSHOT_SHA256`、`SOURCE_SHA256`；后缀与公开 `driver.py` **逐字节相同**，没有额外隐藏执行前缀。driver 拒绝关闭断言的 Python，先验证 snapshot SHA，再在不存在的目录恢复源；验证路径位于该根下、每个文件 SHA 正确，然后只以 `runpy.run_path(..., run_name="__main__")` 执行 analytic R2 qualifier。[J]、[D]

driver 捕获入口 stdout/stderr 和退出码；只有同时满足退出码 0、revision=2、checked=passed=41、all_checks_passed=true 才将 section 标为通过。之后再核对全部 16 份原始文件未变；包装总状态也要求这一项成立。不通过时，先写完整结果再以非零退出。该逻辑没有用空 stderr 代替科学门。[D]

`replay.py` 先检查解压 job SHA，要求新的 work 目录不存在，再以当前 Python 的 `-B` 模式运行精确 job。它不会自动安装依赖；依赖版本要由执行环境提供。新目录检查能阻止在同一 work 目录覆盖原结果，**不是跨云请求的全局 exactly-once 证明**。本次只读审计没有调用 replay。[Replay]

## 4. 41 项真实通过的结果绑定

本次独立遍历内层 `checks` 得到 **41 个不同名称、41 个 `passed=true`、零失败**；其中有 13 个独立密度积分检查、14 个拒绝控制，另外 14 项覆盖输入身份、几何一致性、候选门、网格／长尾有限性、旧文件未变等。它们是一个固定任务的 41 个资格 checks，不是 41 个云 job、41 次训练或 41 个独立自然任务样本。[R]、[Q]

|证据|本次静态核对结果|
|---|---|
|内层入口|`tools/hcsn/analytic_target_20261229/qualify.py`，exit_code=0，section passed=true|
|内层完整 payload|210,516 bytes；按实际写出 JSON 规则重建后的 SHA 为 `e7c4500de496e8b209c846ae42782f4170e1d8d5a4bff06eb6bb533af0f9e294`，匹配 section 与 EXECUTION|
|公开完整 RESULTS|246,404 bytes；SHA 为 `f36d797f1d9e26c5ab3a728e3dbea243da944a471f822fcbb8fb1cc4067f0d88`，匹配 EXECUTION|
|入口 stdout／stderr|stdout JSON 与内层结果相应字段相同；stderr 为空|
|包装 stdout／stderr|347／0 bytes；stdout JSON 与包装结果相应字段相同；两者 SHA 匹配收据|
|环境|Python 3.13.18、NumPy 2.4.6、SciPy 1.16.3、Linux x86-64；asserts_active=true|
|源保持|16／16 未变，其中旧只读材料 13／13 未变|
|科学结果与 EXECUTION|环境、candidate constraints、transfer、grid metrics、geometry、积分数量／最大差均一致|

EXECUTION 声明原始与公开成功结果字节相同、不需脱敏，并记录一次固定版本按 offsets 0、65,536、131,072、196,608 分块取回。本次直接核对的是公开完整字节及其嵌套 payload；未重新读取原远端流或私有分块收据，不能把这次静态核对称为第二次远端采集。[E]、[R]、[O]

## 5. Portable 修复实际解决的问题与保留的数值门

R2 `frozen_bank_from_bytes()` 在 JSON 解析前验证完整文件 SHA，然后 `compile_target()` 要求传入的 F64 rates／baseline weights 与该冻结文件值精确 `array_equal`。本机重建公式单列为数值一致性检查，最大相对差门是 `64 eps = 1.4210854715202004e-14`；历史派生锚点一致性门是 `8 eps = 1.7763568394002505e-15`。这两个比较都没有替代最终候选相对本机 baseline 的 **1e-12 实际两锚点保持门**。[Compiler]、[Q]

本次 AST 比较确认 R1/R2 的 `density_ratio`、`anchor_outputs`、`admit_candidate`、`CompiledTarget` 相同。目标、151-rate 库、预定两项质量转移与正权重门保持原算法范围；并非在云端换了更容易通过的目标、拟合器或候选门。[Compiler]、[R1Compiler]

对已保存数组的独立标准库比较复核了 DERIVED_COMPARISON 的关键结果：[Compare]、[R]、[Local]

|比较|不同项数|最大绝对差|最大 ULP 距离|
|---|---:|---:|---:|
|冻结 rates 与实际云输入|0／151|0|0|
|冻结旧权重与实际云输入|0／151|0|0|
|云端重建 rates 与冻结值|9／151|2.3283064365386963e-10|1|
|云端重建旧权重与冻结值|10／151|6.938893903907228e-18|1|
|本地 R2 与云端最终权重|0／151|0|0|
|本地 R2 与云端日期|104／2,002|0.0001220703125|归档未以 ULP 定义此项|
|本地 R2 与云端预测|149／2,002|2.220446049250313e-16|2|

rates／旧权重重建最大相对差分别为 **1.721243538554006e-16／1.9208988109306234e-16**；实际输入的精确身份没有改变。三个新增拒绝控制也保存了明确原因：rate 改 1 ULP、旧权重改 1 ULP 都因固定输入身份拒绝；固定 JSON 末尾加空白因 SHA 不符拒绝。另一个质量守恒但破坏锚点的候选因原实际锚点门拒绝。这些拒绝不能改称为通过宽松输入容差接收了错误 bank。[R] checks

“151 个权重相同”只指**本地 R2 与云端 R2 的最终候选逐位相同**，不是说候选未修改原 baseline。实际候选相对旧权重的更新范数非零。日期仍存在 104 项差异，故按配方索引对齐的预测差不能解读为相同输入上的算子误差界，也不能宣称完整云／本地数值输出逐位相同。

|本次云端保存指标|值|
|---|---:|
|固定转移索引|69、81|
|eta|4.719538700379534e-9|
|最小最终权重|2.7209419252881693e-8|
|实际更新 L2 范数|0.010621600213080546|
|正式两行锚点的最大漂移|4.440892098500626e-16；t=.2 的漂移为 0|
|2,002 点最终最大绝对误差|1.1951139033961056e-7|
|同一网格最终 MSE|1.2329127850261607e-14|
|13 个独立密度积分最大差|6.661338147750939e-16|

最大绝对误差与 MSE 已由保存 predictions／closed_form 数组再次归约核对，没有计算新的模型前向或积分。正式两行 anchor、权重 sum、2,002 行 design 的零点输出属于不同浮点求和布局，不能以末位不同推断身份错配；资格门按其明示的实际两行口径评定。[R]、[Q]、[Compiler]

更新范数只被报告，没有新增 trust-radius 门。约 `1.4244390421717849e-6` 的独立实数 C0 尺度不是全输入 F64 界，更不是旧 baseline 的 1e-6 保证。完整结果仍保留 t=1e14、1e16、1e20 的相对误差约 **0.9928336、1、1**；有限指数库不因这次通过而获得全时间相对误差或起点 C1 一致逼近资格。[R] long_tail/all_time_error_bound

## 6. 启动超时、恢复与重复执行：分别记账

`CONTROL_OBSERVATIONS.json` 保留了两次 `h.process_start` 的 `MCP request timed out`，均为 isError=true：第一次启动及使用相同幂等身份的重协调。两次都没有返回 durable 外层 launch job ID。之后 inventory continuation 的外层 status 虽为 fulfilled，内部仍是 isError=true／INVALID_ARGUMENT，文字为 `durable inventory source time budget exceeded; no partial inventory returned`，因此没有成功取得部分或完整进程清单。[C]

恢复声明是只读检查任务自有 source、plan／execute 收据：原计划为 PLANNED，原执行已到 REMOTE_TERMINAL／provider succeeded，随后只 collect 这一原请求。公开 EXECUTION 同时记录：[E]

- `same_idempotency_identity=true`；`second_scientific_job_submitted=false`。
- `outer_launch_job_id_returned=false`；从原任务收据恢复 provider 终态。
- collect supervisor terminal_state=succeeded、exit_code=0，output complete/durable=true，terminal publication confirmed=true。
- 一个 submit_local／run 效果链，中间两次 `observed_original_binding`，最终 artifacts verified、release 与 complete/reconciled。

**准确结论：公开归档记录的是同一请求恢复并收集，没有第二个科学请求的记录，且明确声明没有重复提交。** 不能把两次 RPC 超时写成两次科学任务失败，也不能把 collect 成功倒推为初始外层进程已知成功。

证据上限也要明确：公开包省略实际幂等键、request/runtime/outer job 标识及原私有 PLAN／EXECUTE／COLLECT 全文，只保留这些原收据的 SHA。因此本次没有独立重放路由器的全账户清单、核验全局 exactly-once，或补造缺失的外层 job ID。三个保留的原件身份为：[E] artifact_integrity

|原件|公开保留 SHA-256|
|---|---|
|PLAN|`143f96823824718446b30cb60631b09b6f782a22e196b5af1e604a84ed2fd03d`|
|EXECUTE|`c99e57763cfc2e921eccb49e93effbadea67ac25db54406462d30e8085e86f18`|
|COLLECT|`8e802cee8869bbf1db334ffefe765dd75d5a6508ebb3c8afc2f140682f346a5b`|

这些控制材料的公开程度不否定已保存的 41 项科学结果，但限定了本审计对请求幂等和恢复过程的独立验证能力；不是追加权限要求或要求重新运行。

## 7. 资源释放与计时口径

归档实际规格为 Colab CPU：accelerator=`NONE`、shape=`STANDARD`、variant=`DEFAULT`。资源合同 `public-ml-600s-work1g-art32m-v1` 的 SHA 为 `ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc`，记录 wall 上限 600 秒、work 1 GiB、artifact 32 MiB、output 8 MiB；科学任务上限另为 120 秒。没有 GPU 执行声明。[E]

以下时间取 `events`，不把 effect 的起始时间当作完成时间：

|UTC，2026-12-29|归档事件|
|---|---|
|08:40:38.224|planned，随后 execution_claimed|
|08:40:57.796／08:41:14.102|allocate／bind 的 response received|
|08:41:15.058／08:41:56.050|submit_local／run 的 response received|
|08:42:02.372／08:46:30.666|两次 observed_original_binding|
|08:46:33.377|artifacts_verified_and_retained|
|08:46:33.386 → 08:46:53.661|release intent → response received|
|08:46:53.665|complete_and_resources_reconciled；最终 state=COLLECTED|

EXECUTION 的 allocate、bind、submit_local、run、release 均为 confirmed，预期 artifact 缺失列表为空。README 补充原释放 phase=`released`；公开 EXECUTION 保留的是 release confirmed 与最终 reconciled 事件，没有单列该 phase 原对象。本次可记录“**该请求归档收据确认资源释放完成**”，不能由此保证当前账户仍有空 slot，或声称本次审计又执行了一次释放。[E]、[Readme]

资格主体 **0.054805277 s**、含导入的科学 wrapper **0.755507261 s**、plan resource evaluation **16.126 s**、collect wrapper **23.977476051 s** 是不同口径。它们没有包含同一套控制等待／分配／传输范围，不能合并为纯模型速度，也不是等预算训练比较。[E]、[R]

## 8. 原 R1 失败与独立性边界继续保留

原 R1 Colab 包的 analytic 入口 **exit=1、passed=false、没有 result 字段**，错误末行为 `ValueError: the declared frozen 151-rate baseline is required`；不能补写为“云端 37 项中若干失败”，因为它在编译输入身份处已中止，未生成这组结果。相同旧批次 opposed 的 360 组和 theta R5 的 42／42 通过，整体仍 all_sections_passed=false、compute_succeeded=false、provider failed。旧 collect/release 成功没有覆盖这项科学失败。[R1R]、[R1E]

原 R1 的 20 个源已核对，失败位置足以表明至少 rates 或 weights 的本机重建不满足精确身份；当时没有保存重建数组。**本次 R2 的 9／10 项、1 ULP 不能倒填给 R1，也不能推断具体 SIMD／BLAS 指令是 R1 根因。** 新结果只证明分离冻结输入身份与派生数值比较后，同一固定 R2 源在此 Colab 环境实际过门。

|独立性层次|本次成立的范围|不成立的扩大解释|
|---|---|---|
|源／产物审计|本次独立读取固定 Git 字节，核验两份 bundle、清单、日志和保存数组|不是本次重新执行科学任务或独立查询 provider 原件|
|跨环境执行|相同 R2 源在已归档的本地与 Colab 环境执行；本地 NumPy 2.3.5，云端 2.4.6|不是第二套独立算法、全部平台可移植性或完整 CI 成功|
|独立数值参考|13 个积分重新写出密度，用 SciPy quad；不调用生产 density_ratio 或有限 bank|不是区间算术证明、全域浮点证明或新的未知目标泛化|
|研究对象|已知解析标量目标、固定 151 个特征、两个旧离散锚点|不是自然文本训练、未知语义知识提取、全模态大模型、HIA 全图执行或 RSI 采用闭环|

41 个 checks 不与旧 opposed/theta、随机 lift、finite NDU、自然文本或 root 的 Rust typed-update 测试数量混算。R2 目标是已知反例后的显式解析构造；没有新 heldout 比赛、BP/GD、拟合或候选搜索。[D]、[Compiler]、[Q]、[R]

## 9. 对原固定审计的增量结论与记录限制

没有发现阻断这次限定“R2 单入口 Colab CPU 41／41”结论的源码／结果身份矛盾。原固定 359ec 报告所保留的 R1 失败、严格最终候选门、有限 F64／理想实数之分继续成立；新闭合的是**R2 修复后的实际 Colab 执行证据**，没有更改该数学对象或扩大生产能力。

尚需在引用时保留三项记录边界：

1. 目录实际 13 文件，R2 源清单 16；原 R1 的 20 是另一份 manifest。不要沿用请求中的 17／20 作为本次新包计数。
2. `FORMAT_FINAL.json` 只记录格式命令退出 0、没有需格式化的 changed files、scientific_tests_rerun_after_formatting=false；其 `frozen_files_checked=14` 没有附 14 项明细，不能替代本次实际 13 文件／12 checksum 的逐项清单，也不能计作 14 项科学测试通过。[Format]
3. 两次 RPC 超时、缺失外层 job ID 和原控制收据仅公开摘要的事实继续保留；provider succeeded／collect succeeded／科学 41 项通过各有其对应对象，不互相替代。

可供根报告追加的摘要：

> 截止 17bc5b84，新归档已补足固定 7079125 源的 analytic R2 Colab CPU 执行：41 个唯一 checks 全部通过，16 份源／输入前后未变，151 个最终权重与本地 R2 逐位相同，资源释放获收据确认。两次启动 RPC 超时经原请求恢复后收集，公开材料没有第二次科学提交记录，但未取得初始外层 job ID。原 R1 输入身份失败包保留；这项成功不扩张为全平台、全域 F64、未知目标学习或其他 Cell／HIA 资格。

## 10. 新目录完整工件身份

以下均为固定 `17bc5b840e93e931f7163784ef8764cffd7c4472` 下 `research/hcsn_rollover_theta_20261229/cloud_analytic_portable/` 的实际 blob。SHA256SUMS 验证其余 12 项，不自列自身。

|文件|Bytes|SHA-256|
|---|---:|---|
|CONTROL_OBSERVATIONS.json|1,485|`bee3aad3241713a83a71baea1cd0816b0a0bcd4d356f88d7a130728c065bc0d8`|
|DERIVED_COMPARISON.json|2,365|`c3bde4e2064e970f33e9a015e8267400456fc1e1f1277193f42e0b9bea098108`|
|EXECUTION.json|9,443|`a8e8ee274c19ca59495542a9c480d5bc55193b6c5473ab3ea7eb67dd9736ef78`|
|FORMAT_FINAL.json|364|`194be8f14a2aabcde59a11cb4a4b00969dbed2cc7821f562550110060c1d31ca`|
|README.md|7,488|`1f57946becd398f7cc66fe63eb5cbacc77c83e1ac91bb832205080621a938960`|
|RESULTS.json|246,404|`f36d797f1d9e26c5ab3a728e3dbea243da944a471f822fcbb8fb1cc4067f0d88`|
|SHA256SUMS|971|`2ac6fc96218cbb61398ee1aebfcabdd835fd5549497606967b85e116e56bb861`|
|SOURCE_MANIFEST.json|3,473|`9d762ebb0b24b97b4f97c2e60e8d4320767342ca67aa535ace882ae8c7e764b0`|
|driver.py|3,854|`173d16550dc4a4950d448e0c319b32abadd066a919a12bcce9cec260c2b46c3b`|
|job.py.gz|146,563|`9da2a443f848a381b437d6477699c2ca4f7713fe9c1764b2cf39439a16f871d0`|
|replay.py|860|`52f4154ffef009a7ace039d6fddcb1d5829c7e176303bda4f4c32d32cfc3926f`|
|stderr.log|0|`e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`|
|stdout.log|347|`123c737e03f121f08c1db8761adcdd9b522286b19d553b3c9a22e156d7c25447`|

关键补读源身份：R2 compiler 为 `ba09dd085a3da3c56c46f263f457e4c8f1d604e96618ce1f39ca1f213ea5d1b9`，qualifier 为 `24ce679bfa42c31b130aa2be2280e158835e7942edc8763a964f4f8db07cda7d`；共同 FROZEN_BANK 为 `f8e90262a2460675dff4d9310c072baa9af0772aa1abfcd855082ca7ecc20d10`；R2 本地结果为 `51dbefeffef009b093179292f4b20966025ca8ff23e9ccc821912552d5514e1b`；原 R1 cloud manifest 为 `32b48c1d30ddc1a4dee49b81752ee434d5a2f55c4e32223c5ae6b0b75cba733d`，公开失败结果为 `a7027f1249650c1cce756e15c49628d3105c5ea3f759df05ca6f7aa3cf16a3c2`，EXECUTION 为 `9030854b9dadcbb4f273ffa875939b7248c5f1701f6dad521454ec14f5dee40c`。

## 固定来源

[commit]: https://github.com/TrillionniumFoundation/hepta-private-ci/commit/47bb63e2d91d9511447086115368cbf6d1381b4c
[M]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/SOURCE_MANIFEST.json
[J]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/job.py.gz
[S]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/SHA256SUMS
[R]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/RESULTS.json
[E]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/EXECUTION.json
[C]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/CONTROL_OBSERVATIONS.json
[D]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/driver.py
[O]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/stdout.log
[Replay]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/replay.py
[Compare]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/DERIVED_COMPARISON.json
[Readme]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/README.md
[Format]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_analytic_portable/FORMAT_FINAL.json
[Compiler]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/tools/hcsn/analytic_target_20261229/compiler.py
[Q]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/tools/hcsn/analytic_target_20261229/qualify.py
[Local]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/tools/hcsn/analytic_target_20261229/RESULTS.portable_v2.json
[R1M]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_three_qualification/SOURCE_MANIFEST.json
[R1J]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_three_qualification/job.py.gz
[R1S]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_three_qualification/SHA256SUMS
[R1R]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_three_qualification/RESULTS.json
[R1E]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/research/hcsn_rollover_theta_20261229/cloud_three_qualification/EXECUTION.json
[R1Compiler]: https://github.com/TrillionniumFoundation/hepta-private-ci/blob/17bc5b840e93e931f7163784ef8764cffd7c4472/tools/hcsn/analytic_target_20261229/archive_r1/compiler.py
