# 持有费用的真实部署：等待逆序消失，完整费用仍有负结果

## 冻结源码恢复入口

本阶段的嵌套源码树已从当前 checkout 归入固定 Git 历史，避免 Windows checkout 的路径长度失败。原文件逐项的 Git 对象、字节数、SHA256 和完整目录树身份保存在 [冻结源码索引说明](../../../source-snapshots/README.md)。以下原研究结论、freeze、执行回执和旧公共包路径保持其历史含义；独有源码也可恢复。

在仓库根目录执行（目标必须是 checkout 外尚不存在的短目录）：

```bash
python3 scripts/hepta_research_snapshots.py export \
  --snapshot holding-deployment-v1 --destination /tmp/holding-deployment-v1 --fetch
```

Windows 可将 `/tmp/` 换成已存在的 `C:/hs/`。`--fetch` 仅在对象缺失时拉取索引固定提交，不切换或改写当前源码。导出的目录对应下表旧前缀的内部内容；原相对 import 与冻结字节均不变。

| 快照 | 原目录前缀 |
|---|---|
| `holding-deployment-v1` | `frozen_repo` |

复现或复核时用导出目录替换原源码根路径；实际运行仍需原合同中的私有输入与资格二进制。源码身份核验可独立执行 `python3 scripts/hepta_research_snapshots.py verify --fetch`，任何缺失或不匹配均直接报错。

本阶段完成三个固定 MAC 预算下九种预声明策略的全部 27 条真实轨迹。三个 native 策略通过原数值门，实际均没有相邻 WAIT-A 逆序；然而计入规划费用后，三个档的 native 都严格输给至少一个固定基线。资格通过不代表 native 必须获胜，全部负结果保留。

唯一科学作业为 HeptaRuntime ROG `1a2c2b94371-49c7-18313`，权威终态 succeeded、退出码 0。原 QUALIFICATION.json 为 224,813 字节，SHA-256 `88c880a350bff7656de2445d50bd05c3b63dbfc3c904e96be75d661d3c382897`。科学树耗时 34.856002902 秒，driver 到归档完成耗时 35.162084292 秒。所有后续审阅仅读取原件，没有新增模型/native 调用。

## 固定目标与比较

九种策略为 native_ndu、六种文字/图像/语音 priority 排序、greedy_completion_per_remaining_mac、all_wait。三个预算为 1,000,000、1,300,000、1,610,000 Dense Linear MAC，其他三轴预算和 80 次 owner 操作硬帽不变。三个历史输入和预算已成为开发观察，不能称为新持出泛化证据。

新目标在每个服务 slot 的开始进度 p 收 dispatch + h(p) + c(a)，WAIT 的动作增量价格为 0。h(p) 是所有尚未完成声明阶段的整数权重之和，包含当前预算无法完成的阶段；每阶段权重为 ceil(exact(delta) × exact(rho) × c_j) + 256 tick。初始 h 为 5,856,052 tick；每 CU 为 10^10 tick。setup 和终端 cleanup 不另收 h。持有费用是声明偏好，不是物理成本、实测耗时或自然质量。

固定 binary64 参数为 delta=1、rho=.02、lambda=.005、beta=.1、M=4、R=.02，时域 36，generation gap 门仍为 1e-8。每条 modeled edge 是单一确定后继，方差为 0；非线性 logcosh 项并不构成非零条件随机风险的实验。

holding_exchange V2 的交换证明要求共同成功路径、相同后继和核、无新信息、交换合法以及开始状态收费。足够的整数余量排除了满足 generation 数值门的相邻 WAIT-A 逆序；该证明没有将 generation 最优性扩张为包含规划费用的完整最优性。

全部 27 条预声明轨迹完成后，才构造三个独立离线审计图。根的九条边分别收一次 setup_fee=10000000+实际部署 completed_operations tick，基线 W=0；后继使用各策略已经提交的 36 个实际 slot 与终值。审计本身的工作与墙钟单列，不反馈控制动作或部署 setup。

以下为原生向外区间的完整值差 native−baseline，直接保留原浮点端点。负的上界意味着基线严格更好。

| MAC预算 | 最优观察到的固定基线 | 完整值差区间 | native最终进度(文字/图像/语音) |
|---|---|---|---|
| 1000000 | priority_text_speech_image | [-0.00005293713644372034, -0.000052937136319708415] | (0, 0, 2) |
| 1300000 | priority_speech_text_image | [-0.00020338703151306928, -0.00020338703143296663] | (0, 2, 2) |
| 1610000 | priority_image_text_speech | [-0.000512773069759387, -0.0005127730697051246] | (32, 2, 0) |

三个档中 native 分别胜过 5/3/4 个固定基线，同时输给 3/5/4 个固定基线。所有 24 个两两比较、generation 值和完整值均在原始报告中。本表最佳基线是结果描述，没有据此另选策略重新运行。

三个部署 native 工作量为 538,776 / 2,071,356 / 5,423,842；三个离线审计另产生 465,246 / 465,966 / 466,442。完整六套 stdin/stdout/stderr、真实墙钟与限额回执均保留。这些工作量和预先声明的 CU 费用不能替代实测硬件时间或自然质量。

## 全部物理工作与故障

| 范围 | 实测 Dense MAC | 模型根调用 | 事件 |
|---|---:|---:|---:|
| 27条实际策略 | 26,725,376 | 174 | 1,889 |
| 原模型直接运行参考 | 2,532,864 | 20 | 171 |
| 已准入故障夹具 | 0 | 1 | 28 |
| 实验总计 | 29,258,240 | 195 | 2,088 |

故障发生在图像模型第一次 Linear 运算前。owner 保留已扣报价 254,464 MAC、一次调用、28事件，累计三个操作，并将控制器/图像置为 failed。254,464 是账本预留/扣账，不能冒称已经完成的实测 MAC；实际 Linear MAC 为 0，一次模型根调用和 28事件确已发生。再次尝试被拒绝、meter 不再增加，没有退款或再次调用模型。该失败不属于成功有限图的 27 策略值比较。

16 个错误 native 输出探针全部拒绝，覆盖目标/输入绑定、截断、越权、工作帽和最优值与选中策略区间矛盾。探针不调用模型；正常数值返回也不授予执行权限，真实动作仍须 owner 准入。

独立审阅核完 972 slots、8,105 edges、六次 native、43包源、11原始与staged输入、三个ZIP CRC和成员。28份私有 snapshot 只核字节 hash，没有反序列化或重新运行。公开数值失败、全部策略表现和原 PROGRESS.jsonl 完整保留。

## 冻结、资源与证据

科学源冻结为 `b370b5474971156159e179f919f38ad3096fc3f0783ce7cd7fb7484c97167276`，运行冻结 `b0067c7823b80d7bf6e322186bb19cfc4e3e3c1794a707a33f9c2221ee3ae31f`，实际入口 `4904b19bb2b65eea73c4368be02ce946133920ea5c42315860b21e74310ff8c0`。继承来源、新目标、精确修改差异均保留，未覆盖旧 completion/holding 数学结果。

实际 Python3.12.3、PyTorch2.9.1+cpu，两实际CPU affinity、Torch2/interop1，单进程AS2GiB。driver在模型前核验真实cgroup整树2GiB和自身PID membership。单进程最大RSS366,496KiB不能称整树实测峰值。科学树240s、外层600s、每次native内部30s/10^7工作单位及host45s均未放宽；原生ELF为23,645,016字节、SHA `ca7ae31b490aa7e9cde54610768b0a061e97208f978778df01f3949c871e5321`。

该原样ELF超出正式私有Colab单文件4MiB上限，且已安装profile没有本阶段要求的cgroup约束，因此使用既授权ROG后备。兼容性证据与取消的可用性观察照实保留，不称作云端科学执行。独立OS driver和已资格subreaper确认所有后代静止后才读取、hash和归档。

frozen_repo/ 保存43件实际包输入一份并维持导入布局。actual/ 保留完整QUAL、27条EXECUTION、6套native表、离线比较、故障与日志。六份较大GRAPH、原ZIP及ELF留ROG，RETENTION_INDEX.json给精确路径/字节/SHA。execution/、transport/、routing/、review/保留生命周期、资源和独审；私有权重、原文、Tensor、数据库及私有ZIP内容不进入Git。

没有训练、视频或新语义质量测量。这是三个历史独立请求的声明完成度/持有偏好研究。本次推进了实际新目标、扣账与部署验证，同时完整保留规划费用不利；不能据此宣称随机联合风险、连续高维NDU、自然质量优势或正式生产策略已经闭合。
