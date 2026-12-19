# 实际多模态树单步 affine Rust 回归候选

## 唯一源码变化

固定读取 b889f76b87b32d1c1eb54622ad3952f77552381b / tree ffaec6ac1670588a20573ef720101f9459d7b1c4。
只在 codex-rs/hepta-ndu/src/affine_yz_step_shadow_tests.rs 追加一个 66 行测试。
前像 6df6f0eb023c7aa87d05ca60d83fa4a977a1f288，后像 d46dbf15278330df6e77e51725106a6a51cc8109；原 424 行和 11 个测试逐字不动。
生产核 1504ec8113fdb711c79f2dd6a654448e18d07fd4、lib、Cargo、旧 gate 均无变化。
新叶为 affine_yz_saved_multimodal_tree_step_matches_fraction_reference。

## 原件与数值

fixture Git ad257a203710731b422a64b3d0a70ceaff65a77f。
它固定 train_initial/tree_00（P06_02），profile3/node1/action0，未按 eval 或最好结果选择。
原树 71420 B / SHA a14e05473e0608bef2d0a8962622ddb8980962d571aac5845e8b9d2f104a9033，已从完整 Q1 ZIP 对应成员重新读字节核同。
实际 reference JSONL 2120332 B / SHA ae213454191cee12d9c08eca8e479303328e03729c2318a947ac530e8cb2c225。
第114行原448 B / SHA cd48ceed62f0944f00114dae7ac9472d7f54e63167fa551632f788fa94854d7e，已独立本地只读取回与 fixture 逐字段核同。
两 continuation 原 Q32 区间分别 [1568222288,1568222289]、[1759961899,1759961900]；保持 W 的负、正顺序。
p=32768/65536、W=±8192/65536、beta=65536/65536、kappa=16384/65536，dt=15625 微秒。
两右端费用各 Q32 268435456（1/16），新左费与 running rate 为0；不重复此前 root 的费用。
测试直接调用现有 evaluate_affine_yz_step_shadow_v1，不在测试内重新实现 Fraction reference 或读取训练源码。
完整 U=[1377134837,1377134839]、mean_net=[1395656637,1395656639]、Z=[766958440,766958448] 作为独立保存端点深比较。
原点两原子余项精确为0，但区间依赖可扩大：只要求两个余项区间均包含0，不要求零宽。
四误差上界仍 None，authority 仍 DENY_ALL。
测试 helper 的 history/context/Measured 仅构造算术 framing；不认证真实 owner、时钟、critic、费用或 latent law。

## 验证与后续工程门

本候选仅文本/哈希/原 JSON 字段/正反 patch 核，未 AST/编译/Rust/模型/H/CI 执行。
当前根 AGENTS faa57cc0db48123e1011f1eb47692cd3bbbcfc3a 已读；三个祖先 nested AGENTS 在该 ref 正常404。
已有 pretty_assertions 依赖正常 Cargo 原文确认；不增加依赖、build-time include、输入 fixture 文件或公开API。
ROOT 应用后才填写真实新 source/tree 与实际父提交作为 format base；现 CI plan 的这些值均 null。
一次 whole codex-hepta-ndu：原37必需＋此1叶，原1200/600/120与2040共享窗口、45/36分钟不增。
原 protected_lines 全文与原保护路径保留；不删除旧测试，不使用测试过滤，不把旧176成功算作新叶通过。
正常 test→scoped fix→fmt 后按完整实际 receipt/ZIP/JUnit/保护门验收；实际总 case 数待原件，不预填成功。

## ROOT 指出的参数注释勘误

原26c候选及f311数值peer漏报7处数值位置参数注释。按实际FixedQ32::from_raw(raw: i64)与AGENTS规则，仅新叶7调用补/*raw*/；旧候选/peer保存历史。来源3c2674dce405fd20f254f5f1816654aae99d7c13已正常固定ref取回，数值、原424行、断言、门和预算不变。
