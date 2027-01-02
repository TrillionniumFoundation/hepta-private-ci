# ACT 既存输出分解与 v8 规则桥：固定描述性审计

## 对象与解释纠正

本次不执行任何神经网络算子，不产生或修改参数，也不选择新尺度、阈值、行或样本。输入是已经完成且已保存的五个固定表示各 42 行输出，以及原合格 Torch 2.11.0+cpu 的 RAW 42 行输出。五个表示仍完整报告，不根据结果筛选。32 个 TRAIN 和 10 个历史行均已消费，不能作为新泛化验证。

新完整证据是 pocket4 的 `candidate.json`（219353 字节、SHA256 `4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9`）。用四段同版本只读字节获取后重组，全规范记录除 candidate_id 字段的摘要等于原 `8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a`；其 adapter 摘要精确等于已有实际 94a8a227… 字节。本次只读该 manifest 与已有 adapter，不重新加载模型。

该当前候选的 objective 是 v8。旧安装配置中的 v1 不等于当前候选实际选择的目标。候选记录独立 ACT 优化阶段 40 个已闭合、正确/错误各 20 个样本、80 步，冻结训练温度 T=2688.9150390625。此处读取的是历史执行记录；本次未重做这些训练或原闭合观测资格。

必须追加解释纠正：先前冻结诊断的“raw argmax 全 ACT”仍是原始输出的真实事实。实际 v8 研究接口另外按固定训练温度计算概率并使用成本阈值，不能把 raw argmax 当成该接口的建议。不能把研究接口建议等同生产交易行为。本审计不会重写旧冻结结果，也不会借新规则声称旧表示实验取得能力提升。

## 精确存储字分解

任意有限 F32 字可精确写成整数 n 乘 2^-149。对每行使用已经保存的 `BASE_ACT2`、`OUTER2`、`CURRENT_ACT2` 两个通道：

- b = BASE_ACT2[0] − BASE_ACT2[1]，基座读出 margin。
- a = OUTER2[0] − OUTER2[1]，已经计算并存储的 rank1 读出分支 margin。
- m = CURRENT_ACT2[0] − CURRENT_ACT2[1]，最终存储输出 margin。
- e = m − b − a，最终两通道加法所留存的精确残差。
- d = m − b，实际最终存储 margin 改变量。

因此 m=b+a+e 是逐行整数恒等式。a 已包含当次 A·H 与 B 的实际 F32 计算；本次不重新计算它们。该分解说明实际路径上哪个已存分支贡献多少，**不是逐参数干预因果实验**。Z、H、INNER 只复核完整字节 SHA，不对它们做矩阵或激活运算，也不把分解冒称 source49 或 exact-real 神经前向。

每个表示分别给 TRAIN、OLD_HISTORICAL、ALL_SEEN 的各分量最小/最大/平均、正负零数，|a|/|b|（b=0 单列）、基座到当前 raw first-index argmax 交叉表、与原 current-RAW PRICE 正确性的交叉表。正确性是旧诊断固定的代理目标，**不是 ACT 原闭合训练中的冻结父模型正确性**，不重新生成标签。

## 真实 v8 分支与仅 RAW 的固定规则桥

静态源码链为 `resident_predict.predict` → `resident_training_v2.action_inference` → `resident_action_v2_research.v2_action_inference`。v8 使 v7/v6/v5 路径开启，选择的 training_policy 为 v8，进而 v2 布尔条件成立。候选与计划还须绑定原 calibration/profile_id。

在此分支，源码首先要求有限的两通道浮点 logits 和有效冻结 profile。对 admitted 的当前 profile，转为 float64，按 |z0−z1|>10T 标记 OOD；用 softmax(z/T) 的第0通道概率。研究建议在概率 >=5/6 时为 RESEARCH_ONLY_ACT_CANDIDATE，否则为 ESCALATE_RESEARCH_ONLY。OOD 覆盖为 ESCALATE_OOD_ACTION_LOGIT_SHIFT，未 admitted 则为无支持的 ESCALATE。这个函数没有额外 mask、概率裁剪或 raw argmax 门；上游 PRICE mask 不是这个两通道输出的 action mask。

本次不调用 torch、softmax、exp、log，也不证明其后端误差。对既有 RAW 输出的精确 dyadic margin 只检查两个充分谓词：

1. 2m<3T。
2. |m|<10T。

前者给出理想数域中的 sigmoid(m/T)<5/6；后者严格处于源码 OOD 边界内。两者为真时，可证明在该源码对应的理想数学规则下应 ESCALATE。若任一不成立，完整记录 `not proved`；不改阈值，也不调用新数值函数补求结果。这是充分谓词，不把谓词未通过当成实际 ACT 或 OOD。

纯有理证明 log5>3/2：e 的前四项之和是 8/3；从1/4!起的后续项比例不大于1/5，并从更后项严格小于，所以尾和严格小于5/96。故 e<87/32<11/4，而 (11/4)^3=1331/64<25，于是 e^(3/2)<5。程序只校验这些有理关系，不求指数。

上述检查对 EXPLICIT_NUMPY_RAW 和 QUALIFIED_TORCH_RAW 各42行并列。后一组完整绑定 capture 结果 b597f8bc…、既存 CURRENT_ACT2 字节 9e9dae02…、原 provider149151638/v1 的身份收据及同 adapter94a8…、同42原始 row IDs。不会重新执行旧 Kaggle capture 或 UNKNOWN ACT 任务，也不把 Py3.13/Torch2.11 的输出等同 pocket4 原 PyTorch2.13/ROCm7.14 的实际推理重放。

## 训练结构范围

实际 resident P64 rank1 模块只改变 ACT 最后一层的前64个隐藏通道，公式是 base(h)+B(A h[:64])。A 是1×64、B是2×1；W1、两层 bias、其余192隐藏列均冻结。所有2379可训练参数还包括 PRICE 适配器，不能说全部2379都是 ACT。

候选 `changed_by_tensor` 中 A=35、B=2 是该训练程序初始化到结束的记录。父 artifact 没有 ACT adapter；其 `action_adapter_validation.actual_factor_changed_counts.A` 明确为 null。因此 A=35 不能称为相对父 artifact 的独立因子变化验证。B 零初始化使父 ACT 有效增量为零；对最终有效矩阵的原记录验证与缺失父 A 因子身份是两个问题。

v8 的独立 ACT 阶段只交给 AdamW 参数名含 `.act_head.` 且以 `.A`/`.B` 结尾的参数；PRICE 参数关闭梯度，并检查其字不变。训练标签来自闭合观测中冻结父模型 PRICE argmax 是否等于实际 target_class，正确为0、错误为1。每对一正一负，loss=.1*CE(logits/T,target)，沿用预冻结T。源码没有依据 ACT 自身输出反向造标签。

在理想 CE 数学域，单样本损失对该行 margin 的导数是 .1/T*(sigmoid(m/T)−y_correct)；实际两样本 CE 使用 mean reduction，每行导数还除以2，其绝对值因此不超过 .1/(2T)，原较松上界 .1/T 仍有效。这个界不等于参数梯度界：隐藏激活及 rank1 因子可放大链式导数，不能只凭 T 大就宣称训练无效。相对有效父矩阵的 per-layer/global 范数门及实际存储字分解必须分别考察。

本次不独立审阅原40个观测的全部预测/结果原始文件，不能把 manifest 的标签计数当成新的数据真值资格。当前42行正确率也不能用于判断40行父模型训练标签反了。

## 固定预算与证据

单次 child 最多3CPU/10wall，owner+waited child 合计最多5CPU，owner从模块入口到完整输出校验、归档和哈希最多15wall。20wall只是紧急 watchdog，超过15wall必失败。清理只向本次创建的 Popen 进程组发送信号，最多3wall，清理发生或失败均不接受。系统没有可用 procfs family 枚举；科学子程序已静态审计仅用 stdlib、不创建进程；不声称运行时任意后代完整隔离。

成功收据包含全部210行分解、全部84行规则谓词、全部预定聚合与完整成本。异常、预算超限、输入/源/身份不一致均保留原始输出并失败；不重试。owner全部重大验证和归档在计费快照前，仅最终小收据序列化/回读/打印/解释器退出明确在快照后。

本轮严格为固定结果描述和既存规则审计，0新forward、0backward、0模型修改、0新样本、0fresh128使用、0阈值拟合、0尺度搜索。仍不产生可部署修复或 NDU/经济收益证明。
