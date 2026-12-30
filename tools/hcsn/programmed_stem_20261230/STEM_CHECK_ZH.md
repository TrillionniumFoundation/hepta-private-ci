# 双状态 HCSN 推进与共享编码器 Q24 接口的独立复核

[校验程序](check_stem.py) 对照 [本地记录](STEM_CHECK.json) 和 [第二台机器的 Rust 记录](STEM_CHECK_RUST.json)。两次使用相同的六份上游代码及同一版 [stem.py](stem.py)。程序固定了六份上游源文件的 SHA-256，固定提交为 [cd79f5ed](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/cd79f5edd17f6e50c24c00702c6d1b12644d28ad)。

## 验证的数学对象

从 [上游 channels、affine_coefficients](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/tools/hcsn/direct_stem_20261227/upstream/model.py) 的分数定义独立还原 Call 系数 $469/2474,2944/11133,640/3711$。原始模型由时间头预测步长，研究版将步长直接作为输入。验证范围为边界 $b$、就绪度 $a$ 两个状态的更新，输入驱动 $x\in[-1,1]$，时长 $t\in[0,10^6]$。原模型的多层投影、门和任务头没有移植进此步进函数。

令 $c,p,h$ 为驱动产生的三个通道，$\gamma=3/4$，$\lambda=1/2+h$。独立求解器在 55 位十进制精度下构造

$$
\begin{bmatrix}b(t)\\a(t)\\1\end{bmatrix}=
\exp\left(t
\begin{bmatrix}
-\gamma&\gamma h/4&\gamma(3c+9p)/16\\
0&-\lambda&1/2\\
0&0&0
\end{bmatrix}\right)
\begin{bmatrix}b(0)\\a(0)\\1\end{bmatrix}.
$$

将时长持续减半至不超过 0.05，计算至第 32 次幂后反复平方。生成元无穷范数不超过 2，缩放后矩阵范数不超过 0.1，缩放态截断余项不超过 $e^{0.1}0.1^{33}/33!$。该余项不包括后续平方和有限精度舍入。

对原实数闭式，$a_*=1/(2\lambda)$，$b_*=(3c+9p+4ha_*)/16$。边界对初始就绪偏差的系数为

$$
g=\gamma h t e^{-t\min(\gamma,\lambda)}\frac{1-e^{-w}}{4w},\qquad w=t|\lambda-\gamma|.
$$

取 $w=0$ 时 $(1-e^{-w})/w\to1$，所以共振时 $g=\gamma h t e^{-\gamma t}/4$。常驱动下 $t\to\infty$ 收敛到 $(b_*,a_*)$。在 $[0,1]^2$ 上，各通道有界，$\dot b=\gamma((3c+9p+4ha)/16-b)$ 与 $\dot a=1/2-\lambda a$ 在各边界指向内部或相切。由此得到实数状态不变性。

两个初态沿相同的逐段外部输入演化。两状态差的齐次矩阵最大对数行和为 $\max(-\gamma+\gamma h/4,-1/2-h)\le-1/2$。对每段积分并按时间顺序相乘，得到

$$
\|\delta(t)\|_\infty\le e^{-t/2}\|\delta(0)\|_\infty.
$$

该结论针对外生驱动一致的双状态。θ 低通有独立衰减率。细胞反馈可能改变下一步驱动，完整闭环不继承上述界。若将单步拆成两段后每段都更新 θ，后端点保持的输入也会改变，半群检验只适用于冻结驱动的双状态流。

## 执行结果与口径

- 11 个驱动含通道切点和共振两侧，11 个步长含零、极小值和 $10^6$，配合 6 组初始值，共 726 例。与独立矩阵指数比较的最大绝对偏差为 $2.22\times10^{-16}$。长时极限最大偏差为 $1.11\times10^{-16}$。
- 4,096 组初态与驱动使用 0.231 和 1.372 两段，与合并步进的最大偏差为 $2.22\times10^{-16}$。另取 32 组不同驱动逐段乘矩阵，最大偏差 $1.11\times10^{-16}$。交换驱动顺序实际产生最大约 0.0674 的差异，表明顺序检验具有辨别力。另有 32,768 项累计收缩检查和 39 个非法输入拒绝。
- 输入合法性在 `recurrent`、`envelope` 与 `q24_digest` 的公开入口检查。低层 `advance` 自身只验证时长，调用方还须保证驱动和初态已入域。
- 20 组笔迹被独立编码。输入按分数舍入，输出独立复算每个通道、每个时刻及 27 个低通模态。320 个输入、2,880 个输出 Q24 整数及 60 个分域摘要完全一致。两台机器的整组封装摘要相同。

## Rust 验收边界

按 [共享编码器](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-neuron/src/shared_encoder.rs) 和 [神经元运行类型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-neuron/src/runtime_types.rs) 的字节格式，先写域字符串，再写大端 u64 长度，逐项写大端 i64。共享输入、共享特征、神经元输入各自使用不同的域。共享特征限长 4,096，神经元 tick 输入限长 512，此处特征宽度为 144。按原身份类型要求验证代次非零、编码器摘要非零、请求 ID 长度和字节集合。

第二台机器以 rustc 1.95.0、sha2 0.10.9 离线编译并实际执行了以下范围。

- 原样使用 `bounded.rs`、`identity.rs`、`digest.rs` 与完整的 `shared_encoder.rs`，从 `runtime_types.rs` 原样取出神经元向量摘要及其辅助函数。未用到的配置构造器只补充了所需的两字段类型。测试通过 `SharedEncoderOwnerV1::new` 构造实例。
- 以回放驱动提交 Python 已算好的 20 组向量。Rust 三种摘要均相符，每组由一个共享编码器实例交给两个不同 Cell ID；重复 Cell、改动输入、零代次、非法 ID、零编码器摘要均被拒绝。
- 这覆盖了实际共享编码器的输入检查、输出检查及分发逻辑。没有在 Rust 中执行神经网络本身，亦未构建完整工作区、验证 checkpoint 见证、发放运行凭证或改变生产权限。

## 复现

从本目录执行。第一条只需 NumPy 和 Python 标准库。后两条需将 `HEPTA_REPO_ROOT` 指到包含上述六个固定文件的仓库检出目录。Rust 子集检查需要离线 Cargo 缓存。脚本在临时目录编译，不修改仓库的 Cargo 配置或锁文件。

```sh
python check_stem.py
python check_stem.py --source-root "$HEPTA_REPO_ROOT"
python check_stem.py --source-root "$HEPTA_REPO_ROOT" --rust-slice
```

可选参数 `--rust` 会改用完整工作区的两个 crate。该选项未在本轮运行。测试中局部浮点尾数会随计算库变化，独立输出 Q24、摘要和各项数值阈值由脚本逐项检查。
