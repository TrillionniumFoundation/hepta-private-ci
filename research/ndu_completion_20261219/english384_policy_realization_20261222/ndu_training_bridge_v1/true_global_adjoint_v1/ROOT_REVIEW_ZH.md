# 全局 NDU 伴随的独立复核

固定 source seal 0c724d78f287558f742b027cac38c5e8809eb310 后，唯一数学入口完整返回。Root 完整核对了 22 个成员，原 18 个源码与协议成员逐字保持；实际 PLAN 与冻结 PLAN 相同。

## 结果

原400个 owner 节点、64个共同 prefix 以及初始混合根的 NDU 包围逐项保持。基线六个预定数学方向的导数约为：terminal reward +1.587804666649，terminal cost −1.587804666649，初始分组概率对比 −0.0381777695523，内部概率对比包围0，归一化 held P 左分量 +0.0000910704951，形式连续 duration −0.0003642819804。

这些是未舍入递归函数的导数包围。完整端点保存在 ROOT_ACCEPTANCE.json 和实际 RESULT，读取小数只用于解释。费用仍在原 terminal payoff 中扣除；连续 duration 仅为固定拓扑的数学扩展。

## Root 复核方法

ROOT_REVIEW.js 未调用原 evaluator 或独立 checker。它从保存的 primal 区间独立重建四张图全部478个节点、475条边的反向伴随，逐项比较各节点伴随、七类贡献和最终梯度，全部 Q96 端点完全一致。它进一步核对原值、五个二阶界保护的中心差商、解析 actor 全项导数、揭示时机、共享 child 和 ties-even 边界反例。

共44,903次检查、11,376次区间运算、8,769次有理运算；这些计数包含格式与算术守卫，不表示同样数量的独立科学命题。Root 没有新增 exponential、primal flow、H、Reader 或模型候选。

原入口完成14次 primal、4次 reverse、2次 whole-box jet，总4036/4096个 logical flows。命中缓存仍计为logical flow。原入口1422ms是缓存数学计算的记录，不是模型或端到端速度比较。

## 原件和重建

SOURCE_ENVELOPE.json 无损包含132,228字节原始源码包（SHA256 0cf92ede4e8ed68bc493f4a2dcf3616de694d2084231f772dec5ddd2ca770e84）。它包含独立算术、原 common-clock reference 和完整输入重建接口。

ACTUAL_TRANSPORT.json 与四个 actual_part 文件按原 UTF8 字节拼接重建原8,251,585字节包（SHA256 c3c43aff4e92ae1ac1bfa71f6bc5417e11196d0d8fbd46f2f2cdad454352395d；原blob 6c2bb969555415428f233d02893df3d55fb0b5b6）。其中 RESULT.json 为7,416,896字节，SHA256 2b656ff044fbd3c22b2ebab16fce7728ec721f167b248562bc67d7e086e2d0d4。首次整包传输失败保留在运输记录中；分片重组成功，没有重跑入口。

## 对训练接口的含义

这个实现接通有限模型中的 terminal、initial/transition/action law、P 和 clock 的真实链式项。actor-only 的稳定动作邻域可保持 NDU 恒定；全模型参数改变这些其他项时则应保留相应梯度。sum-hinge下降不替代全局目标改善。

此包提供固定数学方向，不含真实 encoder/decoder 参数 Jacobian，不产生新训练权重，也不宣称风险下降、跨任务泛化、生产采纳或所有 blocker 闭合。改变输出分布的候选仍需真实 owner 与联合风险评价。
