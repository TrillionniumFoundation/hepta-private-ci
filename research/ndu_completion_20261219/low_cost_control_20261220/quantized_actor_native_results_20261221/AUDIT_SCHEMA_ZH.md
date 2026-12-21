# 独立原始结果审计：schema 与路径交接

## 0. 审计边界

本文件交接已经完成的固定运行，不启动任何科学计算。
作者的摘要只相加保存的计数，不替代独立审计。
审计可从原件校验文件、退出状态、整数记录、账本和保存的 payload。
不要 import 本次科学实现，不调用 compiler、NativeDot、生成器或 evaluator。
不要重新读取 targets、validation、test、external 或原 train.npz。
不要把审计检查数当成新增 native 调用或新增样本。
若独立审计另做纯整数/有理数一致性复核，其工作量单列为审计。
所有原件保持只读；新审计输出放独立目录。

## 1. 根目录与信任锚

下文 `R` 是 `quantized_actor_native_run_20261221` 完整原件根目录。
`Q=R/qualification`。
`E` 是独立目录 `quantized_actor_native_run_20261221_execution`。
`a` 是一个 actor id，例如 `raw_1103_confidence`。
actor id 集合为 raw/pre × 1103/2207/3301 × confidence/state/blind，共18项。
不要用目录名的字典序推断执行顺序；真实顺序在 `Q/RESULT.json.completed`。

| 信任锚 | SHA256 |
|---|---|
| `R/MANIFEST.json` | `c1689a6d26cc8fb101eb26399990774c1e9c4554d5930812825a0a161f9a5568` |
| `R/RESULT.json` | `e758b752a9d906d893271d1cb6be6a8166eac53d0f519aaeb23f762b7bc543ab` |
| `E/MANIFEST.json` | `659d5a4e8e3dcb8efd4ee13bd9cb944f43504593f6e6033062cb6230c71ec21f` |
| `E/OUTER_TERMINAL.json` | `f1d7748fbaac156a6c08a8b1c696d86ee284b90211e4dd45e51a3b5760f77e90` |
| 资格 source freeze | `69e6ab9eddfd4d0848aa312b3c8173c2f9fde87b583c9edf463e9fc8720c84d5` |
| native 七源 freeze | `5f3f128c3ba6ea985336e02699984f202847f8d046d5764351d11bab7dbc3071` |

源发布 commit 为 `c4af43003921c5f4a7635deeb09b907d2fe5b01e`。
公开 `RAW_RUN_MANIFEST.json` 是 `R/MANIFEST.json` 的原字节复制。
公开 `RAW_EXECUTION_MANIFEST.json` 是 `E/MANIFEST.json` 的原字节复制。
它们的成员路径相对于各自完整原件根，不相对于本公开投影目录。

## 2. Manifest 的两种形状

| 文件 | 结构 |
|---|---|
| `R/MANIFEST.json` | `{output_complete:true, files:{relative:{bytes,sha256}}}` |
| `Q/owned/<phase>/<a>/MANIFEST.json` | 同上，nested `files` |
| `Q/MANIFEST.json` | `{relative:{bytes,sha256}}`，平铺 |
| `Q/artifacts/<phase>/<a>/MANIFEST.json` | 同上，平铺 |
| `E/MANIFEST.json` | 同上，平铺 |

每个 manifest 都排除它自己。
完整成员集合应与该目录中除自身外的实际文件集合相同。
成员路径必须相对、无 `..`，解析后仍在所属目录内。
应同时检查字节数和 SHA，不能只相信文件存在。
顶层 `R` 有1051个成员，共81,538,805字节，不含自身188,061字节。
下级 manifest 本身是上级 manifest 的正常成员。
不要将 nested `files` 与 flat manifest 混读。

## 3. 真实进程退出与整体闭合

`E/OUTER_START.json` 保存精确命令、publication 和 source freeze。
`E/OUTER_CREATED.json` 的 PID 来自实际 Popen，不是推算值。
`E/outer.stdout.log`、`outer.stderr.log` 是真实收集的字节流。
`E/OUTER_TERMINAL.json.outer_process_exit_code` 必须为0。
同文件 `passed` 必须为true，且绑定 `R/RESULT` 与 `R/MANIFEST` 身份。
fetch 的 stdout/stderr/RESULT 与 commit object 检查也保留在 `E`。
fetch 没有 checkout/reset，不属于模型执行。

`R/RESULT.json.schema` 是 `hepta.quantized-native.overall.v1`。
必要条件：`passed=true`、`exit_code=0`、`driver_exit_code=0`。
还须 `timed_out=false`、`output_complete=true`。
`descendant_cleanup.complete=true`。
`descendant_cleanup.final_waitid="ECHILD"`。
`descendant_cleanup.observed=[]`，本次 `live_polls=0`。
内层 passed 不能替代这些外层条件。
`identity_before == identity_after`，其中 identity 共129项。
`published_before == published_after`，共16个科学源/冻结文件。
后一次 published 检查是对已验证 blob 身份的字节重哈希，没有新子进程。

## 4. 55个独立阶段的连接

| phase | 项数 | 内层 schema |
|---|---:|---|
| build | 18 | `hepta.quantized-native.build.v1` |
| integer | 18 | `hepta.quantized-native.integer-qualification.v1` |
| fixtures | 1，actor id 为 `all` | `hepta.quantized-native.fixtures.v1` |
| paths | 18 | `hepta.quantized-native.paths.v1` |

阶段目录分别是 `Q/dispatch/<phase>/<a>`、`Q/owned/<phase>/<a>`、`Q/artifacts/<phase>/<a>`。
dispatch 的 `SPEC.json` 保存内层命令、phase、actor id、artifact_directory 和 freeze。
dispatch 的 `COMPLETION.json.wrapper_exit_code` 是父进程实际 wait 得到的退出码。
它须为0，并绑定 SPEC/stdout/stderr 与 owned manifest。
owned 的 `RESULT.json.schema` 为 `hepta.quantized-native.owned-stage.v1`。
owned 必须同样满足真实 driver0、非超时、完整输出、最终 ECHILD、observed=[]。
owned 绑定 inner manifest；inner 必须 passed/exit0。
阶段 artifact id、profile hash、命令目录与 catalog 必须相互对应。
`Q/RESULT.json.completed` 必须按计划包含全部55项，`not_started=[]`。
`counts` 只累计已经关闭并成功验收的阶段，失败时须另看原始部分记录。

## 5. 构建工件

`Q/artifacts/build/<a>/profile.json` 是此 actor 的完整准备结果。
`profiles_MANIFEST.json` 绑定全部18 profile的原身份。
`quantized_SOURCE_FREEZE.json`、`native_SOURCE_FREEZE.json` 保留源闭包。
`actor.core.json` 是实际提交给固定 hosted-direct API 的 Core 文档。
`actor.o`、`actor.so` 是两个实际构建产物。
`object.receipt.json`、`shared.receipt.json` 保留原 build API 回执。
对应 commands/elapsed 文件保留实际编译命令与窗口。
两个回执的 object SHA 必须相同，artifact SHA 对应各自文件。
本次18个 `.so` SHA 都不同，列表见公开 RESULTS.json。
构建阶段没有调用这些导出函数。
固定编译器为 Hepta `a2bc7dd6d479ca667098b83bc4c9fcce87e92580`。
不能把 hosted-direct 解释为 self-hosted 编译资格。

## 6. 每项228次整数调用

路径为 `Q/artifacts/integer/<a>/cases.jsonl`。
一次调用有 `phase="before_call"` 与 `phase="returned"` 两条顺序记录。
before_call 包含 index、case、vector[96]、expected_packed_status 和 options。
returned 包含 index、case、完整 observation；不要丢弃前一条。
正常箱向量197项：零1、全正/全负2、逐坐标正负192、交替符号2。
另有1个相邻 owned-buffer 成功，所以正常为198项。
拒绝30项：短input3、错output5、extent2、null2、overlap2、四坐标越界16。
每项 normal198/refused30，总计4104；completed/verified/attempted都须228。

observation 的 `returned_u64` 是完整 ABI 返回。
`abi_status=returned_u64>>32`，`core_status=returned_u64 & 0xffffffff`。
成功必须完整值0；不能只比较低32位。
Core input/output/domain 拒绝为10/11/12。
foreign extent/null/alias 为高32位1/2/4。
`output_hex` 解码为24字节、三个 little-endian signed i64。
`source_before_hex` 等四个字段保留调用前后全部 owned bytes。
成功必须 `outside_output_unchanged=true`；拒绝必须 `failure_bytes_unchanged=true`。
相邻成功的输出位于 source allocation 的 input768字节之后。
整数数学盒不是生成器可达 feature 分布；重复的零界向量不可去重。

## 7. 1447项 Python fixture

路径为 `Q/artifacts/fixtures/all/records.jsonl`。
`input_returned` 共978条；每个profile confidence/state/blind分别54/55/54。
输入用 `input_hex[96]` 保存，含 `nan`、`inf` 等拒绝用值的字符串。
有效输入 `actual` 与独立RNE `expected` 都是96个整数。
域外有限r的实际值是null，表示直接F64分支入口；不表示NaN被接受。
`action_returned` 共216条，即6个有序动作对×2个gap×18。
`tie_or_singleton` 共36条，`score_range_refusal` 共108条，`menu_type_refusal` 共54条。
上述四类合计414个动作检查。
`liability_menu` 共55条，覆盖首状态及288/576已付费用后的四个状态。
该worker `native_calls=0`，没有模型推理或数据数组读取。
T是 `floor(D(Ea+Ek))+1` 的接受阈值，gap=T应接受，T−1应拒绝。

## 8. 全部37个前置阶段关闭后才开始路径

`Q/PATH_CATALOG.json` 绑定18对 build/integer 回执以及fixture回执。
它的 actor集合须完整，不能筛选通过子集。
每个entry同时绑定真实dispatch退出、owned manifest和inner manifest。
path worker会核验这个完整catalog，不能只检查当前actor的inner RESULT。
catalog的freeze、plan、4104计数必须与整体固定计划一致。
每个path RESULT还须 `closed_catalog_unchanged=true`。

## 9. 每个profile的60个请求记录

路径为 `Q/artifacts/paths/<a>/records.jsonl`，每项恰好60行。
每行 `request` 包含 index、input_id、seed、sample_seed、coordinate、budget。
两input×两coordinate×15budget=60，每profile16拒绝、44实际路径。
拒绝行 `refused=true`，保存原因、空linear_calls和不变RNG状态。
拒绝预算为5791/5792/6080/6367；拒绝行没有生成payload。
其他行有 `output`、`image_f64_le_hex`、实际层/native观察和完整 categorical_draws。
`output.token` 为0..9，`output.image` 为64个F64值。
`image_f64_le_hex` 是64个 little-endian F64的原始字节表示。
`output.route` 取空串、T、I、TI、IT；空串代表STOP。
`output.trace` 每个实际决策一项；空route为1项，非空为2项。
两refiner都使用后 `forced_stop=true`，没有第三次actor调用。

## 10. 决策字段与费用

每个step有 used_before、spent_before、budget、coordinate、legal[3]。
动作编号固定 STOP=0、T=1、I=2。
feature存为96个F64 hex；used在90/91，remaining在92。
physical remaining为 `(B-spent_before)/18000`；virtual18k为 `(18000-spent_before)/18000`。
`decision_reserve=576`，当前决策开始前也必须能容纳这项责任。
T/I菜单还须保留下一actor的576；完成第二个refiner时没有下一项。
实际 `(native_linear_macs,f64_linear_macs)` 只允许(288,0)/(288,288)/(0,288)。
`spent_after` 只加当前实际决策费用；T/I再分别加3200/4928。
`strict_action_condition_passed` 是新语义字段。
旧字段 `real_linear_action_certified` 保留兼容，两者本次应相同。
旧timing键 `certificate_ns` 也是兼容字段，不改变其范围。
`shadow` 保存 legacy_f64_action、direct_f64_logit_action、exact_real_action。
这些参照使用同一已访问feature/menu，不能据此比较旧288菜单整策略。

## 11. 独立观察、载荷与RNG

`observed_neural_calls` 由独立代理观察实际 generator.linear 返回。
应与 `output.linear_calls` 中的生成层逐条一致，不能仅比合计MAC。
每层包含输入/权重/输出shape、布局、arithmetic、status、macs。
基本层四个；每个实际T或I各增加两个refiner层。
旧actor.0/actor.2虽被checkpoint装载，但不得出现在实际生成层库存。
`observed_native_calls` 记录真实backend开始/完成及输入hash、输出字节。
它的数量须等于trace中native MAC除以288；未完成调用不能补成0。
`categorical_draws` 保存每次实际采样的10维p和selected。
文本只在initial与实际T采样，因此draw数=1+是否含T。
同概率、同顺序的RNG回放应给出相同token及最终PCG64状态。
回放是额外诊断，不应加入策略采样数。
STOP的token/image要与step前值相同；最终image也须对应实际观察的image层累积。

## 12. 本次汇总目标与允许的零覆盖

全部路径：792；STOP266、T515、TI11、I0、IT0。
真实native政策调用1318，strict通过1318。
同状态旧F64/direct-F64/exact-real动作差异均0。
政策F64回退0，包含模糊margin和r域外两个分支。
这两个分支和I/IT没有实际路径覆盖；应报告为覆盖缺口，不伪造通过次数。
generator Linear调用4242；策略Linear MAC合计6,704,256。
其中native actor379,584，generator F64 6,324,672。
额外F64诊断MAC、integer oracle乘积、dyadic乘积各379,584。
另有1318次RNG诊断回放。
冷装载每profile20个checkpoint数组，包含四个旧actor数组；与执行层库存分开。

## 13. 时间与审计产物

`native_call_ns`、choose、诊断、路径、worker/stage/outer均有不同范围。
路径窗口包含资格诊断与事件输出，不能当部署延迟。
stage的90/60/180秒、outer的7200秒是受管driver wait窗口。
前后identity、公示blob核对、收尾宽限和末次I/O另有真实耗时。
不能把这些窗口嵌套相加，也不能据此归因HIA speedup。
建议独立审计输出自己的脚本、真实stdout/stderr/exit、逐项计数和manifest。
审计manifest同样排除自身；失败原件保持不覆盖。
该审计不产生新训练、新样本、质量分数或新的科学运行。
