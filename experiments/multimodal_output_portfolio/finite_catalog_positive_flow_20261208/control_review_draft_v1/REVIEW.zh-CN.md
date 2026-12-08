# 有限 catalog 与 native callbacks 首稿静审

全文读取并保存 e70d2b91 catalog / d7ba525f callbacks 原件，另核真实 model_v3、sampled_model_v3、公开数据构造器、registered emission 与 exact_float_coin 接口。本次只有文件/AST 读取，没有 import Torch、执行数据构造、模型、codec 或 provider。

## 数学与接线

- typed-public 编码包含字段名、dtype.str、shape、长度分隔和完整按 C order 的 bytes；字段集固定为真实 PUBLIC_FIELDS。hash 只索引候选，合并前比较完整 bytes；distinct bytes 同 hash 会拒绝，不悄悄合并。mask、token 顺序与 shape 均保留。
- 完整 case 的均匀质量保留；相同 public 的重复 target 通过 case multiplicity 加权，不去重后均匀化。类抽样使用大小为成员数的区间，故原质量为 count/N；叶 posterior 均匀抽该类 members，恰是条件 law。
- generation seeds 直接 binding 只有 profile/study seed/estimate index/global call_id/role/public_id，无 target、member、catalog private digest 或评分。adaptive call_id 可随已经发生的查询结果变化；这不构成整个算法对 target-only 修改的逐字节 parity 声明。数学独立性依赖 fresh innovations；代码明确不声称 finite PRNG 独立。
- Prefix 只有 public ID、depth、完整原 state 与其 digest。每次 proposal/leaf 前后核全 state digest、公开 typed bytes、步骤数、无 external feedback / verify；未修改原 prefix 的副作用会拒绝。生成动作仅前5项，ControlContext 的 elapsed clocks 默认0，实际 CPU/wall 只写 planner receipt。
- 末层 actor 图在 outer=True 时显式 enable_grad，hidden/frozen core 和 encoder 为 no_grad。selected log probability 取值也在图内；autograd.grad 可在外层 no_grad 下消费已有图，未使用无图的 stack/reduction。解析 score=(e_a-p)⊗hidden 与 autograd 同次 proposal 比较。模型身份检查保证只有末层两参数可导、全部参数CPUFP64/None grad且eval；最终全部参数、buffer、flag 与全局 RNG 再比。
- 全部 proposal 内部和外部都真实采动作/core；只有 outer proposal 带 score token，是否最后纳入梯度由 engine 的 returned edge 决定。forward-only H mass/trace诊断仍保持 None，未拼接生成器 score。
- leaf 先生成真实 canonical 四媒体并读回，再用独立 posterior RNG 抽 fresh target，计算 single-output 1/(1+k)。没有先平均 k 后取倒数；actual sampled text 与完整 codec 均参与。它是偏好效用，不被说成 proper-pair。coin 只用 leaf∈[.5,1]和fair .5，符合原 exact_float_coin 输入域。

## 仍须在新完整候选中接上的门

当前 sample_public_root 返回 Prefix，engine pin 仍为旧610deeb3；作者已明确这是占位。新 GlobalDataRootSampler 必须返回/接收明确 PublicRoot(state,identity) 且零 actor token，并使 class draws、query proposals、leaf 与 fresh outer 共用一个原 primitive budget。旧engine自己拥有cap不能被当作已支持。

调用方需要完整 FAIL/cap/outcome trace 与所有文件集合准入：Catalog.verify 当前核内存 typed bytes / membership 和原 CATALOG receipt identity，最终包还应按 CATALOG.files/完整任务索引逐件重验原件，不用它替代持久化全树 gate。当前 callbacks 的 seal_trace 明确只为 pending whole-engine admission，未声称 qualification。所有部分失败原件和已发生费用须由新 runner 保留，不能把非cap错误转为零梯度。

首次 actual catalog 资格必须如实报告真实 collision/target multiplicities；纯数学碰撞参考不等于该实际 catalog 已出现碰撞。应冻结具体 finite cases、runtime、ancestor、horizon 与总primitive cap后再执行，不能继承旧 native qualified 标记。

在上述已声明的接口未完成边界之外，首稿未发现数学或接线阻断。
