# 显式期望路径 MAC 不增：源码与预注册交付

当前交付只完成保存源的静态方法论推导、精确代数内核及后续试验预注册。
没有新模型、反向、NPZ 成员提取、LP 求解、interval 或端点评价，也没有新成本向量的数值结果。
不能据原三个成本增加的接受点宣称所有方向均不可行；须先形成新 c 并核精确 LP 证书。

推荐读取顺序：

1. METHOD_ZH.md：实际 q+ 成本恒等式、显式锚定参考梯度、量化界与 LP 双证书。
2. PREREGISTRATION_ZH.md：固定输入/角色、有限候选、原四门加 MAC 门、全部失败及独立资源预算。
3. INPUT_BINDINGS.json、PLAN.json：已保存输入身份、48 archive 字节范围及 dispatch_ready=false 的明确缺口。
4. source/exact_cost.py：只依赖标准库的保存字值参考梯度和整数成本差内核。
5. source/direction_certificate.py：精确 primal/dual、零最优与正 margin 不可行证书核对。
6. source/candidate_gate.py：同原 baseline 一次舍入、真实偏移资格和五个实际内门。
7. BOUNDARY_PLAN.json：未来合成资格类别，未运行，不将类别数量冒充测试通过数。

三个 source 文件只做 AST 语法读取，没有 import 或函数执行。
需要后续补齐有界输入 adapter、确定 LP solver、新 runner/registry、合成资格与根审阅方向 freeze，才可唯一派发新科学任务。
原 74 源、原失败 H 以及已修复保存结果检查器均不修改。
PRIVATE_PROVENANCE 中保存原完整 cost/transfer 工具回包，不属于可发表文件。
SOURCE_MANIFEST.json 和 PATCH_GROUPS.json 提供完整公开字节身份与小于 500 行的分组建议。
