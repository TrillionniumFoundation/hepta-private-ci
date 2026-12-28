# 原图接线与尚未实现的执行边界

本目录的纯函数为静读建议，未导入、未执行。没有normal request、候选运行器或科学授权。原V1R2源不改。

| 原数据/入口 | 新函数消费方式 | 必须保留的原义 |
|---|---|---|
| model.forward的21 node metadata | 只取remaining>0的root及四个child | 原DFS插入序保留；新纯接口用path查找，不改变原图 |
| 每decision原96词 | feature=off+6:28；sigmoid=33:38；prior=48:53 | 直接原字，不能用重新forward值或合成policy |
| model.metrics的21条paths | tag S、aS、ab映射完整decision steps | root Stop一次actor；forced terminal无新actor |
| metrics.path_words | 每path四词中log_probability为第1、float(exact net)第2 | 用原net常量和完整log path，保持原Fraction fee+整net转换 |
| 原NDU row reverse/aggregate | 原样计算J梯度 | 不以固定Q梯度替代future policy/value链 |
| 新row_gradient返回 | 保留alpha/beta/path bars/每node bars/115词gradient | 所有共享节点累加，不只root；softmax分母两路保留 |
| 新hard context | 以原48个row H调用原aggregate逻辑 | posterior来自hard H，不得误用NDU posterior；context fee已在row net中 |
| feasible_direction | 默认M=I，同一正缩放，两个step | 不做分block二次归一化、不对candidate坐标clip |
| saved_value_gate | 原件闭合后再调用 | 只检查保存值谓词；不是source/完整性/真实CE区间准入器 |

未来adapter必须验证row_id、arm、theta原词/owner SHA、每node graph原件、path真实tag/长度和terminal-fee表身份；任何缺项拒绝，不能凭passed flag构造。当前nodes/paths为明确的纯Python primitive接口，不能直接把JSON list丢进原tuple字段再假称ABI不变。正式adapter应保留原类型，并构造新的具名派生view；新view与原件的逐项绑定本包尚未实现。

## 原件与失败前缀

新候选生成、full forward、J/H context、两种gradient和gate都必须先记录完整request，再记录实际return或exception，完成durable readback后才科学断言。已完成prefix在异常/截止时保留；失败候选不得删去。最终接受状态、当前owner、H0、J0及所有已执行候选一起保存。HOLD不是failed science；执行/保全失败与“数值门拒绝候选”分型。

完整训练owner冻结后才运行新validation before/after及两个固定baseline；原validation48行已曝光，不纳入新model选择。新progress建议的六个count排列只描述未物化输入，实际安装/矩阵hash/行序需要后续独立冻结。

## 数值资格和资源尚缺

两固定FD方向、两目标、同四个endpoint batch必须在一次新资格中全留，不反复挑方向/调epsilon。误差应报告中心差分与保存analytic差以及声明的finite-step/truncation/rounding范围，不将经验passed当通用导数证明。源码当前没有给strict derivative bound或interval evaluator。

最多13,954个列出的科学原语是静态设计上限；完整调用labels、snapshot总数、payload上限和终结器需由实际runner闭合。旧540秒/31MiB限制不能默认继承。不得以删原typed词、重复引用冒充fresh forward、取消fsync或放松完整性门解决预算。父子CPU/AS、绝对closing deadline、完整stdout/stderr与失败归档均待正式source-only outer评审。
