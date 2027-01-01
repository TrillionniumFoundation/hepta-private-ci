# 177 世界 reward-only 稀疏约束导出：父审阅

审阅时间：2026-12-22 06:42 UTC。冻结协议 SHA256：`36a989d9af5061992af1d629bca501b3e5f31715afb36bdd0b8858bb4b64e5d1`。

已完整阅读数学与输入契约、冻结协议、`export_once.py`、`export_common.py`、`prepare_opaque.py`、两个启动脚本，以及实际来源中的 legal/action/head 解码相关块。补查确认原 `legal()` 只使用字面量、索引和逻辑算术，不依赖受限 AST namespace 中缺失的内置函数。Writer 的单件/总量/终止记录预留、独占创建、flush/fsync 及清单记录完整。

选择表固定为177个已曝光开发世界、76984个状态、1254个对象、32809778 B；首尾世界与角色轴及七个公共参数对象已核。canonical parent value 来自原始归档的明确资产，不以 legacy 或最优值替代。导出只读隔离目录；independent 数据与后续64/64世界不进入本次构造。

数学上，约束保护父策略动作相对负 canonical advantage 动作的精确仿射替代分数；较早动作的平局优势由 gap/2 严格余量处理，较晚动作允许等分。零增量可行。三块49参数的特征为已有H48与常数1；STOP和两个SUBMIT也必须进入合法动作与安全行判断。固定Belief49字节及实际父/参考F64参数、真实差值和半径分别绑定。

这些约束不等同于实际F64前向安全性。后续实际候选仍须独立验证原生产者算术、first-legal动作选择和所有状态的canonical advantage；本次不构造投影、不应用候选、不宣称风险、独立规律或生产NDU改进。

允许依冻结协议先执行唯一 opaque preparation 身份 `wsp0b80-reward147-development177-opaque-own-inputs-once-v2`。只有它的原始 durable exit0、完整日志和隔离对象身份全部成立，才执行唯一 export 身份 `wsp0b80-reward147-development177-own-saved-export-reviewed-once-v2`。所有原 CPU/AS/墙钟/输出/算术预算保持；失败或UNKNOWN保留原事件，不自动重跑或扩预算。原 fee UNKNOWN 不触碰。

审阅未发现阻止上述两步的未解决问题。此次授权范围到保存数据的稀疏导出为止，新的投影、实际F64候选应用和质量验证需要其各自可审阅的实现与预算。
