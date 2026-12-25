# Generation owner 被动路径记录：独立限定静审

本次限定源审未见确定阻断。没有 Rust 编译、AST、测试、模型、decoder、MAC测量、H、Git写入，也不将已完成40项Python exporter资格当作这8项Rust资格。

## 读取与精确差分

完整读 candidate_v1 的10公开件及3个materialized文本，共88314 B；另只读固定 research commit 3681dd297fe6b30b1bd27ca13b20e4d78c5ab655 的三个原父文件及 generation_control.rs，共39795 B。17件首末完整内容/身份相同；ROG版本也一致。没有声称审阅整仓、Bazel宏或整个编译闭包。

OWNER_EVENT_HOOKS.patch 从正常Git读取的三父源逐行无fuzz重构：execution8hunk +44/−1，completion1hunk +8/−0，lib1hunk +4/−0，总10hunk +56/−1；三个全文与materialized候选逐字/SHA相同。唯一替代行把原 solve 调用移入局部变量，仍调用一次；原检查、选择、扣账和返回逻辑保留。

## owner状态和事件来源

new先执行原config检查及原solve admission，再对其实际拥有的solution.model生成投影和空日志，随后原plan检查保持。非法model在投影前拒绝；若model合法而初态plan失败，至多一个投影被丢弃，不产生可用owner。

begin只有原plan成功后才扣modeled units、递增version、更新horizon/phase/pending，接着记录真实returned Decision、before与after。Refine consume一步；Emit不consume refinement。observe_refinement在版本/非零digest/正质量支持检查全部通过后才变更state、observation、pending及phase并记录。observe_emission在原session/version/task/validator/output非零检查通过后才Sealed并记录。stop仅对有效pending/version清除pending并Stopped，保留之前已经扣除的费用。

所有原Err返回分支均在新record之前，plan也不append。事件是成功转移记录，不是完整尝试、错误或物理工作审计；进程崩溃/OOM/硬件中断的持久性没有由此建立。原unknown stop不重试、不inverse、不把pending成本归零。

ObservedPath字段及Event字段私有，外部只有copy getter/immutable slice，持有view时借用owner；没有外部append/replace入口。内部log的pub(super)范围不构成新公共控制owner。spent_modeled_units使用初始−当前预算；原转移只扣合法已预算cost且不增加budget，因此不会因正常状态链下溢。该数值明确不是测量MAC、期望MAC或设备费用。

## 有界投影和原F64字

投影使用原vector顺序、budget/horizon、utility tag与eta原bits、state emission标签/cost/utility bits、refinement cost/charge bits及全部outcome state/probability bits；各长度/索引cast依赖刚通过的256/8/16/state上界。没有浮点重新归一化或重编码；+0/−0原字被保留。config中的session/task/validator/初始观察另列，未混为神经checkpoint或输入/target产物认证。

原solver已核states≤256、actions≤8、outcomes≤16、horizon≤32，且所有有关F64有限。每state最多14+8(13+16×12)字节，头部≤64，总≤423488 B；请求512 KiB容量足够。该界与实际顶层预算/概率语义认证不同；hash只是已准入有限模型字节投影，未认证其物理来源或数值误差。

最大日志长度≤2(32+1)=66：每次Refine begin最多跟一次observe/stop，pending时不能再次begin；每次成功Refine begin消耗horizon，最后Emit/stop终止。尚未observe的pending路径更短。预分配66事件因固定私有转移不需要扩容；不是根据测试样本推断上界。version最多33个begin，不触及u64溢出。记录/hash仍有新增宿主CPU和内存，未声称免费。

## 完成与信息边界

Sealed的含义仍只是匹配的caller握手，既不检查media/decoder内容，也不认证validator本身。missing_complete_policy_evidence始终为八项非空：冻结policy/input/target、真实catalog、公共观察认证、完整反事实joint law、实际MAC/路径预算、decoder bundle、root moment数值证据、durable executor receipt。

内部state/index以及调用方observation digest没有因此成为公共可见信息；单路径日志不能验证完整树的非预见性或同信息集一致行动，也不能给未访问分支产生decoder/cost/reward。此片不接管此前v3 exporter的信息准入，不生成完整列或LP系数。Root后继必须用真正的dispatcher/validator/完整支持来源继续对接，缺项保持Unsupported/Incomplete。

## 八个源码用例的独立手核

原 completion solver对合成chain每个非末状态只允许Refine，最终状态只允许Emit；正质量所有后继均可完成才返回动作。ExpectedValue的概率1（或两个同值1/2）与零charge保持0.8，故这些用例不依赖近tie排序。chain32有33state、budget33、horizon32，其37026 table cells与35904 edge-work低于原帽。

| 用例 | successful new | 预期成功事件 |
| --- | ---: | ---: |
| readonly plan |1|0|
| single begin |1|1|
| two refine+emit |1|6|
| rejected calls不抹费用 |1|3|
| indeterminate stop |1|2|
| +0/−0与不同context |3|0|
| horizon32 |1|66|
| one realized branch |1|4|
| 合计 |10|82|

错误snapshot、错误version、不支持后继、错误task emission均保留旧错误且不append成功；此前成功begin的charge和pending仍在。链上相邻after/before与真实owner tail吻合；Indeterminate stop之后plan返回Stopped。+0/−0的canonical原字不同、相同model不同context的序列化相同；固定Digest实现下的具体hash断言仍由实际Rust资格执行核验，本审不把哈希声明当已跑测试。

最大horizon用例末尾再begin返回Sealed，不追加第67项。一支实际观察的用例即使Sealed仍缺反事实支持和公共信息认证。所有8项是source期望，不是实测通过。

## 后续实际门

原模块路径/reexports与本片字段可见性在所读源中相接，Cargo/BUILD无新增改动。未认证编译器、隔离checkout、全部依赖或执行请求；execution_ready=false保持。实际Rust编译/8用例、内存与宿主费用仍由Root独立绑定并派发，不能借旧Python40/40或旧物理H代替。
