# GC retained route V2 独立增量源审

## 结论及旧版范围更正

**ADMIT_CONDITIONAL_SOURCE_ONLY。** 最终 V2 的十二字段计数修复与实际 inherited `Math.counts` 返回合同一致；本轮未发现要求修改该冻结包的确定阻断。根可据此继续审阅新命名空间的固定资格入口。本结论不是已执行成功、完整读回通过或生成质量改善。

V1 的原实际失败必须保留。此前 V1 源审未识别 caller 只初始化五个计数键、而 vendor 返回十二键这一缺口；旧源不能继续用先前源审结论作为可成功执行的依据。本轮以原 `KeyError: cubic_intervals` 及实际完整 stdout receipt 为修正证据，不把问题解释成数学值、非法概率或质量拒绝。

## 最终身份与独立检查

- V2 MF：13,649 B，`c04012bfc3c0acff379dd121ca83c32acc82233936e914ec78625418efe44f72`。
- `SOURCE_ORIGINALS.zip`：317,534 B，SHA256 `862b14e28ec77c2da1772bd91006ec601ae77df02ee2131253bf909d3052570a`；Git blob 为 `a1360ba9fd632d743844326fed46923403af6c26`。两种摘要不能混写。
- 完整 79 payload / 80 ZIP 成员逐字、SHA、CRC 和 EOF 核对；51 Python 文件仅 AST/compile，零 warning。未导入候选，未调用 sampler、codec、模型、目标、reader、数学核或 H。
- 66 个旧 payload 中 61 个原字，恰 5 个变化、13 个新增；旧 MF 和旧 67 成员完整 ZIP 均逐成员核同，未覆盖 V1。
- 348 项源身份、封包和静态关系检查的完整清单及阅读范围见 `READSET_AND_STATIC.json`。本轮全文读实际差分、计数合同、安装器、主要 run/close 与 metadata builder；其余继承件采用与已审 V1 原字相等的范围，不冒称全部重新语义审阅。

## 计数修复为何闭合

`vendor_q192.Math` 构造器从完整 `profile.EXPECTED` 建立十二键零字典；`prepare_log_words` 返回整份 `dict(math.counts)`。因此即使未用 cubic，合法返回仍携带 `cubic_intervals=0`。V2 没有删字段迁就旧 caller，而是把该完整合同显式写入 `MATH_COUNTS`。

`add_math_counts` 对返回和累计器均核 dict 类型及精确十二键集。每项须 `type(amount) is int`，故 bool、负值、未知键和少键均不能通过。五个实际字段保持 287 / 574 / 4 / 8 / 4；其余七个目标为零，单次及累计上界使这些项只能为零。每次完整返回在原全矩阵上界内累计，四份结束仍以整个字典相等验收。

每份 `math_ops` 的 100,000 上限来自既有 `sampler.contract.MAX_MATH_OPS`，总 400,000 亦未变。未引入额外 exp/log/cubic 或数值探索。新增 helper 在计数出错时可能已更新部分局部累计器，但错误会终止该调用链；原完整 law 返回和 journal 已先保留，局部累计器不会变成成功结果。

固定四份 log-law 为 action 的 5 项和三份 ASCII94：合 287 个 exp 区间、574 个端点。各一 normalizer 给 4 个 log 区间、8 个端点及 4 次 ln2。event 只对原正 q/p 作既定精确归一，没有该数学计数返回；它未被误计成第五份 log-law。

## 未变的实际范围

`CASES`、完整 `COUNTS`、形状、旧 point/packet 身份和六项 root flags 的 AST 与 V1 相同。`context`、`plans` 两完整函数语义不变；source/readback、typed/journal、费用、预算、closing 实现及全部科学依赖逐字继承。

固定 Stop-first、V-minus-last、V-plus-mid 三条路线不变。8 次 draw 使用 128 个预声明 caller bytes；不是系统随机性或分布经验检验。sampler journal 仍为 608；packet 一次带 4 decode 共 5 个 Recorder 调用，三个 compose 各 13，合 44；88 request/return 加 12 snapshot 合 100 typed；最终仍是 12 个完整四模态 payload。

费用仍来自同一旧 row 的实际费用和预算词。公共 prefix、current、terminal 与 critic 的位置未改变，旧离线枚举费用不退款。此有限入口只消费已保存的真实生成状态，并调用原 codec 构成输出；没有新的 live GC、训练、native、目标或 owner 更新，也没有实现按需跳过候选的部署状态转移。

## 资源、耐久性与版本隔离

工作 600 s、closing 120 s、绝对 720 s，normal 780 s；CPU 480/600 s，AS 1.5 GiB，normal memory 2 GiB；typed/journal/data/ZIP 上限全部原字保持。`route_run` 仍先进入同一绝对 closing，再关闭原 evidence/archive、typed 和 journal、核源与环境后像并封档；错误、保全失败、过期或缺完整归档都不能 PASS。末尾 timer 保持武装直到 flush 与 `_exit`。

新 root/key 是 `ndu-sampler-retained-gc-three-routes-29c21622-v2`，输出 `first_three_routes_v2`。安装器只该新 namespace，create-only；正式 stdin 423,675 B，完整嵌入的源 ZIP、MF、脚本与参数已逐字核同。旧安装 family schema `.v1` 是保留的协议版本，并非误用旧科学 key。

`BUILD_REQUEST.py` 原字复用新 contract：初稿六 flags 为 false，只有根提供精确匹配的真实 review 原件才形成最终请求。旧 failure provenance 内 root admission 的启动前状态属于历史，不代表 V2 已获执行或实际通过。新 HANDOFF 与实际模板保持 null。

## 保全和实际后续边界

本 peer 只读取原 V1 stdout receipt 及随包原件，核实其 `passed=false`、`KeyError` 和准确信息；未下载或重新验证旧 21,380,811 B 失败大档。正文与 `FAILURE_FACTS.json` 对这一范围说明一致。

根未来仍需取得 V2 真实 normal、完整终态、receipt、所有生成/typed/journal 原件并做相应读回。源码增量修复不把旧失败改成 PASS，也不预先保证其它运行环境或未执行链的成功。旧三路线、研究数据和科学资格矩阵均未扩大。
