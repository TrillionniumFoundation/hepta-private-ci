# 有限代数复核计划：当前 SOURCE ONLY

## 输入与成果范围

数学正文已给出子空间投影、完整共同零 dual、单新增方向、root-primary、15支撑枚举与物理实现边界的证明。
CASES.json 的 12 个矩阵只含四行、一或两个控制坐标，系数为小有理数。
预定检查给定 primal/dual 的确切同值，不重新优化实际三 seed 的方向。
每矩阵枚举四个 dual 变量的15个非空支撑，共180次固定线性系统尝试。
四个额外检查分别是凸组合保留零 dual、欧氏投影越过 infinity 盒、共享 encoder pullback，以及离开子空间后方向导数不足以决定实际预测。

最后一项只检查正文手推 RN-even 位移之后的确切有理等式；不声称本脚本执行了主机 F64 舍入。
critical-cone 的旧数值例子不重跑；无梯度、Hessian、模型、真实 LP 或端点评价。

## 未来唯一请求

根审阅、发布及全文/normal-ref 回读之后才可决定是否执行。
REQUEST_TEMPLATE.json 当前 authorized=false；只允许根填实际 SOURCE_MANIFEST_SHA256。
唯一 key：ndu-strict-margin-subspace-algebra-282018167c22-v1。
H30秒、128MiB、CPU100%、nice10；程序实际截止20秒。
使用 /usr/bin/python3.14 -I -S -B；拒绝优化模式、额外参数与未登记 loader 环境。
来源完整清单和已有 runtime 清单必须前后相等；没有 Cargo、旧测试、模型或任何子进程。

本脚本只写标准输出，由实际 H 保存持久完整日志，不新建科学输出目录或改来源。
输出上限1MiB；程序退出前及 stdout flush 后再次核截止，早先 passed=true 不替代真实 H exit0。
单个受检 Fraction 最多256bit、整次最多100000次显式受检返回值。
小常量、复制、符号/绝对值、比较和解释器内部工作不混记为受检乘加次数；真实 wall/CPU另报。
这些小矩阵上限不替代 strict03 对真实参考的16384bit/20000角色上限。

## 成功与失败

只有全部12个矩阵与4项恒等式完成、来源/runtime首末相等、实际H0/三终态/双EOF，才称该有限代数复核完成。
任何异常保留已经完成的矩阵、部分计数和首个结构化错误；不能改成数学 κ=0。
UNKNOWN只读同一job，不换key重放，不自增预算。
即便全部通过，也只验证这些固定代数例子；不代表新增参数已实现、实际导数正确、连续到q+误差闭合或真实五门通过。

## source freeze 自身

仅写本文、计划、源程序和绑定；做AST/JSON、字节身份及归档反读。
不会 import 或执行 check_examples.py，也不会执行其中的支撑枚举。
现有 Native、三个实际参考、strict03、三 seed driver 和旧实验目录都不修改。
