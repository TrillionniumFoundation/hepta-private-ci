# 主线 379cf946 增量审计

初次完整主线清单绑定 `17568f4011b1947a3731dbc764689244b6ef0ac5`。
后续重新读取远端 `main` 得到 `379cf946f195d3a46fca7a08138da6b699d47deb`：
全树叶路径从 18,322 增为 18,338，差分为 16 个新增文件和 4 个修改文件，
合计新增 3,639 行，无删除。全部变化身份见
[MAIN_DELTA_INVENTORY.json](evidence/main_joint_379cf946/MAIN_DELTA_INVENTORY.json)。
全树清单、源审、原产物算术复核和实际生产接线分别记录。

## 主干实际补上的内容

| 增量 | 已有实现 | 对当前方案的作用 |
| --- | --- | --- |
| `joint_world_model` | 以 `(next_state, exact Q32 outcome)` 聚合经验联合原子并保留来源成员关系 | 保留当前净收益与后继状态的依赖关系，避免把两边际独立相乘 |
| `joint_entropic` | 使用原 count/N 的一步固定正 eta CE，返回冻结后继值的风险倾斜敏感度 | 提供有限风险备份；同一后继状态的敏感度须聚合 |
| `joint_action_table` | 完整有序候选表、先检查 `3*sum(atom_count)` 的整表结构预算 | 任一合法候选失败时不返回可被误用的部分动作表 |
| 接线文档 | 明确 STOP/Emit、decoder reserve、模态映射、成本和真实完成确认 | 列出继续接到现有生成 owner 的具体条件 |

独立 peer 阅读了三个新增 Rust 模块、测试、相关差分及理论／接线文档；
22 个新增测试函数的源代码覆盖被检查，未在本审计中执行 Rust tests。
没有发现必须修改的联合律或固定 CE 数学错误。完整范围见
[MAIN_379CF_MATH_PEER_REVIEW.json](MAIN_379CF_MATH_PEER_REVIEW.json)。

一个需要精确表述的点是：`FrozenTarget` 自身绑定 target id、声明合同、eta 和
continuation map；model/dataset/state/action 由最终 estimate 的 `output_digest`
一并绑定。不能把后者全部归到 target 自身，也不能把身份绑定当作语义相容的证明。

## 新主线的原始合成结果复核

主线已经公开完整实验源和报告，但该快照的 Git tree 不含报告中提到的原 ZIP。
本轮在共享工作区找到并只读核对了原件：3,323,615 字节，SHA256
`31eb8d369a3d6ae4f976e7c8401ce341ca46260b9e7f3e18a0e96e74da3f21d3`。
该包随后按原字节公开，未重压缩或重新生成样本。

root 全文审阅生产者与已公开的标准库独立 checker，逐字核对 checker 与
`379cf946` 中的来源，之后在隔离副本上实际执行一次读取器。结果为 PASS：

| 核验对象 | 实际数量／结果 |
| --- | ---: |
| 完整计数行 | 335,872 |
| 计入的训练观测 | 57,098,240 |
| 每 seed／方法记录 | 32,768 |
| 动作位 | 1,343,488，精确相同 |
| 数值比较 | 171,712 |
| 最大绝对重构差 | 1.7763568394002505e−15 |
| 预定绝对容差 | 1e−11，相对容差 0 |

原包、此次 root 复核和来源回执在
[evidence/main_joint_379cf946](evidence/main_joint_379cf946/)；公开回执只把两处
绝对本地路径改成文件名，原数值和时间记录保持，原 JSON 身份另列。
root 重用已有独立 checker，不把它称为新增的第二套独立实现。

在 N=512 的冻结合成条件下，经验联合方法平均 root CE 为
`-0.16192054187177016`，独立积为 `-0.20995170744545655`，风险中性为
`-0.24022901391655502`，固定 STOP 为 `-0.2`。这个例子清楚显示保留配对可改变
风险敏感决策。它的一阶段真 law 是解析已知的，后继 V 由实验给定；没有训练
encoder、自然生成器或多步 value network。

两次原本地 full run 共享科学配置和种子，非源码产物相同，不能当成 4,096 个
独立重复。原 checker 和本轮 root 在冻结／审阅前都已知道部分聚合结果，
不声称盲预注册。本轮未重采 RNG、未重做训练，也没有重演生产者全部数值 battery。
该实验另外的 Colab 派发仍由主线报告记为结果观察 `FileNotFoundError`、终态和释放
未确认；本地正确性审阅没有替它补写云端成功。

## 对全模态 NDU 模型仍然开放的接口

一步经验 CE 尚不包含一般 NDU driver、可变持续时间、折扣、reset、在线 encoder
或 decoder 训练。冻结 continuation 的导数也不包括依赖参数的转移概率导数。
运行时仍需明确以下关系：

- 状态保留输出进度、预算、时钟、偏好、模型版本和充分的条件信息；四 latent digest
  不能独自表示完整控制问题。
- 每个合法 refinement 动作都需要支持与 continuation，Emit 需要真实终端值；
  缺支持不能填零后参与最大化。
- E64 的顺序是 text/image/audio/video，MP1 的顺序是 text/audio/image/video。
  必须按模态名转换，不能用位置直接对接。
- owner 扣物理预算，净 reward 计效用成本；同一成本不能重复扣。结构 work unit
  不是 MAC 或延迟，完整估值与生成的真实耗时仍须测量。
- 预测 successor 不能代替 refinement／emission 的实际执行确认。

本轮批量 VJP、Torch 边界和自然媒体候选继续使用各自已冻结的科学来源；这些 20 个
主线变化没有修改那些固定源文件。联合律原语可以成为后续控制估值接口，但不替代
当前正在推进的真实四模态输出、全参数更新和实际 NDU 接受实验。
