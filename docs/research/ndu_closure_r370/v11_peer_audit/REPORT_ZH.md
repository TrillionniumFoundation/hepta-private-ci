# R370 joint-law v1.1：独立 saved-only 算术审计原件

## 结论与边界

本次独立审计实际执行一次，726 项检查全部通过，退出码 0。审计只读取已经完成的 v1.1 保存产物，未导入或重放候选，未调用 native forward/backward、训练、优化器、采样、数值求根或 provider。四件审计源码与十二件固定输入在执行前后逐字节不变。

原始 v1 / v1.1 的执行方式仍为 local_provisional_fallback；normal_provider_qualification_complete=false。本文不以本地参考算术通过替代正常 provider 资格，也不把流程回执当成独立数学验证。

## 原始工作和冻结顺序

Root 完成的原始批次包括 v1 的 17090 项检查、v1 saved verifier 的 20827 项检查，以及 v1.1 的 419 项检查。本文的 726 项是独立审计新增计数，与这些原始计数分别保存，不合并成单一科学通过数。

审计前先封存四件源码/输入清单，然后建立不可变完整包，全文读回相等后才执行唯一一次 saved-only 审计：

| 文件 | Git blob | SHA256 |
| --- | --- | --- |
| audit_math.py | ea9a72ac1af6f3f331a737fd7499b1dab1cb49f1 | a8cface5de871ee04c9b5a1143647184411ce646c7386c88ee9a8e8c4d74f33f |
| VERIFY_SAVED.py | 5eea34509864edf7813f9f5b9d35d651c13c082e | b193c73ce6723f9a35c8053236d4f8c90a0975a399ce01aaa0869d41aa5bca26 |
| RUN_SAVED_OWNER.py | 25ec9b8f668fd9ac556b04080d54cbf55d7a657f | 7b62709f8a4eaa34cbdfd72a327a7426ff3183e72c57949cd035096bb65d5c8a |
| INPUT_PINS.json | 70dda167c95ee41cf7eab0d365f7e4e42a890982 | 52f3690497eeedc45ab4b478009fdceb9a5aaab87c1b80262c38b07b5b0b7178 |

预冻结完整包为 6abb4fc7298fe2e9f6f943e9f9340f021024f31e，22736 字节，SHA256 0e38854e0761492a59e6ae1320b4fd14bb5754ce17ea49c4dd71f4c60432bce4。

原 v1.1 SOURCE_ONLY 完整包为 63202577cce1dd9dc7c24add112f6a1d239a41cd，43905 字节，SHA256 fbc3972ce369468d58b966b63c9044a5fbbc1153c5af1cbf2fe8f07428a5fd59；该包原始 SOURCE_ONLY 状态不回写。后来的实际执行和本文独立审计是单独原件。

## 独立核验内容

审计从闭式有理公式重新构造 C04 的 gate 值、三维一/二阶 jets，并与保存值逐项比较。它直接核验两个端点的八个 joint atoms、十六个 latent components、完整 posterior 的一/二阶项、输出协方差、portfolio 多项式、符号 NDU 和梯度区间。这里的重新构造是已固定保存数据的代数核对，没有运行原候选或生成新实验菜单。

六组预冻结 link-bound 输入分别按旧界与新界公式独立核对；审计没有把有限点检查提升为全区间上确界证明。统一界仍依赖已审阅 ADDENDUM A1–A15 的解析证明和明确的冻结条件。

原始 419 行 CHECKS 均独立清点，其真假值、编号和预期统计相接；不是仅相信原 SUMMARY 的 pass 字段。完整 source identity、实际输入身份以及本次执行前后身份也逐项核验。原始进程/provider 来源与耗时只作为回执证据，不列为独立数学结论。

## C04 的精确结论

固定 t 从 1/4 改到 33/128，步长 1/128；最优固定-law portfolio 为 (1/2,1/2)。对 beta>0 为唯一最优；beta=0 时所有 portfolio 的均值相同，不宣称唯一。

| 量 | 精确有理值 |
| --- | --- |
| 均值增量 | 1982/1117281 |
| 方差增量 | -272346620/1248316832961 |
| 方向全段曲率上界 L | 611/128 |
| 保存的梯度估计 | 8215/35937 |
| 梯度误差半径 | 31/35937 |
| 基点风险根式平方 | 40165/34848 |
| 真梯度的有理/根式系数 | [248/1089, 1984/1325445] |
| S23 严格改善下界 | 7461085/4567597056 |

均值严格升高且方差严格下降，故 beta>=0 的 NDU 严格改善，不需要数值 sqrt。该误差半径来自根式倒数的区间，并非训练 critic residual。此次 prescribed update 是固定有限参考 law 的一次参数改动，不是 native head 更新，更不是模型训练或动态 STOP 策略优化。

## 实际 saved-only 执行

本次 owner 回执记录耗时 0.12715875401045196 秒，wall limit 120 秒、CPU limit 120 秒、RAM limit 1073741824 字节，returncode=0、error=null。这些资源字段是 owner 回执观察，完整 stdout/stderr 均保存。

AUDIT_REPORT.json 为 4099 字节，SHA256 2c65121e763ad17667775add2362cdc3dba56ddce73aa3fdce4e9d8e4c0a1c9d。
AUDIT_CHECKS.jsonl 为 82658 字节，SHA256 0e95d010272b2438c67188c3a1260836cfaf6235785f6092828ef6aaebaa9ecb。
OWNER_RECEIPT.json 为 1636 字节，SHA256 bd2f38b9059fe3b4e879b1f78a420b0ba46c8e0365300c3180d111a4ccfecc2d。

## 尚未闭合的目标

1. 正常 provider 资格仍未闭合，本地实际结果明确保留临时回退来源。
2. 有限共同 latent 模型是新定义的受控 joint law，不能从八个边缘 law 唯一恢复真实多模态联合生成过程。
3. C04 是固定参考改善例；native 90 维 head 的实际参数更新、浮点端点桥和真实保存结果须另行资格。
4. 固定 payoff、冻结 feature 的 head 子空间证明不能替代全 encoder、body、recursive continuation、STOP/first-passage 的完整信用分配。
5. 有限检查支持已运行的菜单；全区间界、全参数域断言必须继续由解析前件和实现合同提供。

## 交付保存原则

公开科学包包含完整审计源码、完整原 v1.1 科学产物、完整 726 行审计输出和本报告。Root 私有 JOINT_RECEIPT / LOCAL_OWNER_RECEIPT / manifest / join 原文不复制到公开包；保留其固定哈希与只含必要标量的 PUBLIC_PROVENANCE.json。所有原始文件保持不变。
