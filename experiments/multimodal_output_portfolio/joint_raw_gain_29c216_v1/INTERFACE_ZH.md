# 源级接线与可执行入口

## 已实现的最小出口

`JointStepPrimitive(base, packet, retain=...)` 接原真实 owner/观察，`forward(owner, parent, gains, duration, remaining, keep_live=...)` 返回完整输出raw、输出值、physical carry、四份完整candidate引用、四exp/expm1、六类flow数组和预扣工作账本。输入gain不是事件概率，不是低价调用参数。公共 parent 必须由本包from_h2_node或有明确来源的successor/端点形成，并通过物理/cache全词绑定。

`vjp(tape, output_bar, raw_bar, state_bar)` 消费唯一实际live context，返回8个generator块、4个gain、duration、parentraw及400state的bar。`output_bar`是新输出层的bar；`raw_bar`是未来已经经过激活链的bar。二者不同，不能混合后再激活。完整返回中fixed_readout_parameter_diagnostic仅诊断旧固定参数，不代表训练旧23块。

`successor(owner,parent,tape)` 给下一次flow的可组合parent；physical没有变化，复用同一cache合法。该方法是本源码接口，固定10案没有再调用第二flow或将其当第二层资格。后续完整路径需保留前一个live context或按已保全的真实完整tape恢复，不能用另一次生成冒充同一反向。当前每个实例仅一个live context，VJP或显式release后不可再次VJP。

## 真实旧源码映射

| 功能 | 原源码 | 本包使用方式 |
|---|---|---|
| 固定public观察/F32/23块/kernel | mm4_inputs.py / mm4_restore.py | 原65 Recorder调用，8decode；不新encoder |
| B2旧58数组 | saved_checkpoint.py | 全61调用，固定shared owner，独立Recorder |
| warmup | h2_engine.prepare_root/decision/child | 两行各mode0、sign+1、16ticks，完整原返回 |
| 原candidate | h2_raw.candidate → modal_actuators.forward | 同一current composed四次，保留全部旧tanh |
| raw candidate VJP | h2_raw.candidate_raw_pullback | 8生成块及feature完整，跳过重复tanh链 |
| physical/cache VJP | learned_mass_readout.pullback | 四featurebar相加后一次，另加physical carry |
| 固定FD原owner端点 | modal_proposals.propose | 旧11块规则，8块非零方向，禁止任何clipping/控制词改变 |
| 原件 | mm4_typed Encoder/GraphView | 原格式/27类/1M与part门不变；固定stencil显式外引用 |

没有复制QP、重写C0或增加一个近似训练器。本片暂时不调用QP；以后actor给出的gain向量或QP/control返回必须在原语前保留并计价。若控制由同一生成器/critic计算，gain bar还要通过真实actor链；若actor也依赖value，必须累加两路，不能把固定控制VJP冒称完整coupled梯度。

## 正常执行顺序

1. root审source/peer，按完整 SOURCE_ORIGINALS.zip 用 `executor/prepare_install.py` 唯一create-only安装。只AST/compile，不import候选。
2. root用 `executor/preflight.py` 在原ROG对23个原文件进行完整SHA读取和3份NPZ选定directory检查；保存actual normal、输出、全部23原pin。它没有读取target正文或解码输入，仍是明确的准备I/O。
3. root发布新source并填 `ROOT_SOURCE_REVIEW`、actual preflight pin、`ROOT_RUN_BINDING`。空模板拒绝，源码不自行批准自己。
4. root唯一正常执行 `source/run_once.py`。profile、key、参数、环境、预算全部来自固定模板。每次原返回先持久，再校验；固定4FD失败也不重跑。
5. 完整正常终态与两流、run原件、whole ZIP及ARCHIVE_REPORT/RECEIPT准备好后，root另填READBACK_INPUT并执行 `source/verify_saved.py`。它仅读全档、完整typed+reference closure和原结果，不进行候选/exp/tanh/VJP或FD重算。

这五步现均是未运行的源接口。旧source prerequisites只证明原输入/恢复链来源，不代替本次正常终态或本次反传资格。

## 现阶段仍不闭合的目标

真实时间/噪声clock的实现尚未在这个gain primitive中提供；physical恒等，且完整四候选都付费。原hard quality不在probe里，原NDU也未在本片重算。未来若把该primitive接入训练，至少还需真实递归目标输出bar、共同域和误差预算、同费用的Direct/Stop/固定schedule对照及硬输出候选接受。未知目标下的可见状态/encoder充分性不是本地VJP能证明的事。

本资格的gain/parameter/physical/raw端点是在两个已曝光开发parent上检查局部链，没有选新的输入，也没有generalization结论。共享8generator参数的多步总梯度必须逐步累加，本包本次不把冻结warmup视作已经反传的训练历史。
