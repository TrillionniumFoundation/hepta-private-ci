# 五列方向：唯一实际结果的独立 saved-data 同行审阅

结论：本次读取的实际原件关系一致，所审范围没有发现新增完整性或计数阻断。接受范围是固定八组合成精确方向资格的原件闭包，**不是**真实 shared-W 梯度、实际 high-dimensional Gram、硬质量提升或训练收敛。

## 独立读取范围

实际 job `1a2bcc97c3a-49c7-8c55`，host ai395，真实 `/usr/bin/python3.14`，原正常请求 120s / 256MiB / 1CPU / nice15。完整 request、START、STATUS、LOGS 的同 job/argv/cwd/key 与成功终态核同；原 stdout87 B、stderr0 B，完整EOF及durable字段成立，无自动重试。

完整 232148 B 原 ZIP，SHA `aefb59fec94c1b65989972a13cf74ff489f34235c7394c8073964828e4dc7805`。全部7成员 SHA、CRC、EOF 与原 receipt 成员表一致；receipt 是关闭后另存的原件，不声称被同一ZIP自包含。归档中的 RESULT/PROCESS 与另外保存的原字相同。完整 MF `cc146158…`、36成员现场全字与 before/after 相同。

全部282条 journal 逐行解析、保留原始类型tag、验证全行canonical bytes、INDEX sequence/offset/label/bytes/SHA及最终EOF。所有有理分子/分母原十进制字符串都完整且约分规范；F64只解码用于格式和有限性核查，无候选求值。

19个公开请求均按固定顺序出现，13个完整成功返回与对应内部返回原字相等；6个预期异常与内部完整failure的 type/message一致且先保全后外层处理。最后输入bits拒绝的实际类型是 `AlgebraLimit`，其固定源 AST 明确继承 `ValueError`，所以不是预期类型不符。20个 producer check均有保存值与true；最后 matrix_counts 中checks=19是该check自增之前的原值，最终RESULT为20，二者没有矛盾。

本 reader 的 11116 项只是保存数据、类型、身份和引用核对，其中大量为单个Fraction/tuple格式检查，不能当作11116个科学实验。唯一一次该 saved-only reader exit0；没有导入候选模块、没有重新算Gram/求QP/枚举面/F32 cast/模型/native/目标。

## 保存结果的含义

- D01：保存的 equal blend J斜率为−3/5；凸包返回系数9/17、8/17和五个1/17斜率。这支持此构造中“等权混合不保证J方向”的既定反例。
- D02：保存的零凸包值与J严格/H弱QP并存。固定1/16步的H_T反例说明一阶弱可行不是有限步非线性可行。
- D03：返回锥上的一阶stationary及原阻断乘子；不是任意神经参数化或真实终端的全局最优证明。
- D04：原 `HOLD_NO_KKT_FACE` 保留，另一真实返回给正Farkas证据；不能把单独HOLD等同不可行。
- D05/D06：非零余量不允许任意缩放，原返回区分最小范数及半径可行/不可行。均只针对固定线性化问题。
- D07：已保存的严格Gram区间、零word变化和符号翻转三种关系分别保留；`external_error_bound_verified_here`、`cast_executed`、`rounding_origin_verified` 均没有被本审阅改成true。这不是新IEEE更新实测。
- D08：float、非对称、非PSD、负半径、非有限F32词、位数过门共六个拒绝完整保留，没有删去失败记录使矩阵看似成功。

上述是读取已有返回的解释，不是本审阅重做这些数学求值。完整公共返回投影在SAVED_FINDINGS.json，原全journal另保留；候选逻辑的独立全文源peer沿repo已封收据，本片不重复冒认新的完整源级数值审。

## 实际资源与边界

原receipt elapsed为0.31048708298476413秒；原PROCESS user0.053432/system0.01474秒、RSS23780（Linux原ru_maxrss单位）。只报告本次实际观测，不外推到大维Gram或同点NDU训练。source/protocol、原正常、所有原件和本读回完整输入pins均在本包中明确索引。Root仍独占后续实际科学执行。
