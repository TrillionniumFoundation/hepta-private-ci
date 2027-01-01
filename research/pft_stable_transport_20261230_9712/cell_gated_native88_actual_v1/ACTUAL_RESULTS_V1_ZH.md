# 冻结Cell门控：真实完整模型88次前向全部通过

## 结果

唯一正常HeptaRuntime Colab请求pft971240-cell-gated-native88-colab-v1已COLLECTED，cloud execution stopped，资源released/confirmed。完整科学原件状态completed_passed，88/88实际前向、1136输入位置，六项科学门全通过。Root全文读取470892B科学JSON、21585B outer、22219B OP及正常收取投影，并完成193项已存记录一致性核对，未重跑模型、门或指标。

| 科学验收 | 原实际结果 |
| --- | --- |
| teacher目标单位margin | 12/12；最小1048783/1048576 |
| teacher选择冻结W1 | 12/12 |
| 已暴露64条分数≤1/5000且argmax保持 | 64/64；实际编辑分数差全为0 |
| 64条完整50304维输出等父 | 64/64，原始字节相同 |
| 4条真实递归序列到EOS，逐步单位margin | 4/4，每条3步 |
| 本次hidden及所选完整gold logits逐位一致 | 88/88 |
| 父模型76参数字段恢复 | 全部逐位恢复 |

这次route由本次模型真实hidden确定，再复制同一冻结W0/W1的三行，继续原torch.nn.Linear 50304×128完整head。每次仅一个主体前向，无三行GEMV替代或额外baseline。该执行中24次选W1、64次选父，非法fallback为0。使用独占串行CPU模型owner，硬件kernel图没有独立反汇编证明。

原全局W1在同一新64的严格门0/64失败仍保留。当前结果闭合了这批固定Cell规则的一次前向接线、目标继续触发、全词表父输出保持及完整恢复；64数据已暴露，不能重新称未见盲测或总体泛化。该实例仍是14M固定主体和3行门控字段，不能直接称完整foundation model训练完成。

## 实际工作和成本

| 范围 | CPU | wall | 峰值RSS |
| --- | ---: | ---: | ---: |
| 完整科学child，wait4含最终退出 | 18.651701s | 22.405236393s | 616256KiB |
| outer自身，最终receipt前 | user1.059184 + system0.211423s | 22.552591818s | 116148KiB |
| transport自身，最终receipt前 | user1.260981 + system0.242282s | 28.275332095s | 116148KiB |

outer与transport self范围重叠，不能相加；child为单独wait4测量。准备阶段5.442801932s和native call22.559989490s也不是额外独立作业。provider服务CPU/RSS、物理TLS/header流量、价格和最终transport receipt I/O保持未知。

门工作为11264个F32域检查/精确量化、1056完整距离、135168坐标项，88次三行复制共135168逻辑bytes；这不是实际内存总线流量测量。六次完整模型参数观察，每次76字段/56270848B，不能把校验看成免费。KL为原NumPy F64测量，64条全0，但它不作为验收门，也不是额外求得的严格实数区间。

11项输入完整校验后才导入数值模型，总HTTP body59645120B，Git各一次获取，HF一次重定向；无包安装、无重试。一次config/init/CPU-F32转换/safetensors加载/strict load。0 BP、0新solve、0新候选RNE、0半径修改、0tokenizer、0 HIA。软件Python3.13.18、NumPy2.4.6、Torch2.14.1+cpu、Transformers5.24.1、safetensors0.8.0、tokenizers0.23.3，与冻结软件锁一致。85B transformer deprecation stderr按原件保留。

## 原件与后续

[原科学JSON](archive/native/science/GATED_NATIVE_RESULTS.json)、[原outer](archive/native/OUTER_RECEIPT.json)、[原OP](OPERATOR_RESULT.json)、[正常收取](NORMAL_COLLECTION_PUBLIC_V1.json)与[Root核查](ROOT_POSTCHECK_V1.json)均保留。完整ZIP为18991111B/SHAae711e51a158675db12dcdba3ff419f3e1fac007a0619bab95cb55702ad8b986，在ROG已正常收取；本报告发布时Git全ZIP和四NPZ的原版本分块转存仍在推进，早期交付索引明确这项状态。13个非NPZ成员（含154899B source ZIP）及stdout/stderr已完整留存，科学成功与Git全字节转存分别记账。

此前运输V1因字符串replacement破坏payload，在派发前被独立审查阻断；从未执行，原错误入口完整保留。仅R1字节封装修复后使用正常预算并执行本次唯一请求。

新12个独立rank-one补丁及6528B因子编码属于另一个参数场，不能继承本次共享W1的native通过。其后续协议需保存命中Cell索引，并重新检验自己的margin、递归和父恢复；生产typed owner采纳、多运营商和跨来源任务收益仍是明确工作项。
