# Native complete-continuation opt-in：限定独立源码审阅

## 结论与身份

限定范围内未见新增确定源码阻断，不要求修改冻结候选；不构成编译或六项实际通过，也不扩展 v16 原 40/10。候选索引 af42d187e883f9458b655d62d710778820f46f43，7652 B，SHA256 eb78b741630fd5d18ddeab64ad4ee61b60273a2950c6ad26fe5ce6fc668dd855；MF 4fed41f38ca765ebc31369f90dd56bb60e9aa846。精确父 b0ead07a5b12353935b4915f07644c05b5d2e014，仓库 TrillionniumFoundation/hepta-private-ci。

取得九个目标源、两份补丁、支持文件、MF/index、六个旧父及必要 constructor/session/profile/provider/gate/evidence/test-port。37 个不同对象共 555411 B，首末全文及 SHA256 同。语义覆盖新增 helper/query、两条完整循环、四 unit 与两 concrete-provider loop；native_app_server.rs 仅 export/模块接合为本轮语义范围，未冒称重新审过整个原 owner。

## 差分与类型闭包

六旧父从固定 normal ref 完整读取，内容与既有 7620b528 来源同；缺少缓存的 native_generation_tests.rs 另从该 ref 完整读取核同。三个新路径在精确父均取得明确 NOT_FOUND。独立逐行零模糊重构全部九目标：production 17 hunks +199/−8，tests 4 hunks +398/−0，正反逐字同；三个新文件 payload 等于完整候选。

一个末读 fetch_blob 未返回可消费 content，改从同一固定父 fetch_file 读取 query 原件，blob/bytes/SHA 与首读相同；不归因服务原因，不改源。完整读身份与差分逐项见 READ_IDENTITIES.json。

新 public wrapper 经原 native_app_server export；内部 start/receipt_binding 的可见域与两 sibling caller/query 路径相接。GenerationContinuationReceiptV1 原字段私有且 Copy；新查询保存的是原构造器实际返回值。测试附件、明确 pretty_assertions 宏 import 与六个完整名称相接。

## 一次完整 g/c 如何进入原循环

NativeGenerationContinuationV1::start 先核 expected physical-profile 与 config.validator 等于实际 profile.digest，再调用未改 start_generation_continuation_v1。原构造器核非零 scope、task/初始 observation/utility、完整槽数量、Emit None 位置和有限值范围。只替换 terminal utility g 与 refinement utility_charge c，保留概率/support、成本单位、状态/动作顺序、horizon 和预算。

两 opt-in 入口仍要求实际 provider 和同 profile 的原 policy；首次 plan/begin 前只构造一次原 session，之后每步沿同一 session plan/begin/observe/stop。没有 in-flight 模型替换或新增 owner。完整 g/c 可真正改变原 solver 决策，未把 per-step advisory 当作未来表。

实际 model digest 来自原 session 的 finite_model_projection，逐字覆盖预算、horizon、utility/eta 和全部状态、g/c、成本、后继索引、概率，包括未访问槽。它是有限模型身份，不是学习/校准或权限认证。

## Query、FinalUse 与真实完成

None 在解析/重序列化前直接返回 self，原 tuple 逐字未变；默认与既有 with-provider 入口仍构造原 Session::new。新增私有字段不改变 None 的原 query 字节。

Some 由实际循环附加自己的 receipt，核 session/profile/task/初始 observation、非零模型身份和重复附加。原完整 query、完整 scope（含 eta 原 bits）、初始 snapshot、槽数及实际模型 digest 进入新 envelope，重算完整 query digest，保留 128 KiB 帽。此绑定依赖私有 caller 的实际 receipt 来源，不将 pub(crate) 方法称为通用外部 receipt 认证器。

原 projection 消费完整新 bytes，raw-query 与 canonical stem-source 身份仍分开。原 NDU objective 绑定 query/当前 Cell/use，原 Admission→reservation/dispatch→fresh FinalUse→同 revision journal sync→enter 顺序不改。原 FinalUse JSON 保存实际 envelope 原 UTF8；不制造 token，不增加 FinalUse numeric forward。

V1 Emit 仍需一次真实 native 输出与相同结构状态后才 observe_emission。V2 保留 LocalSeal：核已观察 snapshot/bytes/原 native record，decision digest 合入实际 local binding，再由原 prepare/commit 封存同一输出，无新增 decoder dispatch。失败仍保留原 modeled charge/stop/owner 状态，声明单位不冒物理 MAC。

## 六例与静态费用

四 unit 覆盖旧 Refine1/cost2 与新 Refine0/cost1/value=F64(0.8−0.1)、非法后继、真实 completion 必需、六种 scope/槽位拒绝、None 原字节、未访问 payoff 改身份但当步 decision 不变、重复附加及跨 session 拒绝。

两 loop 使用 ObservedProvider 包装真实 NativeProjectionStepProviderV1<NumericCellPort>；包装仅记录实际 produce 返回值。NumericCellPort 委托原 Encoder/Reader、dispatch_prepared_cell 与 witnessed readback。固定非零 Q24 heads/未来表仍是测试数据，不是部署模型。V1 预期两 send；V2 一 send 后 local seal。残缺表先调用真实入口并核 producer work/journal/requests 不变；合法路径再核每步模型/query、保存 FinalUse、输出对应及冷 journal 读回。

手核计划为 15 次 continuation start = 7 返回 + 8 指定拒绝，另 1 次原直接 session；原 solver 共 8 次。两 loop 共 3 native sends、4 Encoder/Reader/Cell 提交、2 完成路径、1 local seal。以上仅静态预期，未执行。

## 保留的实际与方法边界

- 尚无候选 Cargo/list/run。两集成例必须绑定真实 codex CLI；lib-test 不能替代，旧 40 项不能替代六例。此前构建研究 e3f96acad59c25dc8ac6fc72ba7c9d769f85629c 已分列 CLI 依赖；本审不检查当前宿主 CLI，不追加 CLI/cache 构建授权。TEST_PLAN 只是拟议命令，无已生效 runtime/预算。
- 原 per-step NDU 仍核 DP 所选动作可行；其注册轴与 DP 完整 g/c 是独立合同。本补丁不证明单位/目标一致，也不在 NDU 拒绝时改为对其可行子集重新全局求解。
- 真实未来 value/law producer、状态充分性与校准仍由 host 提供。JSON mask、Q24 数值前向、有限路径成功都不是全模态语义或动态全局最优性证明。
- 新 envelope 计入原 query/encoder 容量，固定形状不足即拒绝；128 KiB query、65536-byte encoder 和其行列/MAC 帽未放宽。
- 只有固定 Git 读取、纯 JS 文本/hash/diff 与报告 immutable blobs；0 Cargo/H/host 写/AST/import/模型/AD/ref。v16 冻结与原 40/10 不动。
