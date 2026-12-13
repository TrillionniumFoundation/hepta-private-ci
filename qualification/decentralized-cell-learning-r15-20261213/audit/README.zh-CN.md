# 两仓分支头与源码核查

纽约时间 2026 年 12 月 13 日约 03:10 与 03:49，各冻结一次两个远端当时可见的全部分支头。两次主线都为 [Hepta 98a3f57](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/98a3f57d140d50f3c5d6f75b666c196f5c54443a) 与 [Chain 59bd6ae](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88)。后一次已包括本研究分支 cc4c844 时点。后续发布按独立 Git 树和远端读回核验。没有修改其他分支。分支数字是快照，不承诺远端其后不变。

|项目|Hepta 第一次|Hepta 第二次|Chain 第一次|Chain 第二次|
|---|---:|---:|---:|---:|
|可见分支|6,882|6,741|192|192|
|提交|6,702|6,563|190|190|
|不同根树|6,660|6,521|190|190|
|递归树对象|80,560|79,885|8,367|8,368|
|文件跨引用出现次数|94,934,665|93,608,303|8,179,699|8,179,711|
|文件对象|234,312|234,556|43,538|43,550|
|重读并核验内容|103,440|103,358|13,528|13,534|
|核验字节数|2,114,237,326|2,110,598,120|429,064,032|429,132,833|
|主线已读路径 / 全路径|12,531 / 12,531|12,531 / 12,531|12,331 / 41,834|12,331 / 41,834|

[原始口径](../../decentralized-cell-learning-r14-20261213/audit/scan.py) 使用首个路径的源码、Markdown、TOML 等后缀，加 Hepta 主干全部文件与 Chain 主干 evidence 以外文件。遍历每个不同分支头和每个目录树，重建 Git 对象号。对选出的文件逐个读字节，计算内容 SHA-256 及按对象号排序的总摘要。选集之外的大型证据、归档及非主线二进制只登记对象号。没有逐行人工审查全部版本、编译所有分支或重演全部链历史。关键词命中只用于定位。两次数量不能相加当作不同对象数。

第一次相对 R14，Hepta 新增 1、消失 22、改指 4。第二次相对第一次，新增 6、消失 147、改指 5。Chain 两次各改指一个 HIA 分支。两次完整清单在本目录与 [updated](updated)。[progress.py](progress.py) 从 R14 历史登记生成 [57 项验收表](obligations.csv)。16 项沿用原局部验收，11 项已有独立部件，17 项协议、7 项集成、6 项科学问题仍开放。新证明按附加条件单列，不把它们改写成全系统验收。

## 影响本研究的变化

- [Cell R10](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/15bcef428334d8af90779463bf1aab84e7480193/research/cell-r10/hia) 的编译器源包已用于本轮 14 个新 HIA 动作程序。[R11 架构](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb3acf03aff8efcac2bc9240f9a9c3c8c0b669bd/research/cell-r11/architecture.md) 仍以 DecisionCell、执行记录、状态所有权和可追踪反馈为基础。[R11 原生回放](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cb3acf03aff8efcac2bc9240f9a9c3c8c0b669bd/research/cell-r11/native_stream/README.zh-CN.md) 在预定七角色中核验硬路由。该事实没有证明角色会自发分化。
- [Chain d2de7e45](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/d2de7e45588d84ba578d341eca3c53f19f5fd764/hia/platform/worker_ingress_flush_update/README.md) 将请求入队后的 22 字段更新变成纯 HIA 候选操作。原读取、保存和事务仍由外围负责。[cd269c1](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/cd269c1a2bec55c784a05e18c4673f8712e52206/hia/qualification/worker-ingress-private-v2-20261213) 增加静态归属核对。PoUW 的开发账本和联合检查仍以 c8cdaf30 固定候选运行，与这些变化分开。
- 本轮通过 HeptaRuntime 的 evaluate 入口分别评估 Colab CPU 和 Kaggle CPU。两者都返回 ACCOUNT_CONFIGURATION_UNAVAILABLE。R11 的云端结果有独立请求与样本，未用作本轮执行记录。未创建周期任务、后台续研或新 Mac Codex 任务。新实验运行于当前 Linux CPU，缺少 Rust 工具链，未运行整仓 Rust 构建。

## 复验

在父目录含名为 hepta、chain 的 Git 副本时，用 Python 运行本目录 refresh.py 或 latest.py，分别传 hepta 或 chain。脚本会按冻结清单重新计算同名报告，应在副本中执行。须已持有清单全部提交树对象，缺失的选中 blob 会尝试经 origin 取回。已消失的旧分支若被上游回收，可能无法从新克隆取得。Git 原始对象、第三方完整仓库与外部训练环境没有打包发布。
