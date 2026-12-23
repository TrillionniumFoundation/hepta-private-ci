# 固定 PhaseNetwork 的批量一阶 VJP

`backward.py` 把已存在的标量离散伴随沿样本轴批量化，保持原始两层、每层四个二坐标 cell、
升序层更新、固定宏步内输入和 RK4 表达式。这是一项实现与接线工作，不是新的学习定理，
也不是免反向传播的方法。现有前向源码、九组训练、训练目标和已发表的正负结果保持原样。

## 1. 真实接口与状态

```python
adjoint = BatchedPhaseVJP(forward_engine).pullback(
    trace,
    terminal=terminal_bar,   # [N, 2, 4, 2]
    margin=margin_bar,       # [T, N, 4]，原接口的顶层输出
    channels=channel_bar,   # [T, N, 4, 2]，原接口的顶层双通道
)
```

`terminal` 覆盖两层全部 16 个状态坐标。`initial[N,2,4,2]` 和 `inputs[T,N,1]` 保留每个样本；
`parameters_per_sample` 保留每个样本对共享参数的贡献，`parameters` 求和。
没有隐含的 batch 平均，目标函数的缩放必须已进入 cotangent。

原标量 API 有 28 个仿射参数坐标。桥接模型固定 `U_0=0`，实际可训练的是
`bias_0[4]`、`U_1[4,4]`、`bias_1[4]` 共 24 个坐标。
返回原始 `U_0` 梯度用于核查；本协议全部外部输入为零，它和外部输入梯度都必须精确为零。

`trace` 必须包含同一前向实现完整、有限、由不可变 bytes 支撑的 binary64 快照。
每次反传检查当前 network 配置签名和 forward/network/channel-cell 绑定，
拒绝前向之后改变物理参数而仍使用旧 stage slopes 的调用。该检查不修改旧前向源。

## 2. 局部反向式与更新时间

设保存的 RK4 stage 上，前向已算出
$\ell=-d-aC'(x)-B P'(x)$。局部向量场 Jacobian 的四个元素是
$J_{11}=\ell,J_{12}=-1,J_{21}=\epsilon,J_{22}=-\epsilon\gamma$。
给定向量场 cotangent $(g_x,g_v)$，状态的局部反传为

$$
J^Tg=(\ell g_x+\epsilon g_v,\;-g_x-\epsilon\gamma g_v),
$$

仿射 drive 的贡献为 $g_x$。每个 RK4 子步从终点 cotangent 初始化四个 stage cotangent，
权重依次为 $h/6,h/3,h/3,h/6$，随后按 stage 3、2、1、0 逆序传播，累计每一次 held-drive 使用。
子步、层和宏步也都逆序处理。

本系统在一个宏步内先更新低层，再把低层本宏步的新终点 $x-b$ 固定为高层输入。
因此高层产生的 $U_1^T\bar d_1$ 必须先加到低层当前终点的 $x$ cotangent，
然后才能反传低层。误加到上一宏步，或先反传低层再添加它，都会改变模型。

每个样本的仿射梯度是 $\bar d_l m_l^T$ 和 $\bar d_l$；共享参数的总梯度在样本轴上求和。
跨样本不存在状态耦合。数值归约顺序可能与原逐样本循环不同，故分别保留逐样本和聚合误差。

## 3. 编码器与输出头的链

现有桥把两层 tanh 编码器的 16 维隐藏量映射为 $s_0=-0.2+0.1h$，
并把终态读为 $z=(s_T+0.2)/0.1$。输出头传来的 $\bar z$ 对应终态 cotangent $\bar z/0.1$，
编码器收到 $0.1\bar s_0$。两层的所有终态坐标均参与，不能只取最后一层。

`backward_logits` 通过该链返回原八个编码器/输出头参数块、三个 body 块以及输入梯度。
`loss_and_grad` 复用未修改的 `joint_terminal`，目标仍是

$$
L=-\frac1N\sum_i p_i(y_i)\left(1-
\frac{\sum_j(1+3t_{ij})(\hat t_{ij}-t_{ij})^2}{\sum_j(1+3t_{ij})}\right).
$$

标签和目标仅用于训练目标的导数核查，不进入编码器、物理前向或 primitive VJP。
该接口没有 optimizer；接入另一套网络仍需要检查优化器参数组、dtype 边界、投影更新、
离散概率梯度和完整目标的信用分配。

## 4. 三条证据链

[VJP_QUALIFICATION_PROTOCOL.json](VJP_QUALIFICATION_PROTOCOL.json) 固定 12 个旧 checkpoint，
保留同 seed 两个 epoch-0 副本相同这一事实。原 train 前 32 行用于对照，前两行用于差分。
没有读取 validation/test 或重新选择模型。

1. 48 组真实输入和 16 组边界/长轨迹用例：原标量前向加原标量 VJP，对照批量前向加新 VJP。
2. 同一组用例：把批量前向保存的系数逐行重建为原 `Trace/LayerStep`，再调用原标量 VJP。
   此项隔离反向算术，不把前向差异算成反向差异。
3. 204 个固定方向：调用原标量前向、独立计算标量目标值，使用两个预定步长的中心差分和
   Richardson 组合，对照新 VJP 的方向内积。

另核查 48 组完整 encoder/body/head 链、跨样本零耦合、样本反序、分 batch 求和、
2+2 宏步拼接、零种子、零时间、不可变快照和配置变异拒绝。

差分的全部正负扰动必须留在 body 合法域，并保持原标量前向所有 stage/endpoint 的常值区、
小差级数区和普通内部区标签不变。失败不能换方向、样本或步长。
理想解析通道的边界延拓是一阶连续的；原 small-y 实现使用截断级数，
本协议不宣称所有 IEEE 分支阈值上的严格可微性。

## 5. 留存与运行

`VJP_SOURCE_MANIFEST.json` 固定完整新旧源码闭包；运行时必须从命令行提供其公开 SHA256。
首次完整资格的命令结构为：

```bash
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 \
python qualify_vjp.py \
  --training-archive /path/to/hcsn_three_arm_results.zip \
  --original-archive /path/to/confirmation_results.zip \
  --output /path/to/new_vjp_qualification \
  --source-manifest-sha256 PUBLISHED_MANIFEST_SHA256
```

路径由运行者显式指定，输出目录必须此前不存在。`--benchmark` 另执行已规定的两种计时：
复用实际前向 trace 的反传，以及完整 `loss_and_grad`。它们都保留 batch=1/32/128、三轮、
六个最终 checkpoint、预热和慢于标量的结果。准备、比较、hash 和归档在成对计时外，
API 内的校验、复制、冻结和梯度归约计入耗时。

全部数组使用已冻结的无损 CAS/XOR 格式留存。完整包超出 provider 容量时明确阻断派发，
不得通过丢字段、丢失败、改精度或删除用例来满足容量。
FD 扰动用例的 CAS `reference` 是未扰动标量观测、`candidate` 是扰动后的原标量观测；
这两个名称仅指定无损差分存储的基底，不是在做两者相等的检验。
运行环境另记录 Torch 分发包元数据与 module spec 是否可见，不导入 Torch，且在性能计时外。
首跑资格和独立审阅通过之前，源码写完、AST 通过或任务正常退出都不等于数值资格通过。

## 6. 来源与可作出的结论

标量参考来自固定 ref `17568f4011b1947a3731dbc764689244b6ef0ac5` 的
`fixed_upper_phase_network_20261222/network.py`；
实际原件由 [SOURCE_MANIFEST.json](../ndu_hcsn_bridge_20261223/SOURCE_MANIFEST.json) 逐文件固定。
原桥接来自 [bridge.py](../ndu_hcsn_bridge_20261223/bridge.py)，
SHA256 为 `83af33e9b6bab95ea561d251c76ac47d0a5553f47ee8a477f52550df657c0e60`。
批量前向闭包、解析式及来源在 [QUALIFICATION_PROTOCOL.json](QUALIFICATION_PROTOCOL.json)
和 [vectorized.py](vectorized.py) 中固定；VJP 协议逐项核验它们的原始 SHA256。

这项工作只针对既有 fixed-H sample-and-hold 系统的一阶离散导数。
它不增加 first-passage/reset，不证明连续时间 adjoint 与离散梯度相同，
也不代表四模态联合训练、递归 NDU/RL 或完整训练吞吐已经完成。
