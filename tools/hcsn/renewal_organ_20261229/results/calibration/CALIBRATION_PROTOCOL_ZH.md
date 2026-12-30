# 有理数校准检查预案与主仓变动

审计从 ecbec8d2 到 [9acbef0c](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/9acbef0c7fe035da85d398b96eb98e8d5bed498c)，新增 17 项。以 [文件清单](calibration_sources.json) 中每项的 Git 对象、字节数和 SHA256 为准。这些属于新的主仓变动，未计入固定历史分母。原稿是 source-only，核对过文字不意味着已通过运行。

[检查程序](calibration_trial.py)只对给定 [V2 源码](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/9acbef0c7fe035da85d398b96eb98e8d5bed498c/research/ndu_portfolio_continuation_20261229/source_drafts_v1/rational_calibration_v2/rational_calibration_v2.py) 的固定字节执行。预先列明 480 个半径输入、6 个人工补全预期和 29 个应拒绝输入。验证二进位对数相邻整数、自然对数外上界、根号相邻网格与截断、100 位十进制独立比较、条件标志和异常类型。实际执行若有失败应完整报告。用单个隔离 Python 进程运行 `python3 -I -B calibration_trial.py PATH_TO_PINNED_MODULE`。没有运行回执时只能称为已编写。

独立扩展将用整数算术验证经验补全集及其总变差邻域的最远距离和最坏得分，包含只有一个类别、全部缺失和空观测。以维数 1 至 4、分母 1 至 6 的全部部分计数、完整预测分布、同网格半径逐项枚举。另检验最大 16 类的子集算法。候选模块不提供以下保证，扩展不以候选输出当真值。训练数据只作敏感性测算，不声明抽样成员已确认、条件律稳定、访问可预测或独立留出通过。
