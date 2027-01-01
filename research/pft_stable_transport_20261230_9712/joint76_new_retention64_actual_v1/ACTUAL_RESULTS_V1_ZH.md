# 原冻结新 64 输入：全局头候选保持失败，完整实验已收取

## 主要结果

原请求 pft971240-joint76-retention64-colab-v1 经正常 HeptaRuntime Colab 完成：128/128 次配对真实模型前向、1792 个输入位置全部返回并验证。科学终态为 completed_negative。原严格保护门为 0/64，完整词表 argmax 保持为 63/64，两条件合取为 0/64。父模型完整 76 个参数字段逐位恢复，源码和输入前后身份不变。

这给出一个明确的有限实例结论：旧 native88 上通过的同一全局 lm_head 编辑，对这组预先固定的新输入没有保持原 1/5000 的三行分数容差。运行成功与行为门通过分别记录。没有重调权重、半径、阈值或候选，也没有为得到正结果重复执行。

[完整原科学 JSON](../retention64_gate_inputs_v1/original/RETENTION64_RESULTS.json)、[原 OUTER receipt](../retention64_gate_inputs_v1/original/OUTER_RECEIPT.json)、[原 OPERATOR_RESULT](OPERATOR_RESULT.json)、[正常收取记录](NORMAL_COLLECTION_PUBLIC_V1.json)及[Root 原记录一致性核查](ROOT_POSTCHECK_V1.json)保留了上述证据。

## 固定模型、输入与原门限

模型为固定提交的 EleutherAI/pythia-14m，checkpoint 28143920 B，SHA256 116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1。词表50304，末层hidden维度128；F32、CPU、单线程、batch1、eager attention、无cache。只替换原 lm_head 的0、2502、4797三行，候选1536 B，SHA256 3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7。其余参数字段不变。

新64文本为8类各8条。完整token化、decode及逐字roundtrip各64次通过；对原240条记录、76个不同prefix的排重通过。文本在看到本轮新输出前冻结，设计时已知过去的候选结果；它们不是随机IID抽样，也不证明与预训练语料无关。准确输入见[原 RETENTION_INPUTS](../retention64_gate_inputs_v1/original/RETENTION_INPUTS.json)。

科学source freeze为8c3bf01919004ae859b3d190ecc7acc236f7d66163768ccd0586fc2e2b19e1fe；正常运输源127974 B，SHA256 8a8282de407e2045bff5e0cd7702fefd50a4d38f317c62ad65184942e70b0220。普通600秒、1GiB work、32MiB artifact profile身份ae67f2071ef73784efbfd9ffdff3e5a8c36cdbcda4095247412ae3c14525d1cc不变。

保持合同要求：同输入父/候选hidden逐字相同，全部未编辑输出坐标逐字相同，三行最大绝对变化不超过1/5000，完整词表首个最大值的argmax不变。前两项完整性检查64/64通过；后两项才是行为判断。

## 数值结果

| 指标 | 原结果 |
| --- | ---: |
| 严格三行保护 ≤1/5000 | 0/64 |
| 完整词表argmax保持 | 63/64 |
| 两条件共同通过 | 0/64 |
| 逐样本最大变化的最小值 | 5302037/8388608，约0.632052064 |
| 逐样本最大变化的最大值 | 46120997/4194304，约10.996102571 |
| 原近似KL均值 | 0.025261490567808347 |
| 原近似KL中位数 | 0.0009122714953327699 |
| 原近似KL最大值 | 1.0175934332295307 |
| 原近似KL最小值 | 0.0000004878811479327929 |

最小变化样本ret64_06_01，最大变化样本ret64_01_07；唯一argmax变化为ret64_01_04，候选argmax为2502，其最大变化5214687/524288，约9.946226120。[逐项原分数读数](../retention64_gate_inputs_v1/actual_r1/EXACT_METRIC_READOUT_V1.json)用原有理数字段比较，没有重跑logits或KL。

八类中每类严格保护均0/8；household的argmax保持7/8，其余七类8/8。严格门失败不能改写为所有文字行为都已失败；argmax大多保持也不能替代明确约定的分数保护门。

KL方向为父分布到候选分布，使用完整词表的F64稳定logsumexp实测。没有KL验收门，也没有严格实数区间；原未截断的数值全部保留。指数输入6438912个、128批，64个KL和128次标量log，未发生记录到的exp下溢。此处只引用原输出，Root没有重算这些超越函数。

## 完整执行与成本

| 范围 | CPU | wall | 峰值RSS |
| --- | ---: | ---: | ---: |
| 科学child，完整wait4，含最终结果写入与退出 | 19.858634 s | 25.214707424 s | 579588 KiB |
| outer自身，截止其最终receipt前 | user1.298390 + system0.264828 s | 25.793539818 s | 112688 KiB |
| transport自身，截止最终receipt前 | user1.605941 + system0.327180 s | 28.699640191 s | 112688 KiB |

outer与transport的自身费用有重叠，不可相加成独立作业；完整科学child费用单列。native call wall25.804405585秒也不是child wall的另一个独立阶段。provider服务CPU、物理网络报头/TLS/DNS、货币费用及最终transport receipt序列化未被计为已知。

一次config、一次model init、一次F32 CPU转换、一次safetensors读取、一次strict state load；0 optimizer/BP、0新solve、0新RNE、0旧前向重放、0自动重试。4项固定输入各取一次，应用层body合计30264332 B；没有包安装。原环境为Python3.13.18、NumPy2.4.6、Torch2.14.1+cpu、Transformers5.24.1、safetensors0.8.0、tokenizers0.23.3，官方类源码身份见原科学JSON。

controller原任务已COLLECTED，cloud_execution_stopped=true，release_phase=released，资源释放确认，缺失预期产物为空。公开收取记录省略账户、endpoint和会话身份，保留原controller receipt摘要。模型子进程原stderr为85 B；运输层stderr为0 B，两个层级不可混为一谈。

## 原始字节留存

| 原件 | 字节 | SHA256 |
| --- | ---: | --- |
| OPERATOR_RESULT.json | 12988 | 33aa1795d08f687c6b056c32c38ec416834d9148109ee60d9d7c1091c9fec3ce |
| 外层完整RESULTS_ARCHIVE.zip | 26850365 | 1c908c6393934978ee0b18d0d3be9ee722f6442444a39f8ca2afed814f1db4c8 |
| native/OUTER_RECEIPT.json | 24566 | cd62cfd4262b95f2563a89def0ce39452bf8ae9b527104fff2fedbefa26dc0c7 |
| native/RESULTS_ARCHIVE.zip | 26613783 | c44b21a9743e2ac881638f1faeeb65dff83197a8002d497ec6819d0be88dc312 |
| RETENTION64_RESULTS.json | 527506 | e9ece9e78939b55905f54350ec56ca53e97af23360a8889ff7d4cdce75fe482e |

四份原NPZ各6456106 B，保留完整50304词logits、hidden和call_ids；没有只挑成功样本。正常收取已经完成，Git逐件完整字节交付另见交付清单；本报告不把未完成的Git body回读写成已经完成。

用于下一阶段的[只读hidden capsule](../retention64_gate_inputs_v1/actual_r1/GATE_REPLAY_CAPSULE_V1.json)为197278 B，SHA256 ef04ccb5591c9b0f78fcb48127303a2dca0f210b251604b0bd643fac3a66c6cd。64个父hidden总32768 B，SHA256 989b2ad15f71bb45c96cbba3733e0495936811d71e84fffbbb18b794da0d7596，64对候选hidden逐字相同。只读提取的首次脚本因optional failure字段缺失而KeyError，尚未进入NPZ解析；修正读取方式后，原任务原件一次提取完成。失败及费用单独保留，不能说成模型重试。

## 对后续路线的约束

原native88正面结果仍成立，本轮新64负面结果也成立。当前证据支持条件性编辑构造与精确开发点满足；不支持把一个全局头候选直接称为新输入普遍保持的训练方法，更不能从14M模型推广到大规模foundation model。

Cell门控规则已在6b3a5c9a147a8da05e23883e0dad0291989ae8a4中先于本轮结果封存：S=65536、B=256，12个原teacher中心、64旧保护，R_i=floor(D_i/4)，命中球才选同一W1，否则W0。后续只按原body、规则和候选做字节重放，并另行核验真实模型接线。结果无论成功或失败均完整保存；局部选择父头的保持效果、编辑目标覆盖及实际运行开销应分别报告。
