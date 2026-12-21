# F52 的实际消费者范围

修复对象是 `qualification/hnmf-reference`：其 README Git `f0097b74a7fae84d65603a121134cf3a742c02a4` 明确 algorithm oracle，结构投影不能替代 canonical V1 wire contracts 或 mint authority。lib 开头四个权限常量全为 false；本补丁不改它们。

| 实际源或合同 | 已有行为 | 本补丁的影响 |
|---|---|---|
| reference lib propose_plasticity → apply_plasticity | PPM bounded 资格轨迹、权重和阈值提案，创建后继 clone | 合法边界上记录有效 delta；无可表示后继时 typed Err |
| reference lib propose_forget → apply_forget | 标记事件 tombstone，清理支持关系，返回下一代 clone | 后继计算 checked；原复原/清理语义不动 |
| ReferenceTopologyProposal::validate | 只验证 typed sandbox proposal 与操作字段，无自激活能力 | 检查 u64 后继；仍拒绝 operator/production activation |
| scripts/hepta-hnmf.py verify | registry、source tokens、workflow 字符串、canonical owner 检查 | 原脚本不改；其状态名不构成生产训练成功 |
| .github/workflows/hnmf-qualification.yml | 正常 reference compile/lint/test 与 canonical contract 检查 | 原 workflow 不改；新增 sibling 随 reference lib tests 编译 |

B52 已读的当前研究/生产比较仍成立：当前四输出 Python 模型的初值取预编码 bank 和 adapter，递归 NDU 有自己的条件 law、组质量、隐式逆和 Q32 评分；Rust cell/Q24 的真实模型请求和冷恢复也有各自格式与合同。本包不接入新的原始 encoder 调用，不构造共享数值 checkpoint 桥，不新增全局 NDU 梯度训练调用，不声称 reference PPM plasticity 已经是该模型的训练后端。

因此 F52 两项普通功能一致性可以通过原 reference gate 独立闭合；主目标的跨实现数值合同、真实 consumer 接线和新模型有效性须由各自原证据证明。没有把新测试源码、Git blob 或 metadata 正常结果计作已执行修复。
