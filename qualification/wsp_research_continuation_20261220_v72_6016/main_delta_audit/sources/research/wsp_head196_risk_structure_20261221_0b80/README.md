# 原 196 参数的风险表达边界与 F64 终点阈值证明

本项仅为数学和固定源码静态推导，未执行新的 Actor、真实世界 DP/PMF、拟合或云请求。真实 305 图的 Colab preflight 仍是 UNKNOWN；本结果不替代该实验。

## 核心结论

原四维 head 的三个 Continuation Q 和一个 belief logit 共 196 参数。硬编码 STOP=0、两个提交分数互为相反数，所以任何权重编辑都不能产生正间隔 STOP。保留条件概率语义时，也不能以 belief 单头实现任意风险偏好。

固定 eta/lambda 下，真实二元支付给相对 STOP 的提交效用 `±A(2p−1)−rho`。一个解析共同风险偏移 `gamma=rho/A` 足以表达终点弃权，但 Continuation 必须使用相同的风险 Bellman 语义。已有 X[3] 为 charges，不代表 Owner 浮点累计与规范 Fraction 累计已经绑定。

对任意可表示 binary64 p，下侧严格比较使用阈值向上舍入，上侧严格比较使用阈值向下舍入。这保留精确目标在 binary64 格点上的动作和 STOP tie，不自动等价于逐步 F64 效用算术。

## 文件

- `HEAD196_RISK_CONTROL_MATHEMATICS_ZH.md`：效用、结构限制、Continuation 兼容式、现有 head 的线性可行性和最小额外控制。
- `F64_TERMINAL_THRESHOLD_STATIC_REVIEW_ZH.md`：严格比较舍入方向、范围、负零和原字验证边界。
- `SOURCE_IDENTITY.json`：原源码完整 SHA、固定 Git 提交和路径。
- `PREPARATION_RECORD.json`：仅静态工作的范围及措辞修订。

Library 私有包另含三份原字源码，供离线逐行审阅；它不是可执行模型或完整实验闭包。Git 的固定源码链接和本地 SHA 对应。没有在本项中导入或运行这些原源码。
