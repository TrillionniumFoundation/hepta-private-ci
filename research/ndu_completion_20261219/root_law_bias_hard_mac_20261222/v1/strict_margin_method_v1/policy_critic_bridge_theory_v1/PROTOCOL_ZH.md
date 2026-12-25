# 十一个有限有理例子的执行协议

状态 SOURCE ONLY；当前批仅写源、AST/JSON 静态解析、原字节身份和归档回读。根代理发表完整源并另行授权后，才可执行 REQUEST.json 的唯一有限数学请求。本次 source freeze 不触发该请求。

## 固定对象

- policy_bridge_examples.py：十一例固定算术与二状态矩阵，详见 ALGEBRA_PLAN.json。无真实 seed、NPZ、梯度、Hessian、LP、模型、端点、Native 或旧 Rust tests。
- run_examples.py：唯一新入口；仅复用 [S9] 原有 bounded Exact/身份读取工具，绝不调用其旧 main 或旧例。
- 所有声明输入为预定小有理数或两个语义状态标签；ID 例不计算/伪造实际 Native digest。
- 原 Native、参考 solver、理论文件与旧结果全部只读；本批不新建通用图框架或部署控制器。

## 唯一拟议请求与预算

REQUEST.json 的 argv 最后一项由根替换为本批实际 SOURCE_MANIFEST SHA，源文件不因此修改。每次请求绑定同一源/外部原件/运行时身份，使用固定唯一 key；先发表/完整回读与根授权，失败或 UNKNOWN 不重放。

H：30 秒、256 MiB、CPU 100%；程序从 START 起 20 秒，每个 checked Fraction 和末端源/运行时回读及 stdout flush 后核 deadline。输入为固定 11 例，最大 2 个控制状态、2 个结局、4 个完整 toy 政策表。Fraction 返回值上限 256 bits，最多 100000 次 checked；不是宣称每个 GCD/比较/CPU 操作均被计数。既有 Exact.report 保留其明确 scope。没有扩大既有 helper 上限。

stdout JSON ≤1 MiB。程序不写实验目录或共享源；根保存完整 stdout/stderr、H request/status、双 EOF、费用与结果。该请求不自动启动其他工作、旧例或真实 endpoint。

## 结果与失败语义

每例完成后才追加 completed 记录；active 保留正在进行的例名。任何异常产生 passed=false、失败类型/消息/traceback 与已完成记录；没有完成的例子不是已拒绝/已通过。

入口完整核 source manifest、全部源清单、外部原件与冻结 Python/stdlib 身份，成功前反读，最终 flush 后再次核同一 20 秒 deadline。即使已打印 passed=true，只有实际 H exit0、output_complete、output_durable、terminal_publication_confirmed 与两路 EOF 同时成立，才可声明这次有限检查成功。晚期 deadline 失败必须保留实际非零，不能拿先前 stdout 当终态通过。

不从 toy 通过数推断实际全图覆盖率、真实 bridge 误差或五门结果。正 κ/合格字值、指定训练根五门、有限图政策改善、有限问题最优、总体/连续提升是不同结论，分别保留状态。

## 预定核点

包含局部输入/总体混合冲突、坏后继和未访问 critic、含 Z 的非比较及 L>1、旧残差放大、风险权重误当物理概率、严格子节点未传到根、两轮有限贪心，以及新增的 T*hatV 零残差误充旧 Vπ、跨 policy ID/行序错误。所有预期值先写入 plan，执行后不按结果改案例或阈值。

## 本批源冻结费用

FREEZE_WRITER.py 仅解析 Python AST、解析 JSON、核绑定字节、写新独占目录并归档逐字反读；不 import 新源或执行任何数学例。其实际 H 与公开结果摘要另行交付，原始含 nonce 的 H 原件仅存私有证据目录。数学请求仍为未执行，源码冻结 H 不能冒充数学 H。
