# Dynamic actor qualification 草稿：独立源码审查

当前科学草稿未发现阻断封存准备的静态问题。此意见不授权 provider dispatch，不宣称实际 native qualification 已通过，也不改变原 18-update / 8-readout 研究。

## 已读取的身份

| 文件 | SHA-256 |
|---|---|
| `dynamic_actor_qualification_contract_v1.py` | `e159ef00600d24bec76ce3690c12b8e3805b6aefef8b5f3327547aea22ec75cc` |
| `run_dynamic_actor_qualification_v1.py` | `ff124091126d7d2445f9867e4de0c225552246715f26eb521ebbb0b299ce53b7` |
| centered-cycle helper | `41f3b5283f02a97f64328079e561d59a9ac6b6eda44f51ef76a33d4e9f4b79e7` |
| own-excluded helper | `304dcd8a16cf8bdee97e9802a17bf0fc45d24955a3b3773efbe669c847608da0` |
| 原 actor root | `62575c1ec89a4206675c486f8b273edbcb0305450967520ec09b6b546418d33b` |
| 原 success-only wrapper | `13613cc79eb52512c4aed578ee3ef3d54244766dda6a8105359dfa2283821bb3` |

全文读取新增 contract、runner、两份 helper、协议和 README，核对全部九份 Python 的精确 SHA 并解析 AST。原 actor / wrapper / canonical objective 已由前序独立审查覆盖；此次没有重跑神经或重复作者的 stdlib qualification fixture。

## 同轨迹 helper 的数学接线

centered helper 保留完整首次接受或全 cap 的原 root 顺序，输入 detached CPU float64 两参数块，检查原 root 唯一身份、shape、每个 joint score 的确定范数界。返回 `-Σ(X-b)S`，并核对相对原成功根梯度的 coin/score correction。实际 b 是 binary64 的 `2/3`，它仍是合法的常数 baseline；误差容差只检查有限运算的代数一致性，不证明有限 PRNG 的精确无偏性。

own-excluded helper 另核每条原 path 的 score、与 joint score 的加法关系、每路径范数界、两 target kernel terms 和对称 pair term。`D=((b-a1)S1+(b-a2)S2)/6` 的符号、以及 `Gown=Gcenter+Σ[(1-a2)S1+(1-a1)S2]/6` 均正确。other-particle baseline 是既有成果，新增内容只有停止组合。两个 helper 不证明输入 provenance；runner 从原完整 packet 和 policy 文件重建并提供该前置条件。

无 success 的 cap 时 cycle 梯度一般非零，源码明确没有替换原 wrapper 的 whole-zero convention。三个向量使用同一原 root 序列，相互相关，不增加独立样本人口，也不构成原生方差比较。所有 helper 的参数/分数界是接口检查，不是训练收益证据。

## Runner 和人口

四个新原祖先 task，各两个独立 estimate，H=3、cap=8。第一个 ordinary grad 环境，第二个 outer no-grad 环境；它们使用不同已注册 seed，不宣称 same-seed parity。fixed stride 和全部 512 个预声明 seed 的唯一性保留原 root law。

每个实际完成 root 有 2 条路径、6 次 content transition / actor decision、8 个真实媒体文件。每祖先 root 数在 2–16，完整四祖先在 8–64；计数从全部已完成 root 相加，包含全部拒绝根。两条新 wrapper 后处理文件位于原 estimate 下，不改写其原 RESULT 或 gradient packet；新 task 最终完整 inventory 再封存这些派生物。

Runner 读取实际 saved policy 的 p/hidden/action，独立重建每路径及 joint softmax score；与原 autograd 和原解析 score 比较。它还核 exact binary-rational coin 的已保存整数阈值，不重抽 coin；原成功梯度逐元素等于原负 joint score，cap 原梯度为整零。所有非 cap 异常保全失败 prefix 并终止，不用新 root 补齐。

原 ancestor loader 只转移 generator 权重，新 actor heads 来自冻结 loader 的 seed 0；协议和输出明确不冒称旧训练 controller。完整模型参数/buffers/flags/None accumulated grads 保存并比较，旧 import receipt 按原范围保留。

## 文件与最终准入

contract 绑定全部九源、固定旧 base、四祖先字节身份、原 objective 完整五任务资格、18 字段 runtime、新 data population、独立四 keys。source/input 采用精确文件集合，拒绝链接、读取错误和非 regular 成员。声明 draft 状态时 `read_protocol` 拒绝科学执行。

科学 pure-file collector 要求完整四 task，并逐原 root / source / file / count 复核；其结果仍为 pending original-provider-ledger、overall false。原 provider ACK、未知历史、完整 export、实际资源和留存仍由独立运营门负责。资源表不是 runner 自行完成的磁盘 quota 或 provider wall-time 强制证明。

本审查没有 import Torch、模型、采样、媒体、optimizer 或 provider；没有增加 qualification 人口。支持在 root 审定和独立运营封存后按原计划执行，actual failure/UNKNOWN 仍只保留其原身份。
