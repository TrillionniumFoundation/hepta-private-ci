# 独立 Direct 单步：数学与范围审核（实际运行前）

本稿只审查独立静态目标与八个输出参数块的反向。完整 runner、冻结 manifest 和实际保存结果须另行审核。本稿不宣布执行完成或性能改善。

## 固定目标与活动参数

两个已暴露开发样本的输入、公共 embedding、旧 23 个参数块、创新 kernel、静态费用和 joint 已冻结的 SSE/text 绑定均固定。Direct 只优化 static15，即四个根状态 actuator 顺序各执行一次后的完整输出。令 s_i(θ) 为该输出，G_τ 为已有新监督终端，c_i 为原 static15 总费用：

J_D(θ) = -(1/4) log[(exp(-4(G_τ(s_0(θ))-c_0)) + exp(-4(G_τ(s_1(θ))-c_1)))/2].

活动 θ 为 T_weight、T_bias、I_weight、I_bias、A_weight、A_bias、V_weight、V_bias，共 16120 个数值参数。modal_drive 的 20 个数值及 critic 的 115 个数值不参与该静态函数，须保持原始字节。critic 所绑定 actuator 的身份可随输出参数更新而变化；这不等于 critic 数值训练。旧 23 个块及 kernel 也须保持字节。

每样本的终端 cotangent 为 w_i ∇G_τ，w_i = exp(-4(G_i-c_i))/sum_j exp(-4(G_j-c_j))。该 posterior 是求导权重，不是生成模型应追拟的目标分布。两个 w_i 正且和为 1。

## 链式法则

四次实际 actuator 形成 OutputState previous-output 链。必须逆序执行四次局部 pullback，并把每次 previous_outputs 继续传给前一节点；不能只对最后一个模态反向。每步累加对应 text/numeric 参数 cotangent。保存的 actual composed root 是旧模型与固定输入的函数，对八个活动块无依赖。因此局部返回的旧 head、readout 和 feature cotangent 可保留作证据而不继续累加到八个活动参数；这没有漏掉其到八个活动块的路径。

对已审 direct_live.py 的 forward/pullback，准确的四步链、owner/input/output 身份、静态状态不变和 static15 等于 common 输出均有程序准入。反向独立调用原 actuator.pullback_continuous；不使用 joint 动态梯度，不运行 C0、actor、paid physics 或 native。方法使用浮点数评价的光滑实表达式导数，不宣称硬 argmax、round、UTF-8 edit-distance 的导数，也不把整套 IEEE 映射视为可微函数。

## 固定一步及有限步限制

协议拟对每个活动块 g_b 取 d_b = g_b / max|g_b|（全零块取零），然后 θ_b' = clip(θ_b + d_b/16, -4, 4)。未投影时一阶方向导数为 sum_b ||g_b||²/max|g_b|，有非零梯度则严格为正。但这一点本身不保证固定 1/16 有限步上升。

令 δ_b 为实际投影位移，D_b = 1/max|g_b|。逐坐标盒投影在旧点位于盒内时满足 g_b·δ_b >= ||δ_b||²/((1/16)D_b)。若目标梯度在整个线段上有常数 L 的 Lipschitz 界，则实函数增量至少为 sum_b ||δ_b||²/((1/16)D_b) - L||δ||²/2。当前尚未给这样的 L 界，因此保存实际更新前后完整目标与硬指标是必需步骤，负结果不得删除，也不能后验换步长。

joint 的 11 块和 Direct 的 8 块使用相同块内最大位移与起点，不等于相同有效参数规模、相同训练成本或相同优化目标。应分别报告活动参数、实际模型调用、反向调用、codec 调用、墙钟和 CPU 时间。相同新权重下的 16 个静态诊断与独立 Direct 训练必须分列；post-hoc 最好静态值不用于选择已冻结的 Direct static15 训练目标。

## 已审源码

- direct_live.py：7087 B；SHA256 c893286025dbb62baa267862f13115b6caded5e7f1d2a27eb615fa11dddd5582。
- 原 modal_actuators.py：18626 B；SHA256 00571bc0fbbbf0fb4aa2494b74677fef55d2bf57db74a56de0ab21fba0713eab。
- 原 modal_execution.py：18609 B；SHA256 c0cda20fe93d70e1de67cff2f9c37b9dfa440b99ca9ec9b8e3ddd3d94de5cd0a。
- 原 mm4_direct.py：11327 B；SHA256 1a2ba62793fc72ec8af2669eabe3b291550f4332e7687c9248751af67b561331。
- 原 natural400_objective_adaptive_actor_native.py：24358 B；SHA256 23b4fde3168831fb7bc8775109df65f269cc64ddd107d07e81c177adbf3f10cb。

## 尚待准入

完整 runner 必须固定同一保存 B2 起点及目标导出身份，确认 baseline static15 output identities 与 joint 起点逐行相同；只允许八块更新，三个静态无关新块和旧 23 块/kernel 精确冻结。四个连续参数点、两个步长的有限差分在唯一更新前验证该独立反向，全 ± 参数和 scalar 返回须保留。前后各一张 128 payload 全硬表同费用计值，训练语义明确为已暴露开发目标。当前审核不涉及 N7 held target，不能据本稿提前解除其 T 屏障。
