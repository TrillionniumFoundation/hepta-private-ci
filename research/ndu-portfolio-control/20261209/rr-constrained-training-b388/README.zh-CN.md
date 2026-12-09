# 实际RR递归NDU与proper risk生成器训练

这是 d5b7 真实随机树梯度资格之后的一项新研究源码。资格结果并非本轮训练成功。源码封版前不运行模型；封版后的PREFLIGHT仍必须通过真实旁支/原路径/完整梯度组合检查，才能启动任何更新。

四臂×两种创新种子，每个120步，固定三shared+STOP生成调度。训练原55块生成器，保持actor/critic冻结。NDU保留已采样文本；proper risk从四独立RR根各取预指定000原路径，使用原完整Q及原target-text-RB/CV。完整目标、为何不能直接称为总体梯度、dual与裁剪的局限，见 `PROOF_AND_LIMITS.zh-CN.md`。

执行顺序固定为：

1. `study_runner.py --job-id PREFLIGHT`：3case、27输出、81core、15完整梯度，0更新。
2. 64个注册TRAIN job：每臂前一片完整model/Adam/dual是后一片唯一合法前身。
3. `freeze_endpoints.py`：全部64训练片及九个模型统一冻结；8个完整训练终点实际恢复。
4. 18个FIT job，随后 `select_fit.py` 固定唯一proposal。
5. 18个CONFIRMATION job，全部九模型完整保留，随后 `study_analysis.py` 检查全101job并汇总全部64描述性比较。

普通runner必需参数为 `--source` 原numerical-v5目录、`--cv-source` 原13b9目录、`--rr-source` 原d5b7目录、`--training-source` 原cb5原完整Adam工具目录、`--ancestors`、`--data`、`--rr-qualification` 原完成52case目录、`--job-id` 和新的独占 `--output`。TRAIN之后的job还需 `--bridge-qualification`；有前身者需 `--predecessor`。FIT/CONF需 `--freeze`；CONF另需 `--selection`。各入口的 `--help` 描述其结构参数。

实际runtime必须等于已完成的AI395 RR资格：Python3.14.4、Torch2.13.0+rocm10.0.0、NumPy2.5.2、Pillow12.3.0，CPU float64、单线程。所有评价也保持同一gradient-enabled前向路径。源、实际资格和完整数据均按manifest与原文件SHA核验。不会用新环境的结果替代已有精确恢复任务。

所有原媒体、native state/core包、完整梯度、Adam/dual状态与失败前缀都保留在私有runtime；公开仓库只接收源码、协议、统计及小型完整性证据。每job使用新输出目录；失败不自动重跑、不换seed、不跳过不利臂。wrapper必须只在完整前置阶段成功后发后续job，并保留真实阶段时间顺序。

本研究产生候选和完整评价，尚不接纳、部署或声明找到最优模型。后续联合门需要独立新数据流和明确的alpha预算。
