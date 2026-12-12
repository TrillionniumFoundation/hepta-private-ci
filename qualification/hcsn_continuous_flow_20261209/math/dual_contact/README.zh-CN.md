# 双通道光滑接触和可微发放

## 结论

具体的“两个价值、同一个发放面、两个光滑粘贴条件”可以成立。需要指定第二个损失控制问题、它的运行损失与再生费用。固定贴现首达数的一阶导数在边界非零。把事件触发机制和风险价值分离，可以同时保留合格质量的发放、重置、风险信号和可微层间传输。

主要推导、费用反求的唯一性条件、费用不唯一反例与原始价值通道的证明复核见 [dual_review](../dual_review/README.zh-CN.md)。[高阶接触](HIGHER_CONTACT.zh-CN.md) 证明任意奇数阶接触的解析构造及所有非负运行损失共同受到的斜率限制。

定义 \(d=x-c\)、\(D=\sigma^2/2\)、\(D\alpha^2-\mu\alpha=r\)。对 \(d>0\) 和 \(\alpha,\beta>0\)，设
\[
 P(d)=\frac{\beta e^{-\alpha d}-\alpha e^{-\beta d}}{\beta-\alpha},
 \qquad P_{\alpha=\beta}=(1+\alpha d)e^{-\alpha d}.
\]
在停止区取 1。设恢复位置 \(a>c\)，确定等待 \(\tau>0\)。给定 \(c\) 时，取 \(K_B=1-e^{-r\tau}P(a-c)\)，运行损失为 \((r+D\alpha\beta)e^{-\beta(x-c)}\)。则风险最小化的最优干预阈值为 \(c\)，接触值为 1，接触斜率为 0。A 通道沿用原最优收益与同一 \(c\) 对应的 \(K_A\)。训练中每个片段都通过 \(K_A(c)=L+\Delta\sigma(z+uE-1.25wP)\) 先解出边界。风险振幅随阈值调整，接触值归一。控制器是片段间的更新规则，两价值是同一片段冻结参数下的局部价值。将 \(H\) 固定而改 \(K_B\) 时为另一条费用曲线，价值的阈值导数也不同。

在 \(x\in[.03,.13],c\in[-.016,-.004]\) 的训练域，\(P'=-\alpha\beta d e^{-\alpha d}\operatorname{exprel}(-(\beta-\alpha)d)\) 且 \(|P'|\le\alpha\)。对应风险反馈在隐式分母中的贡献小于 \(3.074\times.25\times.4375\times1.25\times1.5<.79\)，而 \(-K_A'>235\)。这保持了隐式层的唯一可微解。正距离是本 C 路径的前提。通用 Rust 函数也处理停止侧和合并根。

## 在真实标签上训练

与 hx_sequence 的 CPU 序列基准相同。每个模型包含 3650 个实参数。下表分母为每次 3498 行。所有公开结果已被前期实验使用。

|反馈和历史|种子 123|456|789|平均正确率|
|---|---:|---:|---:|---:|
|Flow 折现计数配门控|3343|3342|3357|95.693%|
|First 单指数配门控|3343|3341|3357|95.683%|
|Smooth 双接触配门控|3343|3343|3356|95.693%|
|Limit 合并根配门控|3343|3343|3356|95.693%|
|CountExact 计数配精确矩|3358|3351|3368|96.026%|
|SmoothExact 双接触配精确矩|3358|3352|3369|96.045%|

门控改为精确矩令计数通道净增加 35 个正确判决。保留精确矩，仅替换为双接触则再增加 2 个。与单种子重复微调相比，表中报告每个预先指定的训练结果。双接触给出了数学上更强的模型，实验上独立增益微小。时延不是外推到其他任务的常量。

## 重放

从 math 运行，DATA 为 Sequence 数值补充的 inputs，OUT 为全新路径，SAVED 为 Contact 数值补充中的 dual。若希望复测原存档，用 SAVED 做独立核验。首次训练前的 pin.py 会直接拒绝写入已有清单。已冻结的清单直接读取即可。

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PIN=$(sha256sum dual_contact/SOURCE_MANIFEST.json | cut -d ' ' -f 1)
taskset -c 5 python -B dual_contact/train.py "$DATA" "$OUT" "$PIN"
python -B dual_contact/check.py "$DATA" "$SAVED" "$CHECK_JSON"
python -B dual_contact/higher.py
rustc --edition=2021 --test --crate-name hcsn_contact dual_contact/operator.rs -o "$TEST_BINARY"
"$TEST_BINARY" --test-threads=1
~~~

核验检查点时按记录重建条件起点，并从独立的股权扩展解计算 \(K_A\)，每个边界二分 41 次，再通过可用质量与等待质量各自的累积一阶矩重建序列。训练循环用 Newton 求根。首轮复核在比较新旧程序的交叉熵字典时停下，3 个种子的差为 \(2.22\times10^{-16},4.44\times10^{-16},2.78\times10^{-17}\)。跨程序交叉熵复现改用 \(10^{-12}\) 容差。其他汇总保持全等，每个新检查点的类别逐行核对仍要求零差。原生 Rust 的首次测试编译遇到测试闭包借用类型推断问题，增加切片类型后测试通过。operator.rs 覆盖风险函数、两个形状参数梯度、事件矩前向和反传。未接入主线调度、实时设备或线上检查点。
