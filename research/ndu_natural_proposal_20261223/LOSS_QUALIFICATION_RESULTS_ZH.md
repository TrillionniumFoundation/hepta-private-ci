# 首次真实损失资格与独立审计结果

## 结论与下一步

冻结的 `qualify-only` 候选已在 HeptaRuntime 的 Colab 路径单次执行成功，完整原件收取后，首次独立数值审计和51文件完成门均通过。现在已生成绑定真实执行、完整收件和独立审计的损失准入文件，可以构建既定的能力训练候选。本次参数更新为0，evaluation payload读取为0。

这一结论对应 [`INDEPENDENT_AUDIT_SUMMARY.json`](evidence/cloud_qualification_first/INDEPENDENT_AUDIT_SUMMARY.json) 与 [`LOSS_ADMISSION.json`](evidence/cloud_qualification_first/LOSS_ADMISSION.json)。原资格任务仅提交一次，模型、损失、阈值、32步计划及独立reader没有依据本次结果修改。

## 数值核查

| 对象 | 原始规模与核查结果 | 证明范围 |
| --- | --- | --- |
| 标量与批量文本头 | 38行，625,024个logit元素；全部原数组及逐行身份核对，通过；从保存logits独立重算argmax/EOS输出 | 对保存数据的独立核查；没有重新执行Torch forward |
| F32/F64梯度比较 | 两个完整梯度块，共279,616坐标，沿用原始阈值通过 | 独立检查保存的两组梯度；没有重算未保存的F64 logits或autograd |
| 有限差分 | 8方向、32个原始目标值；方向与扰动参数身份重算，最大FD误差 `2.4407171162615926e-12` | 检查原目标值与完整方向；没有重新执行原目标函数或未保存的softplus分支 |
| 方向内积 | 最大重算差 `4.336808689942018e-18`，在逐项预定误差内 | 独立算术检查 |
| 解析fixture | 4个标量公式值、3个梯度坐标，容差 `2e-14`，通过 | 完整解析fixture梯度未保存；全梯度hash与padding为零仍是原执行观察 |
| Adam算术 | 2个活动坐标、6步F32合成更新，预期字及保存hash全部一致 | 独立重建合成预期字；没有再次执行Torch更新 |
| 输入特征 | 38行；最大F32误差0，F64误差 `1.3877787807814457e-17` | 分别在 `2.384185791015625e-7` 与 `1.7763568394002505e-15` 原误差内；不声称同库tanh指令回放 |

完整检查逐项保存原阈值、方向误差和原件身份，未用四舍五入后的摘要代替判定。资格包保留8个数值数组。对神经计算未再次执行的部分，摘要中的布尔字段继续保留明确范围。

## 原模型、输入与输出关系

独立reader核对全部47个内嵌producer/source文件、21个原core文件和295个bank文件的身份，核对执行前后不变。原core合计182,756字节；bank合计2,766,359字节。训练分区有72次实际语义文件访问，evaluation分区为0；单个初始实际batch包含8棵输出树，冻结的文本损失位置共152个。

初始827,147参数checkpoint的SHA为 `a20597953b27e4a501612dcc1d159ef64d82b5b0d37b9b352a14ff3d73bc134d`，与冻结计划一致。原种子抽样、初始隐藏态和未保存的神经张量未由独立reader重新执行；保留的完整参数、公共状态、标签来源及真实编码输出得到核查。旧b86的纯读取组件被绑定复用，本次通过属于新a16 reader，不重标为旧b86完整流程通过。

## 完整原件与一次执行

原科学ZIP为17,655,817字节，373个唯一成员、17,574,215个成员原始字节，SHA为 `f843c4d72ef657c980c20e9d54336f4fc031d964264d0032bf5bb222dc29f419`。24个ZIP分片加4个元数据文件和2份日志，共30个native原件、17,663,921字节。root将重建ZIP的24个切片与native清单逐项核对，并将普通collect返回的28文件加2日志与完整清单核对。

ROG的两个不同私有目录各保存完整副本；均检查完整SHA、ZIP成员与CRC。它们位于同一主机，保全并不具有独立主机故障域。完整控制原件另有266成员私有包，首次拒绝、readback与传输记录保留。原科学ZIP通过111个固定范围块无损转回本地，整体SHA一致。见[执行回执](evidence/cloud_qualification_first/CLOUD_EXECUTION_RECEIPT.json)、[收件回执](evidence/cloud_qualification_first/COLLECTION_RECEIPT.json)、[传输回执](evidence/cloud_qualification_first/TRANSFER_RECEIPT.json)及[控制原件保全回执](evidence/cloud_qualification_first/CONTROL_RETENTION_PUBLIC_DERIVED.json)。

首次独立审计进程exit 0，墙钟约11.886秒；独立完成门进程exit 0，约0.117秒。全部51个审计文件共638,690字节，所有名字和文件内容已核对；完成后的terminal为118,832字节，SHA为 `aede7a5c86932edde697e7a1ea68835c2e91e03918445b021291ac885a1c72cb`。内容处理中间记录继续保留其原来的未完成标记，准入引用最终terminal。

root实际准入文件为1,710字节，SHA为 `e713993635811f39f6cf6b3db08a9dbfb57fbb7717fb76677051d77b008d8410`。它绑定原科学ZIP、最终terminal、新reader、原core、环境、bank、初始checkpoint、固定资格项数和零更新。准入是从上述原件派生的收口记录，不冒充provider签发的执行回执。

## 时间、警告与资源状态

provider记录的payload边界约19.566秒；ENTRY开始到科学执行及postchecks约18.011秒，不含最终打包；资格数值部分约1.098秒。进程累计CPU约12.528秒，RSS高水位500,699,136字节。这些边界不同，不能互相替代，也不是训练加速对照。

provider stderr有454字节，包含原core在参数有限性／盒约束检查中将 `requires_grad=True` 张量转为标量的PyTorch警告。原文完整保留；公开渲染仅替换一处私有运行目录前缀，其他字节不变，见[原stdout](evidence/cloud_qualification_first/provider_stdout.original.txt)、[公开stderr](evidence/cloud_qualification_first/provider_stderr.public_rendered.txt)及[变换记录](evidence/cloud_qualification_first/PUBLIC_LOG_DERIVATION.json)。独立审计和完成门各自的stderr为空，这不意味着provider stderr为空。

普通collect只调用一次。科学执行成功，原件完整；其后的资源释放返回 `FIXED_RUNTIME_NOT_FOUND`，路由状态仍为 `RELEASE_PENDING`。同一request的一次只读观察保留了该状态，没有重复提交科学作业或重复执行release。本次完整收件和数值通过不改写释放状态。

## 保持原能力训练方案

真实准入后构建 `capability-train` 候选。训练只用原训练8个context；先按原152个冻结位置运行32步文本头Adam，完整评估第8、32步实际输出，采用第一个满足预定严格门的候选，不按结果重新挑最优步数。没有候选通过则保持baseline；通过后按原计划运行两步联合shadow更新，并保留两步完整实际输出与首次通过的选择记录。

本次关闭损失资格、完整收件与新独立reader在真实资格原件上的接线子项。实际文本恢复、输入依赖、跨模态收益、共享策略可实现性、一般递归NDU和全模型HIA执行仍各自需要真实证据；后续结果包括失败情况均继续保留。
