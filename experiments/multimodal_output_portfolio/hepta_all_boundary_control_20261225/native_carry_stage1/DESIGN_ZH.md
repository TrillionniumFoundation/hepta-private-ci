# 独立 all8 原生控制切片草案

状态：仅设计与前一版最终源码快照；新源码尚未冻结，未编译或运行新资格。32模型科学源与当前Colab队列保持原字。

## 阶段一：私有全状态carry

从HCSNO002现有执行代码提取crate内部cursor。公开infer_at_exit仍只接受0/16/32/64；encoder、ResetDeposit、原QVI step、当前全8边界、42维融合读出、u8 RNE与3+ticks收费保持原算术顺序，原四项契约测试保留。

cursor一次编码和初始化完整400维状态，不预计算decoder。合法推进携带明确5维driver并执行实际QVI steps，完整段成功后才提交carry。finish消耗cursor，是唯一paired-head投影。内层HCSNO002仍只记录encoder、ticks和decoder基准费用，新控制收据另外记录真实controller费用。

## 阶段二：独立HCSNC002

新magic/version固定all-boundary last8、预算38、最多两次refinement、每段16ticks、offset0.25、eta4、price0.0005。拒绝HCSNC001 moment-policy/415特征/71预算；不改旧格式解释。控制参数driver_raw[2,5]、actor_w[15,3]、actor_b[3]与内层encoder/初态/body/paired-head全部绑定。

绑定应覆盖完整Adam NPZ摘要、前一段checkpoint摘要、完整run identity规范JSON摘要和内层输出模型摘要。只读导出器核对source/input/readout/panel/arm/seed、全局240步、完整原件与885原F64参数，随后逐字导出。原生decode同时校验调用方给定的预期绑定。摘要声明不替代外部原件核对。

输入只有既有checkerboard观察对象与显式随机数。sampled接两个控制变元和一个token变元，均在[0,1)；greedy无控制随机数；static使用七条枚举化A/B路线。接口不接标签、缺失像素、奖励或未来状态。

动态actor只读当前boundary8、初次固定encoded5、generation/2和调用前remaining/38。末层仍实际计算actor并收1单位，随后强制Emit；不消费第三个控制变元。Refine使用encoded+0.25*tanh(driver_raw[action])，从当前完整400维状态执行16次原step。Emit之后不执行未来分支，paired-head恰调用一次。

实际动态费用4/21/38，static跳过actor并收费3/19/35。推进前保留下一次controller加paired decoder所需3单位。收据保留动作、当前carry、actor输入/logits/policy、预算、实际ticks/calls、event累计、质量误差、最终token和64个u8；AuthorityPosture始终DENY_ALL。

## 阶段三：冻结后原件资格

root发布源码以后才运行scoped neuron tests和独立probe。真实训练all8 checkpoint与明确标记的构造策略fixture分别验证sampled/greedy/七条static路径。独立参考逐次spy核对单次init、真正carry、实际actor/head/tick数、随机数边界与费用，并比较完整400状态、actor15特征、42logits、token law/实际token/u8。实际PNG encode/decode另由资格脚本验证，不把u8直接称为PNG。

拒绝旧magic、版本混用、模型/来源绑定不符、非法观察/随机数/路线及非有限或越界参数。新模块各小于500行，carry、codec、执行与回归分成可审查阶段。没有新crate依赖或锁图变更。
