# 有保护的周期响应直接编辑

本目录实现一个预先限定的小目标：直接修改金融神经元参数，使上层周期轨道在相位1/4处的z状态增加指定小量；下层七参数固定，从结构上保护整个下层自治周期响应和周期。

方案与证明在实际编辑前已发布为37f9927467a9e88f6ba181e278123c2fecc830cd，见 [PROTOCOL_ZH.md](PROTOCOL_ZH.md) 与 [THEOREM_ZH.md](THEOREM_ZH.md)。本目录不修改周期模型、完整周期敏感度或原资格结果。

## 入口与前置条件

只允许在 phase_orbit_20261230_r2 的lower和upper两片均通过后执行。qualify.py会校验两份原始结果的profile、独立执行ID、28个完成的实际重求周期点、完整通过状态及全部11份固定源字节哈希。两片必须来自固定源码提交e4f92a0f14efe2f38e581cf4fc933f6e8f521f47。

~~~bash
HCSN_EXECUTION_PROVIDER="Colab CPU" \
HCSN_SOURCE_COMMIT="<fixed-response-edit-commit>" \
python3 -B tools/hcsn/phase_response_edit_20261230_r2/qualify.py \
  --lower-qualification LOWER_RESULTS.json \
  --upper-qualification UPPER_RESULTS.json \
  --output RESULTS.json
~~~

缺失或不通过的前置结果会被拒绝，实际ODE积分次数为0。不能用首次基准结果、部分差分结果或手工改写的acceptance字段代替原始资格证据。来源补充见 [PREREQUISITE_ADDENDUM_ZH.md](PREREQUISITE_ADDENDUM_ZH.md)，lower必须通过新增的容差稳定性门。运行需要NumPy、SciPy，16份来源文件由qualify.py中的PINNED_ORBIT与NEW_PATHS明确列出。保护的是声明对象，不是全部网络能力。

## 实际计算

完整周期敏感度行c包含初态和周期运动，并按固定参数尺度及观察尺度变换。P投影到允许变化的上层七坐标。model.py求

\[
\Delta x=Pc^\top d/(cPc^\top),
\]

再用独立SVD解同一8×14线性约束系统核对最小范数解。没有运行损失反向传播或梯度下降更新；但它仍使用解析导数、前向变分和周期Newton求根，不是无导数方法。

三个目标增量预先固定为.0005、.00025和.000125。每个候选都重新求真实周期并运行四相位轨迹。输出包含目标误差、保护残差、完整上层变化、参数变化量、Newton轨迹和调用成本。通过门还要求信赖半径、原金融继续区、周期Jacobian准入和三次目标的残差缩放均满足冻结协议。

另保存不施加保护的最小范数修正作为对照；其下层参数和轨道变化不能被称为保护成功。目标完全位于受保护方向的合成代数反例必须拒绝。

## 状态与限制

源码冻结时尚未运行任何实际编辑；两片周期梯度资格尚待计算队列完成。此处没有提前发布通过结果。以后发布的每次实际结果应保存自己的执行ID、云环境、源哈希及两份前置资格证据的原始文件哈希。

整个编辑资格上限为60次完整流积分、240秒预调用检查；外部600秒硬限额另行执行。失败、拒绝和预算耗尽均保留，不自动放宽条件。

这不是语义知识写入或全模态训练。数值目标明确由外部指定，导数只说明该目标对本模型参数的局部响应。没有得到大模型通用能力、长期任务保持、全域稳定或速度优势的证据。
