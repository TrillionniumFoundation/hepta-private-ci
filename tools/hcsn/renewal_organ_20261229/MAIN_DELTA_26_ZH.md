# 主线 26 个增量与 Direct Stem 正式修复

范围从 [adb081b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/adb081b28a1daa46552f022510e37db7a520270b) 至 [2d7c12b](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b)。补充[上一批](MAIN_DELTA_42_ZH.md)。GitHub 比较为直系前进 26 个提交。[147 个变动路径](main_delta_26.json)含 144 个新增、3 个修改。145 个不同对象共 4,344,474 字节。逐件核过 Git 字节身份、UTF-8、28 个 Python 语法树、86 个 JSON 和两份 JSONL 中 51 行，未见格式异常。按区间计数不并入固定历史清册。

## B01

[上游公开材料](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/research/ndu_portfolio_continuation_20261229/natural_inputs/direct_stem_compatibility_v1)发布两个 profile 的处理边界。当前实现逐字冻结 stable gap，旧 v1 仅可按历史档案核验。program、consumer、native 导入和独立的 profile 模块进入正式入口。清单检查、归档读完和可运行资格严格分开。此前[研究分支独立修正](VERSION_MATRIX_ZH.md)的编译器身份并不自动等于正式编译器。

[独立核验](results/main_public_64.json)按固定 Git 提交取齐全部 64 个公开成员，包括 44 个公开原件、12 个正式源和 8 个原有依赖。每个条目核对字节数、文件 SHA256 和 Git 对象，全部一致。复核紧凑表所指完整资格文件及其计数。父进程 3 份加载回执，子进程 1 份，每份 37212 标量。该次上游运行有 6 次前向、25 项拒绝、0 次原生数值调用。未取得 142 个私有成员。不能把上游作业重算成我们的独立运行，也不能据此声称大规格或早期载荷可以直接加载。

## 有限状态 jump NDU

[新理论包](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/2d7c12b29d5f1149c3ee8d6d7517c1d68ad3498b/research/ndu_portfolio_continuation_20261229/finite_state_jump_ndu_v1)的 V2 文件首页仍写 V1 待审。目录 README 和审阅材料说明了后续审阅。复核时需按对象而非页眉定位。定理限定有限可见状态、给定跳率、动作与充分状态。非负风险强度乘盒宽不超过 1，且折现严强于 log cosh 系数。相应比较与收缩结论不能直接应用到任意传感输入。若把每次重写、回滚或查询费作为随机跳转附加量，方差需要重新展开。理论包明确仍无数值资格。

有本地完整 Git 历史时运行 `python3 -I -B main_delta_26.py REPO`。在指定目标快照运行 `python3 -I -B main_check_b01.py SNAPSHOT`，核验器只读取公开仓库映射路径，忽略回执中原机器的本地目录字段。
