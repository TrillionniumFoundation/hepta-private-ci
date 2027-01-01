# 固定作者源码的窄修复与隔离拼接合同

## 1. 身份、执行边界与入口

原件为 `ahmedehabb/wsp-compiler` 固定提交 `90f9f4aa60c087e9e13657a148a26fc40fb9c918`。MIT 许可和 `_validation.py` 原字保留，`original_source/` 不修改。新包在 `strict_source/`，可作为独立包 `wsp_strict` 加载。

本轮只有源码读取、确定性文本修订、标准库 AST 检查、散列和封存。未导入 NumPy、Torch 或作者模块，模型编译、前向、拼接、RNG 与科学调用均为零。Root 冻结并唯一派发后续有限实验；本包不提前认证实际结果。

入口为 `mlp_backend.MLPCompiler`、`python_mlp.compile_python_mlp` 和 `strict_contract.guarded_splice(base_layers, patch_layers, *, splice_fn)`。guard 全部通过才调用一次显式传入的 `splice_fn(base_layers, patch_layers, select='tail')`；允许原作者函数的透明计数 wrapper，不导入另一拼接器，不重试。

## 2. 五处字面修订

| 原文件与行 | 修订 | 有效范围 |
|---|---|---|
| mlp_backend.py:222 | MLPAffine 的 `abs(v)>1e-12` 改为 `v!=0` | 保留非零有限 Python 浮点系数 |
| mlp_backend.py:294 | ReLU CSE 新键用 `float(...).hex()` | 不按九位小数合并不同有限参数 |
| mlp_backend.py:296 | 既有候选键采用同一规则 | 登记与查找一致 |
| python_mlp.py:140 | max 左常数捷径只接受 `float(acc)==0` | 非零 tiny 常数保留 |
| python_mlp.py:142 | max 右常数捷径只接受 `float(b)==0` | 同上 |

其余作者源码保持原字。LinearExpr、FeedforwardPolicy、tanh、splice_patch、一般 Python 语法及其他 API 未被本修复认证；原 LinearExpr 的同类 epsilon 删除仍在。这不是整个库正确性声明。

取 $c=2^{-42}$。原删除规则将 $cx$ 变成零，$x=1$ 即改变实数函数。新规则保留该有限可表示系数；精确正负零可删除，因为有限实数输入下数学贡献为零。它不承诺有符号零传播、NaN/Inf 行为或任意高精度常数转换无舍入。

有限 binary64 的 `float.hex()` 精确表示其值，相同键的索引、系数和偏置相同，故仿射式相同。原 `round(...,9)` 将 0 和 $2^{-32}$ 都舍为零，新键区分二者；偏置正负零也保守地区分。NaN/Inf 和外部可变表达式不在保证域内，新键不恢复此前常数计算已丢失的信息。

例如 `ReLU(x+δ)-ReLU(x)`，δ=$2^{-32}$，实数 $x≥0$ 时为 δ。新键排除错误合并，但 F32 在 $x=1$ 的加法舍入仍可使结果相消。必须分别报告实数 oracle 与 F32 结果；这不是全部数值误差的修复。

实数恒等式 `max(a,b)=b+ReLU(a-b)` 成立。只有常数恰零时可用 `max(0,b)=ReLU(b)`；`max(2^-42,0)=2^-42` 不能因 epsilon 返回零。两处修改不扩展 AST 语法，也不认证浮点减法精确。

## 3. 矩阵方向、尾部槽和足够隔离条件

只接受层序列 `(W,b,act)`：`W[in,out]`、`b[out]`，隐藏激活严格为 `relu`，head 为 `linear`。普通 NumPy ndarray 的 dtype 是原生 F32/F64，所有参数有限、相邻形状一致、维度非空。至少一层隐藏层，patch 深度不超过 base，输入输出维相同，逐层 patch 宽度不超过 base。

较浅 ReLU patch 会由原 splicer 补单位矩阵、零偏置 ReLU 层。隐藏输出非负，所以补层是实数恒等；guard 使用相同的补层宽度排程。零隐藏层、tanh 和 linear 隐藏层均拒绝。

记第 l 隐藏层尾部选中槽为 S_l，其他槽为 K_l。原 splicer 首层覆盖选中列及偏置；后续层清零到 S_l 的所有列和从 S_(l-1) 出发的所有行，再插入 patch 子块及偏置；head 覆盖选中行并加 patch head 偏置。因此需要：

```
每个隐藏层间 l=2,...,L：W_l[S_(l-1), K_l] == 0
原 head：W_(L+1)[S_L, :] == 0
```

这里逐元素精确比较零，正负零均通过，不使用容差。无需原 K→S 为零：其入边将被覆盖，而原 S 已不能通过保留槽或 head 影响原输出。

证明按层归纳。第一层 K 的列及偏置未改，故 K 激活等于原 base；S 激活等于 patch。若上一层结论成立，本层 K 原先从上一层 S 接收的权重全零，清零这些出边不改变 K 的仿射式，K→K 子块和偏置也保持，因此 K 激活仍等于 base。S 的其他入边已清零，子块及偏置等于 patch，所以 S 激活等于 patch。ReLU 恒等补层遵循同一归纳。原 head 选中行全零，原输出仅由 K 和原偏置决定；新 head 额外加入 patch 的 S 读出和偏置。于是所有有限实数输入上：

$$F_{new}(x)=F_{base}(x)+F_{patch}(x).$$

这是充分而非必要条件；线性抵消可能允许其他修改，本 guard 保守拒绝。它也不声明任意真实网络都存在隔离尾部容量。

## 4. 字节所有权和浮点范围

guard 先复制各数组，在同一份私有快照上校验和调用原 splicer，不向 callback 传调用者可写数组。因此 guard 拒绝或 callback 异常都不回写调用者数组；callback 正常返回的结果仍由其原接口给出。此所有权合同不保证外部线程不会同时修改自己的数组。callback 必须绑定原作者 list 路线或透明计数 wrapper，不能靠 caller 声明给任意其他代码授信。

原 list splicer 将参数转为 F64 副本，F32→F64 扩展精确，但偏置相加、网络层求值、再转 F32 或改变求和顺序会舍入或溢出。本证明不推出 `eval_F32(new)==eval_F32(base)+eval_F32(patch)` 位相等，也不保证所有有限输入的机器输出有限。实际例需另记录 dtype、顺序、残差和输入域。

## 5. min_norm 的 off-trigger 反例

一维单隐藏层基函数为 `ReLU(x)+(1/8)*ReLU(-x)`。head 出边权重为 1 和 1/8。占一槽的零 patch 在 min_norm 下覆盖第二槽，得到 `ReLU(x)`。在预设触发域 x≥0 两者相同，在 x<0 丢失 (-x)/8。这个原操作的代数例说明低范数不等于无影响；没有运行模型。tail guard 因选中 head 行 1/8 非零拒绝。若该行原为零且所有 S→K 出边也零，则上述隔离证明适用。

## 6. 阈值 margin 与门值域

原 `step(z,k)` 是 `ReLU(k*z+1/2)-ReLU(k*z-1/2)`，k>0。只有隔离域 `abs(k*z)>=1/2` 上才严格二值：负侧零、正侧一。比较 x>t 使用 z=x−t。复合 AND/OR/NOT 需要每个原子都满足相应隔离条件，才能当布尔运算。

阈值 z=0 时 step=1/2。前端将 `>` 与 `>=` 编译为同一结构，Python 二者却在等号处不同；同一连续网络不可能在全连续域同时精确实现两种非平凡不连续分支。margin 域排除了等号点，不能删去该前提。分数 flag 的值门也不是一般线性插值器。

作者 gate 的原 docstring 已声明 `abs(val)<=M`。公式为：

```
G(f,v;M)=ReLU(v+M*f-M)-ReLU(-v+M*f-M)
```

在 M>0、f∈{0,1}、abs(v)<=M 下，f=0 的两个 ReLU 均零；f=1 时两者差为 v。因此它精确实现二值乘法。f=0、M=50、v=60 给10，v=-60给-10，是违反 caller 值域的泄露例，不能称为作者声明域内公式错误。

若真实允许值域是 [-60,60]，对独立 flag/value 双输入的这个局部门，将两个 flag 系数及两个偏置从 50,-50 改为 64,-64（四个参数字）可恢复该域的实数门。融合/提升后的实际网络是否仍对应四个物理字须检查编译产物，不能从局部式泛化。本源码没有改 gate、默认 M 或 sharpness，四字编辑的实际检查留给 Root。

## 7. 有限实验与全库资格分开

Root 最终预定24次编译、48次 Torch RNG 状态观测、26个 Torch 实例（含2深拷贝）、28批/256行 Torch 前向、90条记录、4次 NumPy splice 和12批/84行求值。新增 tiny_floor=max(x,2^-42) 的原版/严格版乘 F32/F64 四组编译与前向；每组7个 dyadic 输入。guard 的4次尝试预定2拒绝2接受，仅通过分支调用所传原 splicer。这些是后续检查目标，不是本源包已完成结果；本轮目标调用均零。

有限例定位特定编译语义和写集缺陷，不替代任意输入完整精化证明、真实 checkpoint 收益、全部作者 benchmark 或一般浮点可靠性资格。固定函数、固定域、实数恒等式、机器误差、调用计数及生产采用应分别报告。

原20次编译草案及其证明封存于未执行历史树 24672f45a5b5f6e49a77b0bcc9d81e796fad51a0；本次仅更新实验计数，五处补丁与 guard 源码原字不变。新 tiny_floor 直接测试右操作数为非零常数的路径；左常数零判断修订另有同一实数恒等式的静态证明，不冒称单独执行了其非零常数例。
