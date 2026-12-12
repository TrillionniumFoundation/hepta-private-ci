# ACT 存储输出审计与 v8 解释勘误

## 结论

本轮没有运行神经网络、训练、softmax 或修改参数。对既存 210 行输出的精确二进制有理数分解确认：P64 rank-one ACT 适配器只给极大的正基座 margin 加了一个小的负修正，210 行 raw argmax 全部保持类别 0。与此同时，真实 current candidate 的 v8 推理规则并不直接用这个 raw argmax：它使用冻结温度 T=2688.9150390625 和 ACT 概率阈值 5/6。既存 qualified Torch RAW42 与显式 NumPy RAW42 分别全部满足充分不等式 2m<3T 及 |m|<10T，所以理想源码规则均为 ESCALATE。

这是对原报告解释范围的追加纠正。原有 raw argmax、代理成本和五种表示实验数值不被改写；它们不再被解释为真实 v8 研究建议，更不能被解释为生产交易行为。本轮没有实际执行 Torch softmax，也没有证明该后端的完整舍入误差，因此明确使用“理想源码规则”表述。

## 一、实际模型、训练与推理调用链

完整 candidate 文件 SHA256 为 4e394fc98e2cce78629ca38f024b403f9fbcf236f5c521167a1dd6861e0ca6a9；其去除 candidate_id 后的规范 JSON 哈希精确等于 8fe51f354c8a75001b0948c3588cab7d62dcb54c90f932f32e7bf9eb1505bf5a。实际 adapter SHA256 为 94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0。温度 profile ID 为 dde97cdc565f3e5b976fb4c2768a7dd15ea678dd0faa8dbba1520160912f82ed。

完整 resident 源码显示，v8 调度到 v2 action inference，并先要求有限二分类 logits、匹配的冻结 profile 和 admission。其规则使用 float64 logits 与训练温度；|m|>10T 进入 OOD 路径；其余已准入行仅当 softmax(z/T)[0]>=5/6 时建议 ACT。未准入行建议 ESCALATE。源中没有以 raw argmax 再次覆盖此规则的分支。这是一条研究建议链，不是交易执行授权。

ACT 训练标签由冻结父模型 PRICE argmax 是否等于真实类别生成：正确为 0（ACT），错误为 1（ESCALATE）。当前源码路由没有发现这两个标签反转。实际冻结训练收据记载 40 行平衡闭合样本、80 个 ACT optimizer steps。该标签对象不同于原 42 行诊断采用的当前 raw PRICE 正确性，也不同于后处理后的 calibrated PRICE 正确性。我们没有重新验证全部 40 行数据真值，不能把 source routing 审查扩大成完整标签审计。

实际 ACT 训练只允许最后 ACT 线性层 P64 的 rank-one A/B 更新，基座第一仿射层、bias 和其余 192 个隐藏坐标冻结。66 个 ACT 因子参数形成 128 个有效矩阵坐标；2379 是包括 PRICE 参数的总训练白名单数量。父 artifact 没有 ACT A，所以 A 的 35 个变化只是初始化到最终阶段的历史记录，不能称为相对父 artifact 的独立 A 差异验证。

ACT 目标含 .1*CE(logits/T,target)，实际两行 batch 默认求平均。对单个样本未平均损失，若 y_ACT=1[target_class=0]，margin 导数为 .1/T*(sigmoid(m/T)-y_ACT)；两行均值中的对应项再除 2。固定 T 使这条 loss 对 logits 的梯度尺度很小，但这只是源码目标的尺度分析，不能单独证明训练失败或替代实际任务质量比较。

## 二、精确分解的定义和观察

令 BASE、OUTER、CURRENT 是已经保存的 F32 两类输出。全部按精确 dyadic 数读取，定义 b=BASE0-BASE1，a=OUTER0-OUTER1，m=CURRENT0-CURRENT1，e=m-b-a。e 单列最后浮点加法及存储导致的 residual，不把它隐藏在 adapter 贡献里。每一行均验证 m=b+a+e。

五种表示各含相同的 42 条既往已消费行。下表全部引用原固定审计输出，没有挑选输入或候选。

| 表示 | 基座平均 margin b | adapter 平均贡献 a | 当前平均 margin m | 最大绝对 adapter/base 比 | raw argmax 改变 |
| --- | ---: | ---: | ---: | ---: | ---: |
| RAW | 2627.585260300409 | -2.822616633915 | 2624.762645903088 | 0.001075655382 | 0/42 |
| COMPACT | 2706.959164574033 | -2.908462399528 | 2704.050711495536 | 0.001075582519 | 0/42 |
| COMPACT pooled + RAW confidence | 2706.960649762835 | -2.908461758069 | 2704.052196684338 | 0.001075582278 | 0/42 |
| RAW pooled /128 | 20.532463709513 | -0.021860780150 | 20.510603087289 | 0.001065682559 | 0/42 |
| COMPACT pooled /128 + RAW confidence | 21.161179383596 | -0.022528266667 | 21.138651098524 | 0.001065520450 | 0/42 |

完整聚合同时保留 TRAIN32、既往历史10、全部42的最小/最大/平均/正负计数、base→current action 表、代理正确性与成本、最终加法 residual。每行原值另存在完整私有证据包，安全发布副本不包含输入、权重或逐行输出。

这些数字是固定分支输出的描述，不是独立干预单个权重得到的因果效应。五种表示没有形成可部署权重编辑：其中输入 dyadic 缩放可在满足输入与权重缩放都精确可存储的前提下编译为 dense W1 编辑，但 W1(D-I) 一般不是 rank one；COMPACT 提示变化更不能等同单个线性权重变换。本轮没有运行这类编译。

## 三、已存 RAW42 的 v8 理想规则桥

对于二分类理想 softmax，p(ACT)=sigmoid(m/T)。证明 2m<3T 即给出 m/T<3/2，而 log(5)>3/2，所以 p(ACT)<5/6。后一个不等式由纯有理级数界得到：e<8/3+5/96=87/32<11/4，且 (11/4)^3<25。另精确检查 |m|<10T 排除该源码 OOD 分支。

| 已存数值 profile | 固定检查行 | 充分 ACT 阈值之下 | OOD 范围内 | 理想源码 ESCALATE | 到 3T/2 的最小 margin 余量 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原 qualified Torch RAW | 42 | 42 | 42 | 42 | 1314.8798828125 |
| 本轮前序显式 NumPy RAW | 42 | 42 | 42 | 42 | 1314.8797607421875 |

这里不生成 softmax 值，不重新选择温度，不拟合任何阈值。qualified Torch capture 的模型、adapter、42 row identity 和原 provider capture 绑定均复核。两套输出的具体分数存在舍入差别，但这个固定充分谓词的结论一致。

## 四、对原 ACT 表示报告的勘误

原 210 行实验中的“全部 raw argmax ACT、代理总成本 123，常量 ESCALATE 对照成本 21”是在明确当前 RAW PRICE 正确性标签下的原始头分数诊断。数字仍成立。新发现的实际 v8 温度推理规则意味着，不能从这些 raw argmax 直接断言现存 v8 研究策略在这 42 行全部 ACT。更不能将 proxy loss、NLL、Brier 或正确性代理写成真实 NDU 或经济收益。

现有 frozen-v8 理想规则的结论在这些 RAW 行上等同常量 ESCALATE。它没有显示逐行分辨能力提升；我们不会把全 ESCALATE、拟合唯一正确样本或一次阈值翻转包装成通用能力改善。真正的后续端到端评价必须同时绑定 PRICE 校准、ACT 标签来源、冻结温度、admission/OOD 与任务成本。

## 五、失败与完整成本

第一次已批准审计因 /tmp 写满而 ENOSPC 退出。七个输出文件均为零字节，完整 RESULT 和成本收据都不存在；CPU 未知，不能补零。原 tool 返回 exit 1、等待墙时约 0.17797158 秒只是外部等待观察，不是完整过程成本。原失败源、协议、零字节文件、记录和哈希完整封存。

本次是明确批准的基础设施恢复 attempt 2：科学源码 SHA 92543d3931cc744cb3eb95dc569eca0784b78d425c23fa69faa444f9297168a4 和 42 输入逐字不变，只换新工作盘输出目录并增加实际 st_dev=65040、>=2GiB 可用容量检查与 1MiB 失败收据预留。完整成本含预检、预留分配/readback/fsync、子进程、验证、全部哈希/归档与预留释放。

恢复本身耗费 waited child 0.163286 CPU 秒，owner 0.104101 CPU 秒，合计 0.267387 CPU 秒，完整 owner 墙时 0.26260336700215703 秒。该数值不含未知的首次失败 CPU，也不含前序 210 行 head 计算的 4.070823 CPU 秒。不能宣称完整研究总成本已经全部已知。

恢复输出固定 210 行精确 margin、84 行理想规则、168 个固定谓词；NN/softmax/backward/参数编辑/新目标/新数据/阈值搜索全部为 0。实际 RESULT SHA 为 36304409e632fc0c6a291833d04fb90735d768899ca51e2ea560b6b729e68bca。完整出处、全部失败和单行证据留在私有完整包，安全包仅包含自有审计源码、聚合结果与身份摘要。
