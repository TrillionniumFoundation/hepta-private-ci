# 严格二原子 C0 前向与 B2 保存点数值差

## 1. 状态和输入范围

本片是独立 SOURCE-ONLY 包，尚未导入或运行候选函数。前一个保存词审核已经由根代理独立执行，但本片不回放它，也不把其通过当成本片的执行结果。

唯一实际数据来源仍是已发表 B2 `RESULT.original.json`，1,311,551 B，SHA256 `1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a`。新增消费仅限该原件中已经保存的硬评分结果、原 native 输入词、原路由/动作数组字、历史浮点输出及费用。没有访问新 target 文件、重放评分、调用模型或 native worker，也不推断 Qhat。

这里用 `rho,kappa,A` 表示公开 JSON 系数重新编码为 F64 后的精确有理数。它们并非另行取得的原 typed-capture 系数词。原 native 六词及动作、路由 ndarray 的 `data_hex` 则按保存字节核 SHA 后直接解释。各项来源在返回中分别标记。

## 2. 同一 raw law 下的严格实数 score

给定正原 raw weights 和两个不同原增量，按精确有理数定义

\[
q=w_-/(w_-+w_+),\quad p=w_+/(w_-+w_+),\quad d=x_+-x_->0,
\]
\[
Q=qv_-+pv_+,\qquad Z=(v_+-v_-)/d.
\]

这是同一二原子实数回归律；没有把 covariance 强设为 1，也没有使用 native 舍入的 mean/Z 返回代替它。

固定共同盒 `I=[-7/20,1]`，宽度 `W=27/20`。每次前向要求孩子均在 I，`rho,kappa,A>=0`，以及

\[
\min(p,q)d^2-2AW>0.
\]

令 `R(z)=tanh²z`。`|R'(z)|=|2tanh z sech²z|<=2|z|`，故在整盒上

\[
\partial_{v_-}(Q-AR(Z))=q+AR'(Z)/d>0,
\]
\[
\partial_{v_+}(Q-AR(Z))=p-AR'(Z)/d>0.
\]

把两个孩子同时取为其最小值、最大值时 Z=0，因此实数 score 满足

\[
S=Q-A\tanh^2 Z\in[\min(v_-,v_+),\max(v_-,v_+)].
\]

这正是下述 score 区间相交所使用的独立已证明范围。若全盒门不成立，程序在 exp 调用前拒绝；不会用相交掩盖未证明的范围。

## 3. exp、tanh 与跨零平方

逐字继承 `action_ce_intervals.py`，SHA256 `c5bdcc79d8f3de0c5a61bb7ed599642437dbdcdab62ed31d51e94d9759e96a37`。只调用其既有 `exp_point` 与 `logsumexp_enclosure`，不新增浮点 exp/log 或 tanh。

固定 `|2Z|<=64`。若严格 exp 返回 `exp(2Z) in [eL,eU]`，其中 `0<eL<=eU`，由于 `(e-1)/(e+1)` 在正实数上递增，

\[
\tanh Z\in[(e_L-1)/(e_L+1),(e_U-1)/(e_U+1)].
\]

平方函数不是全域单调。若 tanh 区间跨零，下界必须是 0，上界为两端平方最大值；否则取两端平方的最小、最大值。设所得风险区间 `[rL,rU]`，则

\[
S\in[Q-Ar_U,Q-Ar_L]
\cap[\min(v_-,v_+),\max(v_-,v_+)].
\]

先保留 exp 的完整 API 返回，再保留 tanh、平方、未相交 score 与最终 score 区间，最后才断言相交非空。原 N=64、192-bit 向外取整和参数域不变。

## 4. 固定 192 步有理反解

定义

\[
F(y)=(1+\rho)y+\kappa y^3.
\]

`F'(y)>=1+rho>=1`，所以 F 是全实数严格递增双射。初始括区固定为

\[
[a,b]=[\min(0,v_-,v_+),\max(0,v_-,v_+)].
\]

由系数非负、F 为奇函数，有 `F(a)<=min(children)<=Slo` 与 `F(b)>=max(children)>=Shi`。因此分别对 `Slo`、`Shi` 进行 **恰好 192 次**有理二分，得到两个目标根的闭区间。中点恰好命中时把两端设成该点，仍完成剩余固定步骤；不会按结果追加迭代。

最终总根区间取下目标括区的左端和上目标括区的右端。每个目标完整保存原初始括区、最终括区、实际有理 `F(left),F(right)` 和

\[
F(left)\le target\le F(right).
\]

总证书给出

\[
F(root_L)\le S_L\le S\le S_U\le F(root_U).
\]

每次目标反解固定 192 个中点多项式值，另有初始两端及最终两端各两个，共 196 次有理多项式计算。每个前向两个目标，共 384 步、392 次多项式计算。所有中点轨迹**不**额外保留；证书是完整函数返回和最终精确 F 不等式，协议不声称保存了未返回的循环局部值。

若初始宽度为 D，根区间的理论宽度界是

\[
2D/2^{192}+(S_U-S_L)/(1+\rho).
\]

程序同时检验此界及预先固定的 `2^-160` 宽度门。超出就保留失败，不增加步数或放宽位数。输入及显式有理多项式预算为 32768 bit；继承 strict exp/log 内部的既有算法不修改。

## 5. 两套固定孩子参考

对原 16 个记录分别算两次，law、增量、投影系数与费用均相同。

**原孩子词参考**：使用 `native_primal.input_words[4:6]` 的精确实数值。它隔离了进入 native 前已经发生的孩子舍入；不会重用旧 primal handle 或 native factor。

**原硬收益的 canonical 参考**：来源代码按 modality 的 `(-,+)` 顺序向 `actual_external_net_fractions` 追加

\[
net=gross-terminal-current-dynamic-critic.
\]

因此索引 `1+2m:3+2m` 加回 `current[m]+dynamic+critic`，恰好重建 `gross-terminal`，而非 gross。本片保存这一步完整有理运算以及原孩子词与 canonical 孩子的精确差。再加一次 terminal 只用于验证原 gross 属于 `[0,1]`，不会把它作为前向输入。

Stop 对应第一项 external net。其 precritic 值为

\[
Stop=external[0]+critic=gross-static_{15}.
\]

两套参考使用同一个精确 Stop。任何孩子词、模型或价格都不修改；这里仅解释已经保存的原评分。

## 6. 逐层历史点差与费用

每个严格根区间返回后，分别同历史 `scalar.value`、native record 的 `values[0]`、原 action 数组词比较。

| 历史量 | 对应实数参考 |
|---|---|
| `scalar.value` 的公开 F64 投影 | 严格根 y |
| `values[0]` 的公开 F64 投影 | y−current |
| action 原数组词 | y−current−dynamic |
| 行级 `recursive_ndu` 的公开 F64 投影 | raw action CE−critic |

保存点 t 相对参考区间 `[lo,hi]` 的有符号差为 `[t-hi,t-lo]`，绝对差上界为两端绝对值最大值。它是这些固定保存点的数值差，不是所有孩子、参数、状态或策略上的统一 epsilon。与 canonical 参考的差还包括孩子输入的旧舍入影响。

保持 `PRICE=1/2000`、原 F64 emit/refine/extra 的精确分数、visible counts `16459/16455`、全部静态/terminal/current/dynamic/critic 费用。terminal 已在孩子中；current/dynamic 在 F 逆之后；critic 在行级 CE 之后。后置费用系数是 1，绝不乘 `1/F'` 或移入 C0。

## 7. 严格行级 CE

从保存的 `<f8` routing 数组原 40 字节获得五个 log 词，固定为精确实数 `ell_a`。每行一次严格 logsumexp 得到原 raw mass 的 `log M` 区间。

给每个 action 的严格上下界，分别调用既有 logsumexp 得到

\[
L_{low}=\log\sum_a e^{\ell_a-4Q_{a,lo}},\qquad
L_{high}=\log\sum_a e^{\ell_a-4Q_{a,hi}}.
\]

CE 对各 Q 单调，故 raw 行参考区间为

\[
[-L_{low,hi}/4-critic,\ -L_{high,lo}/4-critic].
\]

规范化参考则使用 `(log M−L)/4`，取对应向外端点后再减 critic。四行、两套孩子参考都返回 raw 和 normalized 两种行值；不以其中一个覆盖另一个，也不从 Q 推断 policy。每次 strict API 的完整输入/返回都单独保留。

## 8. context 缺词与自选的等权参考

原 `_context` 使用机器 `-np.log(2)` 构成两个相同 log 词，但本地 RESULT 没有该实际词。本片不在本机重算它，也不把 `logsumexp(0,0)` 当它的原字节。

为给出可复核的全局参考，另明确选择概率恰为 `(1/2,1/2)` 的实数 context。用严格 `logsumexp(0,0)` 表示数学 `log 2`，对两个行区间的上下界应用相同严格公式。baseline/shared × 两个孩子解释 × raw/normalized 行解释，共 8 个明确标注的等权 context 参考。

若原机器 context 公共词为 ell，其实数 raw 偏移为 `(ell+log 2)/4`，目前未知。因而历史 machine root 减本片等权参考的区间，**包含未知 context normalization shift，不能称作纯 IEEE roundoff**。当选用 normalized 行参考时，还包含已知但非统一的各行 raw-mass 模型差异；没有把这些行偏移先平均后从根扣除。

## 9. 可附的实数局部反向公式

在相同固定 law、系数、盒内且 gate 严格为正时，根可微，两个 child 导数为

\[
\frac{\partial y}{\partial v_-}=\frac{q+AR'(Z)/d}{F'(y)},\qquad
\frac{\partial y}{\partial v_+}=\frac{p-AR'(Z)/d}{F'(y)}.
\]

它们严格正，和恰为 `1/F'(y)<=1/(1+rho)`。本片没有实现或资格这些 adjoint 数值，也没有据此宣称硬 decoder 可微；先完成严格前向即可。

## 10. 固定小矩阵及边界

合成四组：常孩子的独立已知 cubic 根 `1/4`；raw weight 总量 3、A=0、线性已知根 `7/27`；跨零平方区间；全盒正性门失败且 exp 前拒绝。随后固定 16 个保存记录各两套参考。它们是同一轮的语义组，不是独立模型实验。

成功固定计数：35 次严格前向请求，34 返回、1 预声明拒绝；34 次严格 exp；68 次目标反解、13056 二分中点步骤、13328 多项式计算；37 次严格 logsumexp，其中 4 行质量、16 action 上下界、1 数学 log 2、16 context 上下界；8 行参考和 8 context 参考。零新目标、模型、native、评分、Qhat 或采样调用。

沿用已审 create-only 外层：child wall 55 秒、CPU 40/45 秒、AS 512 MiB；32 MiB 子输出、8 MiB 单文件门。外层归档/全字 CRC+SHA 读回在 child 之外。失败不自动重试；完整首错与返回前缀、来源前后身份和 stdout/stderr 都保留。没有 measured speed、全图 IEEE、全域 critic 误差、真实 regret、生产收益或共享 NN 全局最优声明。
