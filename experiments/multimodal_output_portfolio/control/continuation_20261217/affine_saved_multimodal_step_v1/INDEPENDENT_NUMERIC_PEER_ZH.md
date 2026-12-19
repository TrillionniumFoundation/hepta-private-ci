# 实际 H2 树 affine 单步 Rust 回归：独立静态复核

结论：在下列已读范围内无静态阻断；没有运行 Rust、AST、原 reference、模型或 H，也没有改 ref。
本轮审包 efe890ffb2f20f78591fa1ac7dc405f6dc8db272；唯一后像 tests 26c070e32de16920f925885c1e9db7178e2b32c7。

## 原字与阅读范围

完整新增66行、原 request/digest helper、合同及未就绪 CI plan 已读；既有424行通过前缀 Git/SHA/字节数对照保留为6df6f0eb023c7aa87d05ca60d83fa4a977a1f288。
完整单hunk PATCH 与 append delta 一致，新源490行、旧11叶不变，仅新增 affine_yz_saved_multimodal_tree_step_matches_fraction_reference。
生产核1504ec8113fdb711c79f2dd6a654448e18d07fd4的请求/receipt类型、moment检查、U/Z/余项出口沿此前全文审阅并复读相关段。lib/Cargo/当前分支身份本轮未另做仓库 fresh 查询，不替代作者来源账。

## 实际数值与类型

fixture ad257a203710731b422a64b3d0a70ceaff65a77f来自独立保存数据复核 dfc94f47cebda69cdb0b8026162f7bd4121cd6d4；原JSONL第114行448B重新取Git并核SHA cd48ceed62f0944f00114dae7ac9472d7f54e63167fa551632f788fa94854d7e。
位置固定为 train_initial/tree0/profile3/node1/action0；本次不按输出优劣选例，也未重评媒体内容。
p=1/2、W=±1/8的精确均值为0、方差1/64；15625us同dt，beta=1、kappa=1/4属于既有域。
两个continuation区间分别[1568222288,1568222289]和[1759961899,1759961900]，右费均为268435456个Q32单位。左费/r为0，不重复root启动费。
令x端点先扣右费。U原Q32端点按(31*x_minus+33*x_plus)/65外向取整，得[1377134837,1377134839]；mean为[1395656637,1395656639]。
Z=4*(x_plus−x_minus)，负W翻转区间端点，得[766958440,766958448]。这些端点与保存原行及新assert一致。
两点真值的正交余项为0；native区间依赖可以扩大，因此仅检查两余项均包含0是准确范围，不要求零宽。
Rust的innovation向量推断i32、FixedQ32::from_raw端点推断i64；所有常量在域内。receipt无Drop，tuple移动z后读取其它未移动字段是合法的部分移动结构；未冒称已编译。
四项连续/离散/critic/owner误差仍None，authority仍DENY_ALL。Measured与digest在本测试是数值framing，不授予真实owner、时钟或费用证据。

## 后续门边界

NEXT_WHOLE_NDU_PLAN明确ready=false且source/tree/base/actual为null，待ROOT实际应用后冻结；38个唯一required为原37加新1。
只允许此tests路径后处理，whole crate无过滤，原1200/600/120与2040窗口及保护函数不变；旧176个已过测试不覆盖新增叶。
独立27条文字/身份/固定有理数检查：50169283a901114555f5540f469a788328f06ed4。没有新增候选执行或数值实验。
