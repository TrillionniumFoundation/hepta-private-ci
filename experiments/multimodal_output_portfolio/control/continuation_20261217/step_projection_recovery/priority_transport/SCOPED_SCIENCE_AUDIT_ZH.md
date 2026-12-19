# 原 step-projection 证据的显式分层数值审计

状态：前瞻候选。新增源码只做过 stdlib AST、固定源字节身份及机械数学差分检查；未 import 新审计器、未运行新的数值门、未打开真实科学数组，未发 provider/H 请求。原冻结科学 runner、18 cells、seed、训练预算与选模规则均不改变。

## 1. 入口和依赖

在本目录新增 `audit_priority_step_projection.py` 与 `priority_science_evidence.py`。旁置 `science_metrics.py` 必须逐字复用原 blob `0f2b664d79a049f735883f9dcf130db9068b8dd4`；`priority_common.py` 固定 blob `231891c56ecda616bd7601baa145a8c5b1f9e869`。旧 auditor `e54701149e3bde10253199f6684af4b220250022` 保留原路径和字节。

新 main 同一次读取/hash/compile 支持模块；支持模块以相同方式校验固定 common 和 metrics。加载对象只有本次冻结的审计代码，绝不通过恢复目录或工作区 sys.path import 科学 runner、wrapper、训练源或 .pt。主入口可在 `python -I` 下运行。NumPy 仍是入口依赖；core 模式不打开数组，并非宣称整个入口只依赖标准库。

科学 request 固定为 `ndu-generator-step-projection-20261215-v1`，科学提交固定为 `0258ddd19087b9b55c33b6df80abd253eb3ccf2c`。新 transport request 和 wrapper SHA 必须显式传入；不采用旧 wrapper SHA `6b09ad...`，也不将任何仍在审阅的候选 wrapper SHA 写死。

## 2. 四个不可自动升级的 scope

| 显式 scope | 原科学文件 | 本入口允许给出的结论 |
| --- | ---: | --- |
| core | 4 个 provider-bound JSON aliases | 原始 JSON 的报告性元数据；不计算质量指标，不确认原科学 source/hash links，不将 complete 字段当科学结论 |
| primary | 95 | 重新计算原选模、选中 epoch 的 IID/OOD 语义指标、原 baseline、paired contrasts，以及18条训练 trace 的标量/账本一致性 |
| finite | 131 | primary 全部，加36个 finite raw/decoded NPZ，复算原五个训练步的四候选 finite diagnostics |
| full | 167 | finite 全部，加36个 weights/step-witness .pt 的原字节/hash；仍不解包 Torch pickle、不重放 AdamW 向量或权重到输出 |

primary 含4 JSON、73 NPZ、18 trace。finite 加36 NPZ，full 加36 PT。未请求的 finite/weights 可只有原166项 manifest metadata引用；同 cell 的文件名、字节、SHA 必须精确相符。结果明确标出该 scope 未独立重哈希这些未请求文件，不把“引用存在”写成“权重已核验”。

`scope_audit_complete` 只表示请求的 scope 完成。只有 primary/finite/full 数值通过才置 `independent_metrics_verified=true`；只有 finite/full 才置 `finite_diagnostics_verified=true`；只有 full 的167件全部实际重哈希并完成相同数值检查，才置 `old_protocol_evidence_complete=true`。最后一项仅指原规定证据已收到且本审计覆盖完成，仍不包含独立 parameter-vector/optimizer replay，也不证明质量改善、全模态能力或最优性。

任何数值 scope 都要求原 result/inner manifest 自身 complete=true、原166项声明齐全、没有 unhashed artifacts。因传输或 provider 缓存不完整而只收到95/131件，与科学自身未完成是两种情况；后者不能通过数值 scope。入口不会把 requested full 自动降级为 primary。

## 3. 真实原件和信任边界

调用者须先将 report SHA 绑定到真正执行过的固定 priority reader：
`bdaab2d8888011288b87493c77e3b08e1df95365`，SHA256
`bd35ae69e64de72150a107220ecdfde5302815e1a9041403acbaa1bb09a22f1a`。
单独提供一个自选 report SHA 不是对产生该 report 的程序的认证。该调用者前提必须保留在实际执行回执中，不能靠新审计器的常量代替 source/执行身份。

入口要求 priority report 的真实 schema `hepta-priority-provider-cache-integrity-v1`，再独立读取并 hash 三个外部原件：execute ok/result envelope、provider terminal、provider manifest。绑定 request/new-wrapper、T4/600s、30个声明 exports、adapter job、payload 和原 provider 五元身份。terminal 必须证明 execution_started、process group 不再 alive；此处不把它当 runtime lease 已释放。provider succeeded 不能缺任何声明 artifact。

此版本只支持已审的 Colab receipt 合同。若未来改用 Kaggle private version/mount，需要独立、显式版本化的 provider evidence adapter；不得伪造 Colab envelope 来适配。

入口不重做ZIP拼装，不更改 CAS，不调用 router collect/release。只接受 reader `tiers` 中的 original-inner-manifest-bound 集合，不使用 `transport_tiers` 来冒充原科学绑定。重新读取所需 science 文件后，将结果内引用与完整原166项 manifest 和实际 provider/index/alias链绑定的重构身份逐项比较。结束前重新hash所有实际用过的文件、外部原件、inventory/base manifest、report及审计支持源；变动使 scope 失败。

core 可以在 index/ZIP 未齐时保全 provider-bound aliases；typed missing placeholder、非object、或原字节不符都失败。它只提取 schema/protocol/request/complete 等报告字段，结果中的 scientific verification flags 始终 false。

## 4. 保留的原科学计算

原主结果按候选 epoch 0/5/10/15/20 的 native utility 选择，完全相同的 earliest-exact-tie 规则；必须全18cell完成并冻结全部选择后才打开新 IID/OOD。epoch20 heldout 仅在原 selected epoch恰为20时标为可用；否则注明缺少额外 posthoc evaluation，不改写原协议完成标准。

原数据、语义字典、排列、candidate/heldout/baseline/paired字段、训练320 updates、shadow640 steps、hook/MAC账本、trace scalar identities、ATOL/RTOL、F32保存汇总与独立F64汇总两套口径均保留。原 finite 数学块只加 scope 分支；不修改式子、阈值、五步时点或候选。新增加的文件名约束只使“缺字节的 metadata 引用”不能指向别的 cell/role。

实际静态检查已经确认10个原函数AST逐项相同，以及 finite block 的8个顶层 statement AST逐项相同；该结果不是一次新数值测试。真实科学文件仍未交给本入口。

## 5. 前瞻调用

```text
python -I audit_priority_step_projection.py
  --root VERIFIED_RECONSTRUCTION_DIR
  --transport-report ACTUAL_PRIORITY_INTEGRITY_JSON
  --transport-report-sha256 INDEPENDENT_REPORT_SHA
  --scope primary|finite|full|core
  --transport-request-id NEW_TRANSPORT_ID
  --wrapper-sha256 FROZEN_NEW_WRAPPER_SHA
  --inventory references/frozen_inventory.json
  --base-manifest references/original_base_manifest.json
  --execute ACTUAL_EXECUTE_RAW --execute-sha256 EXECUTE_RAW_SHA
  --terminal ACTUAL_TERMINAL_RAW --terminal-sha256 TERMINAL_RAW_SHA
  --manifest ACTUAL_PROVIDER_MANIFEST_RAW --manifest-sha256 MANIFEST_RAW_SHA
  --output NEW_AUDIT_RESULT_JSON
```

输出必须是新路径；正常范围内失败保留 false flags 和异常类型/消息并退出1。依赖或预导入源pin不匹配可在主函数前失败，外层有界执行器必须原样保留stderr/exit。实际运行使用稳定、独占的输入父目录；继承 common 对普通替换检测的边界，不声称能抵抗恶意并发目录替换。

## 6. 首次工程门的前瞻范围

仅针对新增的 scope/evidence 接口准备 synthetic bytes fixtures：三外锚不匹配、旧wrapper拒绝、transport-only与原manifest-bound tiers区分、缺一件时不能升级、完整/不完整原manifest、同cell metadata引用、core placeholder、源/输入在末尾变更等。明确 synthetic NPZ/PT字节不能充当真实科学数组、不能从这组接口测试产出真实18cell数值成绩。首个NPZ读取前置 science_array_read_attempted=true，首个NPZ完整载入后才置 science_arrays_examined=true；因此读取中途失败也保留实际尝试标记，不声称从未访问数组。原数学保持另由上述AST差分和独立静审记录；若门实际需要数值fixture，必须先冻结其真实数组和预期值再执行。

本候选尚未触发新的门或科学执行。首次工程运行及后续真实artifact审计均由root在完整源/协议审阅后单独记录；不借用旧22项或旧transport8项回执宣称新入口已执行通过。
