# 递归 NDU Torch：首次两项连接检查的实际结果

2026-12-23，America/New_York。

**两项新的 CPU/F64 一阶连接检查均已完成并通过。** 同一次 Colab 会话还独立完成了固定训练输入的状态配对测量。本文件报告递归 NDU 与持续 Hepta 状态的梯度连接，代理奖励检查与自然媒体训练各有明确范围。

## 实际执行与来源

NDU Torch 科学源码固定于提交715affca6265271f683f0763c01bd2f74bfb24ee；组合执行封装固定于816588e29e1456fb010e6decf94a55d4890b1c7d。最终ENTRY为138,892字节，SHA256为24856f3a8cc7ede702dacb4dc9aeb6a6a5585de9c59fc84631f8e30465f22a0f。

唯一请求hcsn-dag-torch-paired-state-54bd-v1的原生状态为succeeded、exit 0、submit_attempts=1，进程组已停止。17件原输出共1,905,340字节，先完成两份持久副本、全部ZIP成员/CRC/SHA核验，再ordinary collect；最终router_state=COLLECTED，自有资源release_phase=released、release_submit_attempts=1。详见[组合执行原件摘要](../ndu_carry_state_measurement_20261223/combined_execution/EXECUTION_SUMMARY.json)。

派发前修复了旧封装对原生输入目录的错误假设，旧84af版本未进行plan或科学执行。修正历史见[NATIVE_INPUT_CORRECTION_ZH.md](../ndu_carry_state_measurement_20261223/combined_execution/NATIVE_INPUT_CORRECTION_ZH.md)，两项检查的科学源码不变。

实际环境按冻结合同核对为Python 3.13.18、Torch 2.14.1+cpu、NumPy 2.4.6、SciPy 1.16.3、mpmath 1.3.0，Torch intra/inter-op线程均为1。DAG阶段3.801101079秒包含检查和完整记录写出，不是内核吞吐基准。组合包装器9.831159897秒与原生进程起止间隔10.794268131秒的计时范围不同。

## 两项检查

| 检查 | 实际连接 | 保存后的独立核对 |
| --- | --- | --- |
| 固定DAG全参数、共享后继及Tensor别名 | 45个固定标量槽；三条边进入共享child；同一Torch标量用于两个槽；κ=0右导数及terminal β结构零 | 原45个梯度与别名后45个梯度；别名相加与置零位置；原Tape、pullback及Torch返回 |
| 两次持续Hepta推进进入两层递归NDU | 两样本完整32个F64状态；两个held输入；28个共享body坐标；中间态和终态的线性代理奖励 | 64个模型/输入梯度及21个NDU槽；完整状态传递；共享body相加；终端和中间cotangent链 |

第二项的风险时钟不满足直接终端CE折合条件：根κ=0.65、continuation β=0.8、后继γ=0.9，乘积0.468与后继κ=0.4不同。因此它实际经过逐层递归，而非以单一终端指数平均替换嵌套偏好。

前向使用原recursive_ndu.forward，反向消费同一次前向保存的Tape并调用其原pullback。持续状态桥也使用实际保存的物理轨迹。Torch沿真实共享参数计算图累加贡献。

## 保存原件的独立复核

检查产生3份逻辑记录，完整科学ZIP含8个成员，47,428字节，SHA256为42f07937e25d4206dd9f27f02a43cdaa977ac7e53a51b945df7ec5b7c9e3f922。

只使用标准库的读取器从保存原字核对，没有导入Torch、NumPy或科学后端，没有重执行forward/VJP：

- 207个完整F64数组、4,428个词的长度、dtype、shape、SHA符合记录。
- 45+45+64+21，共175个梯度坐标比较的最大绝对差为0。
- 别名相加、共享body相加及两步seed链的独立算术差为0。
- 代理奖励点积换用另一求和方式时，最大差1.734723475976807e-18；原定atol=2e-12、rtol=2e-11未修改。
- reader首次执行exit 0，stdout238字节、stderr0；完整原件包59,644字节、10成员，SHA256为43370c41564cc2ad087c15baa11a97755121a805295bb7e69805e3ef2cfa98b6。

公开原摘要见[torch_first_two_summary.json](evidence/torch_first_two_summary.json)、[torch_first_two_saved_readback.json](evidence/torch_first_two_saved_readback.json)；读取器见[audit_saved_torch_connections.py](audit_saved_torch_connections.py)。这证明了保存的Torch/reference连接一致性和基本链式相加；它不是另一套独立重实现的非线性物理VJP。

## 关闭的接口与下一层

已关闭的具体子项是：有限递归效用的一阶cotangent能穿过两次完整持续状态推进，进入初态、两个外部输入及共享body；共享child与Tensor别名没有丢掉贡献。

旧六项DAG后端、三项carry Torch及十六项carry检查均未重跑。本阶段不读取模型或训练数据，不执行优化器，不优化κ，也不声称穿过实际argmax、EOS、PCM或codec获得了字面导数。

[StatefulPhaseMedia](../ndu_stateful_phase_media_20261223/README_ZH.md)已把同类接口接到原自然模型head和policy，作为独立源码候选发布。该组合仍需要自己的实际输出、费用、完成条件及训练证据；本次代理奖励结果不能代替这些任务结果。
