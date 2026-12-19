# Route A 共同状态与 Cell head：独立接口静审

结论：最终设计在以下固定范围内无静态阻断；实现、编译和运行仍未完成。
审阅者：repo_audit_v2。固定生产基线为 7ff9f589df37f749516012f453e64ed727470555。
这是设计与真实接口对应关系的静态审查，不是实现编译、测试、模型运行或来源授权验收。
最终正文：97851c1d527cc25126e6ff1b241f7ee5ccd9965c（209行/18,532 B）；接口：5d872a921b7be463f7cd61b5bb69a56c7d1badcf（157行/5,173 B）。
原三恢复差分a12b780f302ff4494b6aa52407d78d4d11dfc23a及最终两处收口2b1a43e6c0d740e40c4a12ae487ac3abb08ff850均独立双向逐字核同；公式与产品源未变。

## 原件与实际覆盖

完整读取作者正文、接口 JSON、21件来源账和三处恢复差分；独立对照以下8个生产/fixture原件全文，共2,606行、95,886 B。
作者其余来源账不自动计入本次独立全文语义覆盖；既有共同 profile 证明只作为已经审过的背景。
- codex-rs/hepta-neuron/src/f32_word_cell.rs：f7ce561a45552df8f075f8ecb0a55ed13b734f96，302行，12143 B。
- codex-rs/hepta-neuron/src/cell.rs：2ed26e46ec0628a227982d1a57d6879074138361，311行，11657 B。
- codex-rs/hepta-neuron/src/cell_head.rs：43e2259fd71a000c953cad69b85f024e506de1e3，362行，11391 B。
- codex-rs/hepta-neuron/src/cell_inference.rs：a4dc3d0947cd6ea1101ce6cf2d37df3d28d64f8a，291行，12188 B。
- codex-rs/hepta-neuron/src/cell_binding.rs：669e52b01affd89b954d8ed099f8b097cf8ea488，224行，8124 B。
- codex-rs/hepta-neuron/src/sparse.rs：1eec6d5e67f94876f723ca91bf37b13986aa5f5a，551行，18921 B。
- codex-rs/hepta-neuron/src/f32_word_cell_tests.rs：d9f46f38dccd78bffe7b373dfddd95df846bba09，279行，12892 B。
- codex-rs/hepta-neuron/src/cell_test_support.rs：c80938fd9c5d3cef972cb1d44ed56b8da99b3926，286行，8570 B。

## 有限数值布局

原 base 的20个 stem/missing值、9个时钟limbs、完整ordered mask及三optional字节布局保持。
后缀为presence、五个长度n向量、sequence的3limbs、time的3limbs、projection_count的2limbs，故D_A=D_base+5n+9。
u64使用[16,24,24]、u32使用[8,24]可完整保留整数；None整个后缀为零，Some的presence=Q，不能把缺失与全零状态混同。
D_base=43、n=5时得到77；相同base下n=92可容纳，n=93超过512必须拒绝。原Sparse全部256宽状态不能自动进入此profile。
原checkpoint digest不包含projection_count，故新frame必须绑定实际数值和相关身份；只传旧摘要不足以替代数值。

## 真实准备、身份与恢复

现prepare_from_snapshot先校验definition/runtime及owner checkpoint，再交encoder；新入口应沿这条路径，不能接受自由snapshot或自由admission冒充owner状态。
最终合同已明确：checkpoint=None也必须在首次执行前核新profile.n与实际definition.native.width、definition.runtime.state_width全等，不能等第二次有checkpoint时才发现错宽。
BoundCellHeadFrame仅由crate内真实Prepared构造；保exact features、request/operation、profile/generation、checkpoint及原words/state绑定。
最终合同已明确：预期scalar-head的角色和参数身份在真实dispatch前从冻结bundle固定；现runtime.head_digest属于drive角色，不得直接改名代用。
新的encoder/layout身份不得依赖随后又引用encoder身份的head摘要而形成循环；原头和新scalar角色要有明确的单向绑定层次。
恢复从owner.pending.snapshot及原input重建Prepared，再全等检查原model request与deadline；不能改用当前checkpoint重解释历史请求。
缺原scalar返回仍为unknown，不重新计算或重新调用head后将它记作原执行结果；私有frame与数值输出本身不赋提交/effect权。

## 原核复用与必要回归设计

CellHead旧evaluate只接受真实SharedFeatureBatch；新入口复用现checked i128 affine核，原入口与原action digest域保持。
新profile限制512列、复用action head还须K≤16；旧Cell可容纳的candidate范围不能代替此条件。
手推fixture中x0=Q与x17=Q的两项相消，remaining末limb贡献90，prefix presence乘Q/2贡献Q/2，首次temporal为零，故value=Q/2+90。
真实首轮Sparse从None提交temporal[0]=Q；第二轮remaining仍90且使用该owner历史状态，故value=3Q/2+90，差值恰Q。
这能检出checkpoint只进hash而未进数值核的错接。head计算须放在真实control调用内，不能准备时预算后伪称调用结果。
K=3、D_A=77时head共390个i64参数，3,120 B；四projector12,304参数、98,432 B；合101,552 B，不含metadata。
真实journal重开、同operation不再调用、prefix冲突、dispatch deadline和控制返回后的持久化失败，均是有意义的拟议回归路径；本次均未执行。

## 尚未闭合的生产范围

新数值入口没有自动接成authenticated word producer、原请求scalar返回的持久存储、Group消费或四媒体decoder。
原decide_cell仍消费Sparse结果并输出确定性allowed单选/abstain；训练counts/16或value头不能因此声称部署使用同一策略分布。
观察时钟的remaining不是排队后的实时剩余；原dispatch/lease门仍须保留，commit采样不保证之后ACK/effect时仍有效。
prepare编码、共享producer、head执行和失败工作的实际成本仍须分别观测/记账；未知保持unknown/null，不能由Err填零或从getter推已收费。
本peer不声称完整belief/innovation充分性、自然模型质量、训练完成或旧CI覆盖新接口；0 AST/import、编译/测试、模型/H执行、tree/ref变更。
