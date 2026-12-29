# HCSN 同一次 forward 的全局 NDU 反向接口

固定 CPU float64 profile 的首次原始资格执行已完成：10个预声明case、184项检查全部通过，26个预声明拒绝记录保留。原HCSN Classifier的20组参数梯度均与独立fresh-clone解析公共组cotangent对照一致，最大绝对差5.204170427930421e-18，预设容差rtol=3e-7、atol=3e-11。

实际清单为9次模型初始化、attempt 6次forward和3次backward尝试（2次完成）、oracle 1次forward和1次backward，最后案例1次声明RNG变更。注入反向失败保留原梯度前缀，没有重新执行或清理梯度。25次源码完整读取合计192676字节，前后身份相同。原job：rog/1a2c016326b-49c7-115b3，退出0，双流完整持久化。

## 接口

ForwardNduAttempt保留原模型实际输出、head输入特征与原反向图。费用只在终端扣一次；节点按完整公共成员混合后应用声明等待流。参数、输入、源、配置和RNG在消费边界核对。公开报告为独立JSON快照。失败状态保留原记录，不重放forward/backward。

## 证据

SOURCE_FREEZE.json保留执行前V2冻结状态；实际结果另存于data_audit/qualification/ndu_hcsn_same_forward_282018_r332/。CONTRACT_ZH.md和VALIDATION_PLAN_ZH.md保留原前件、案例、计数及上限。validate.py是已消费的原资格入口；查看结果应读取保存记录。

## 适用范围

这是给定条件律、费用、外部时钟及固定策略的同图反向资格。真实HCSN主体被执行，输入与公共历史为固定合成夹具。本次没有更新参数或训练新数据，也未衡量自然四模态生成质量。主体一阶自定义adjoint的范围保持原样；结果不转化为原生区间梯度、Q32舍入程序导数或EpisodeCounter 200M资格。
