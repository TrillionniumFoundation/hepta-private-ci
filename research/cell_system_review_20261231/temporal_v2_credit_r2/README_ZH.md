# Temporal V2 R2：严格类型与原始动作身份绑定

本修订只处理 ActionCredit 的原始身份准入，不改变 τ 数值递推、误差界、候选面板或目标。R1 八文件、结果与恢复历史保留在相邻 temporal_v2_credit_r0 目录，字节未改。

## 复核发现与修复

R1 使用 dataclass 数值相等判断信用一致性。Python 中 True == 1、1.0 == 1，因此首事件时间1改为True或1.0后，对象仍与原对象相等，但 JSON subject 不同；同时提供修改后的反馈 subject 时，旧参考会返回该修改身份。类似情况可发生在Q24输出的布尔/整数混同。

[R1_IDENTITY_REPRODUCTION.json](R1_IDENTITY_REPRODUCTION.json)保存固定R1源码的三个实际有限重现：时间布尔、时间浮点、输出布尔。它们是参考API数据一致性问题，不是原owner授权或真实采用测试，也没有再次运行完整R1数值面板。

R2在哈希或数值相等判断之前，严格检查 ActionCredit 的精确类型：摘要为str，序号/时间/Q24成员为int，向量为tuple，tangent成员为Fraction，长度和数值范围满足原schema。禁止bool、float及相关子类冒充这些类型。

随后要求提供的信用及其canonical subject都与重新计算的original一致；反馈subject和返回subject统一绑定重新计算的original。该修复没有增加owner认证能力。

## 实际R2执行

本地执行退出0，0.927432644秒，完整原件为 [RESULT_R2.json](RESULT_R2.json)。

原2736项分类检查保持，新增70项身份检查：

| 新检查 | 数量 |
|---|---:|
| 无效credit的subject生成拒绝 | 33 |
| 相同无效credit的比较准入拒绝 | 33 |
| 反馈subject精确类型拒绝 | 2 |
| 规范原始subject与返回身份正向检查 | 2 |

共2806项分类检查，包含12项原源码身份检查，不是2806项独立任务。无效变体覆盖bool/int/float/Fraction/Decimal、数值子类、向量容器类型、摘要字符串子类和非有限数值。

[R1_R2_EQUIVALENCE.json](R1_R2_EQUIVALENCE.json)逐值比较保存的R1/R2原件：16条合成输入历史、78个候选及其全部数值输出、量化平台和成本反例一致。33个候选改善、26个恶化、19个相等，全部保留。R2重放不能与R1相加为独立样本。

## 源码范围

[SOURCE_BINDING.json](SOURCE_BINDING.json)逐字复用原6份Rust源码绑定，基线仍为747f4508bd3147420d70e255229300176401e75d。

[CHANGES.diff](CHANGES.diff)仅包含参考身份准入、验证入口增加独立身份回归，以及新回归模块。AST核对表明参考实现只有ActionCredit与compare_tau_edit两个顶层节点发生变化，原verify函数数值检查主体逐节点保持。

数学推导继续采用 [PROOF_ZH.md](../temporal_v2_credit_r0/PROOF_ZH.md)。R2修复其动作身份检查的实际实现缺口，不重写原R1历史判断。

## 复现与生产边界

在固定源码仓库运行：

    python research/cell_system_review_20261231/temporal_v2_credit_r2/verify.py --repository-root . --output /tmp/temporal_v2_credit_r2_reproduced.json

也可提供--source-snapshot；完整源码实际字节必须与绑定一致。输出已存在即拒绝覆盖。

这是固定输入下的数值参考与一致性修复。没有生产owner准入、真实模型采用、不同NextUse或未来收益；没有新增Rust/native/HIA执行。Colab复核由根代理在原HeptaRuntime队列执行并记录，不能提前计入本地结果。
