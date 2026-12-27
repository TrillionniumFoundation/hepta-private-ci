# 共享文本头几何、显式构造与参考执行器独立审阅

## 结论与实际范围

已完整审阅原 `root_direct_shared_text_geometry_v1` 的理论、95 行保存值分析源码和全部七份实际控制/返回；另完整审阅新构造的原未执行版、修后 190 行源码、协议、保全差分说明及 `execute_once.py`。本审阅没有导入或执行这些候选，没有重新计算 U/U64、构造参数或做任何新 affine、模型、codec、native、目标、H、Git 调用。实际保存值只作完整字节身份、JSON 结构和各 SLOT 返回与 RESULT 的一致性检查。小数表直接摘录既存 display 字段。

结论如下：

1. 共享 bias 消除、必要上界 U、firstmax 的严格/非严格边界、原固定四例 U64 包围推导正确。四项实际 U 都为正；只能说该必要条件没有排除，不得说不可行，也不能据此说可行。
2. 给定构造在精确实数 `|db|≤8` 时盒内，两个目标类之间的两行 margin 都为 U/2。要成功选择 ASCII，还需本报告给出的其余 92 类条件；背景类选择并不普遍最优。
3. 当前 parent `text_block.py` 的字节身份与实际 Direct 所准入的 parent 清单闭合。顺序确为 16 个乘积、15 次顺序求和、bias 加、beta 乘、head 加及严格 `>` firstmax。
4. 修后参考源码 `a7cc7ce8…` 与 outer `b741b2fa…` 在本固定八个 row-slot 参考实验范围内未见确定执行阻断。原两处保全问题已在首次执行前修复；旧 `853d6531…` 仍保留且未执行。此结论不是新候选已运行或原流水线已通过。
5. 原 geometry 的 scaled-only 溢出门不是对任意极小 beta 输入都有效的通用 no-overflow 门。固定实际 beta=1 的这四项不受此泛化缺口影响；旧结果与源码保持不变。

## 1. 输入、原始 forward 与身份链

实际 Direct 的 `ADMISSION.json` 原字（1029 B，SHA `20375f27a1aee9696fa7e57de40891f722bba9ab1ab6f72c3d3aca08d14f205a`）给出：

- actual scientific source MF `ff67d70f003666e92e0908be2a337e084b6cc687549b6a595ca4b51ab97db155`；
- admitted parent MF，11974 B，SHA `128951c08f6d2bb6d4127ec041bd16feb087842b118dd6054710c7884a126ec0`。

本机这个 parent MF 的 `vendor/text_block.py` 条目为 14062 B / `ae5e55ef4de77990d876cbff7a4fc4a4194707f6e5d3c8cea3a212757ef84ff2`。本次完整读取的文件逐字匹配；原独立 Direct 审计 `INPUT_IDENTITIES.json` 也记录同一身份。实际保存的 `science_common.py` 明定 OLD_SOURCE_SHA 为该 parent MF；`run_direct_once.py` 在候选导入前运行 `check_sources`，逐个成员核全 SHA，然后从该 parent 的 vendor/core/research/runner 导入。

这给出了源级和实际 admission 的绑定。本 peer 没有重新获取或展开 197 MB 原科学 ZIP，也不把该元数据链称为本次重新验收了全部原 Direct 科学返回。

原 text forward 的相关位置：

- 18–20 行：4 slots、94 classes、16 features、6392 参数词，box=4；
- 46–50 行：beta 是固定有限 F64，`0<beta≤1`，weight/bias 逐词盒约束；
- 174–188 行：Python scalar float，明确各次乘与加，无 BLAS/FMA 假设；
- 190–195 行：按 class 从小到大扫描，仅严格大于时换 best；
- 207–213 行：原完整返回交给外层保全；
- 229–236 行：实际 feature/head 原字和未编辑位置再核。

新参考调用只摘出已保存的 selected slot，而不是再次调用这个 owner/tape/packet 接口，也不复制完整 64×257 head 或生成硬 bytes。其数学顺序相同不等于整个原流水线身份相同。

## 2. Bias 消除与 firstmax 的必要条件

固定一个 slot。设两行目标 ASCII 为 a≠b，

\[
L_{jc}=H_{jc}+\beta(w_c^T f_j+b_c),\quad |w_{ck}|,|b_c|\le4,\quad \beta>0.
\]

令 `d0=H0a−H0b`、`d1=H1b−H1a`、`δ=f0−f1`。两行目标对另一个目标的 margin 和为

\[
m_0+m_1=d_0+d_1+\beta(w_a-w_b)^T\delta
\le d_0+d_1+8\beta\|\delta\|_1=:U.
\]

共同 bias 差在和中精确抵消。这里没有把两行 bias 当成独立可选，也没有丢掉原 head 差。

严格 firstmax 选择目标 t 的充要条件是：对所有较小 ASCII 类 k<t，有 `L_t−L_k>0`；对所有较大类 k>t，有 `L_t−L_k≥0`。由于 a,b 不同，两行对照 pair 中一项必须严格正、另一项非负。因此同时正确必有 `m0+m1>0`，而不是仅 ≥0。于是 U≤0 排除任何理想实数盒内共享 pair；U>0 只是必要条件未排除。若要求两行相同严格 margin μ，则 μ≤U/2。

更精确地，给定共享差权重 `w=wa−wb∈[-8,8]^16`，令

\[
\ell(w)=-d_0/\beta-w^Tf_0,\qquad r(w)=d_1/\beta-w^Tf_1.
\]

bias 差 t∈[-8,8] 的 pair 可行条件：

- a<b 时，须有 `t≥ℓ`、`t<r`；等价于 `ℓ≤8, r>−8, ℓ<r`。
- a>b 时，须有 `t>ℓ`、`t≤r`；等价于 `ℓ<8, r≥−8, ℓ<r`。

完整 pair 可行性还需存在一个这样的 w。U>0 只约束了最优 pair 和，不覆盖有限 bias 区间。例如手写反例 `f0=f1=0, beta=1, d0=−9,d1=10` 有 U=1，但 t≤8 使 m0≤−1，仍不可行。这是解析反例，不是对当前数据的新数值执行。

## 3. U64 舍入包围及其适用域

在各次操作是 binary64 nearest-even 且无 overflow 的模型下，取 u=2^-53、a=2^-1075，可用

\[
|\operatorname{RN}(x)-x|\le u|x|+a.
\]

其中 a 包括 subnormal 的绝对舍入项；REQUEST 中它的 `display:0.0` 只是显示下溢，其 numerator/denominator 原字仍精确，不可拿 display 代替证书。

若真实部分和绝对值 ≤M、误差 ≤E，下一乘积真实绝对值 ≤B、误差 ≤e，则新误差可取

\[
E'=E+e+u(M+B+E+e)+a.
\]

`class_error` 从 `B=4|f_k|` 开始；加 bias 取 B=4,e=0；乘 beta 后取 `beta E+u beta(M+E)+a`；最后加 head 取 `E_s+u(|H|+beta M+E_s)+a`。源码恰实现该保守递推。它包住未知盒内参数的每个有关输出，而不是运行任意候选 forward。

对存储的四个机器输出，margin 的实数和至多

\[
U_{64}=U+E_{0a}+E_{0b}+E_{1a}+E_{1b}.
\]

机器 firstmax 比较的是这些已舍入有限值；这里不额外把差值作一次机器减法。故在该模型条件下，U64≤0 排除同时正确；U64>0 没有给出存在性。

### 通用门的范围缺口

旧 `analyze_saved.py:44` 只检查 `|H|+beta(M+E)+E_s<2^100`。当 beta 很小时，这并不独立保证乘 beta 前的 products/partial sums 有限。解析反例可取 `f[0]=2^1022`、其余零、`H=0,beta=2^-1000`：最终缩放界很小，但合法 `w[0]=4` 的首个乘积 2^1024 已 overflow。未来若把 helper 泛化，应另检查未缩放的每个产品、部分和与加 bias 的界，不修改已封旧结果。

当前四个输入 beta 全为精确 1；此时现有最终界本身包含未缩放的 M+E，因此通过门能排除该 overflow 反例。根另有实际 f 的 L1<2 的观察。本 peer 没有重算 f 的范数，当前正确性不依赖重新执行该范数计算。没有任何全网络 IEEE 误差、其他 beta 或任意未观测状态的认证。

## 4. 已保存四项结果的含义

以下均是原 JSON `display` 摘录，不是新几何求值。每个完整 SLOT 返回与 RESULT 相应 row 逐字段相同；4/4 `both_targets_impossible_in_shared_box=false`，原 beta 均1。

| slot | 目标 ASCII | U | U/2 | 四项误差和 | U64 |
|---|---|---:|---:|---:|---:|
|0|97,105|0.029880618500390255|0.014940309250195127|3.298709354705839e-14|0.029880618500423242|
|1|101,107|0.06444523198728191|0.03222261599364096|3.297967438623603e-14|0.06444523198731489|
|2|111,117|0.09900984547417357|0.04950492273708679|3.3860433645113786e-14|0.09900984547420744|
|3|102,117|0.09900984547417357|0.04950492273708679|3.297225522541366e-14|0.09900984547420655|

原 actual RESULT 37905 B / `f6e2994d6ee426bf787325e0079f78e398f765905e8a73c264fbb62f863e351b`，保存 `passed=true,error=null,complete_slot_returns=4`；保存执行退出0，保存 wall约0.02329秒。`passed` 是本固定分析正常完成，不是可行性通过。

## 5. 显式构造：pair 的精确结论

设 s=f0+f1，v=sign(f0−f1)，sign(0)=0，取

\[
w_a=4v,\quad w_b=-4v,\quad
\delta_b=\frac{d_1-d_0}{2\beta}-4v^Ts.
\]

若 `|δb|≤8`，定义

\[
c_*=4-|\delta_b|/2,\quad
b_a=c_*+\delta_b/2,\quad b_b=c_*-\delta_b/2.
\]

则两个 bias 都在[-4,4]，较大者为4，且该公共平移在固定差 δb 下已最大。代入得

\[
m_0=m_1=(d_0+d_1)/2+4\beta v^T(f_0-f_1)=U/2.
\]

所以 U>0 且 |δb|≤8 足以使本构造的 pair 两边都严格胜出。U=0 不够；其中一个较大 ASCII 必须严格胜出。

构造域失败只排除这一饱和差权重选择，不排除其他盒内权重。例如手写二坐标例 `f0=(1,1),f1=(1/2,1/2),d0=d1=0,beta=1`：饱和构造给 δb=−12；改用差权重(4,4)和 bias 差−6，两行 pair margin 均2，逐类权重±2、bias±3 仍在盒内。这也只是解析反例。

## 6. 全94类的可核充分条件

对非 a,b 的其余92类，令 u=sign(s)，取 `w_k=−4u,b_k=−4`。这些背景类的 residual 在每一行相同，但原 head H_jk 各不相同。定义

\[
G_0=4(v+u)^Tf_0+b_a+4,\qquad
G_1=4(u-v)^Tf_1+b_b+4.
\]

于是目标对背景类 k 的理想 margin 为

\[
D_{0k}=H_{0a}-H_{0k}+\beta G_0,\qquad
D_{1k}=H_{1b}-H_{1k}+\beta G_1.
\]

在构造域合法且 U>0 时，pair 已严格成立。对每行目标 t_j，只要其余背景类满足

\[
k<t_j\Rightarrow D_{jk}>0,\qquad k>t_j\Rightarrow D_{jk}\ge0,
\]

就能保证全部94类 firstmax 选择目标。这对该固定实数构造也是精确的剩余条件。可将背景类按 ASCII 小于/大于目标分组，分别取原 head 最大值；空集合条件自动成立。更简单但略强的充分条件是所有 pair/background margin 均严格正。

背景选择只最小化两个样本 residual 之和 `−4||f0+f1||_1−8`，不保证分别最小，也不保证击败任意原 head。不能只检验 U/2 或只比较两个目标类。

本 peer 没有计算实际 δb、G_j、94类分数或候选参数。这些属于根将启动的新参考实验。

## 7. F64 参数实现与参考精度

±4/0 权重可精确表示。按保存原字的精确 Fraction 求 sign 能避免先作不受控浮点减法/求和；新源码如此处理。理想 bias 是有理数，转成 F64 后一般不精确。新代码先精确形成每个最终 bias，再调用一次 float 转换，没有先把 c 与 δb 各舍入后重复相加。

可等价写成：δb≥0 时 b_a=4、b_b=RN(4−δb)；δb<0 时 b_b=4、b_a=RN(4+δb)。只要精确 |δb|≤8，最终待舍入数就在盒内，且边界±4可精确表示；nearest-even 不会向盒外跳。源码仍逐词检查最后6392个 F64 参数的 finite/box。

但是舍入后的两行 pair margin 不必恰为 U/2。令 q_t 为采用的 bias 字与理想 bias 之差绝对值，背景 bias 误差为0。对目标与类 k，机器 margin 有保守下界

\[
\widehat D_{jk}\ge D_{jk}-\beta(q_{t_j}+q_k)-E_{j,t_j}-E_{jk}.
\]

用同一 firstmax 的严格/非严格规则检查该下界，可得到带舍入的充分条件。原 geometry 只有四个有关输出的误差项，并不是全94类的充分证书。

新参考脚本的另一条有效路径是直接保存所有实际 binary64 中间值和94类输出，再按真实 firstmax检查；同时用 Fraction 求**已舍入参数**对应的实数仿射值，保存逐类 `F64_minus_real_output`。后者不是理想未舍入 bias 构造的误差，也不是整模型误差，更不是 codec 可微性声明。

## 8. 新参考实现、计数、失败与外层

正常构造域路径固定4次 `make_slot`、8次 `forward_reference`。每个 reference有94类；每类16个权重乘积与1个 beta乘，共17乘；15求和+1bias+1head，共17加。因此752类恰有12784乘、12784加；每次严格 firstmax扫描93次，合计744次。

这些是 reference 内明示 F64 算术/firstmax 计数，不是所有程序操作总数：Fraction构造、6392参数转换、752个保存参数实数检查、排序交叉检查、JSON/文件IO均另有真实开销，不能称为零计算。新参考也不是原 BlockOwner/完整模型的一次成功调用。

参数输出为6016个 weight词及376个 bias词，合计6392。成功完整路径预期39个输出文件：REQUEST1、构造请求返回8、参数3、reference请求返回检查24、INPUTS_AFTER1、RESULT1、FILE_MANIFEST1。manifest列出此前38成员，自身不作递归自承诺。若任一 bias 差越域，四个完整构造仍全部保存，8个 reference全部不启动，候选成功false；正常程序完成与研究负结果明确分开。

首次未执行稿 `853d6531…` 的两项发现已修：

- 原 current-class pp/ps 仅在整类完成时登记，修后在开类即登记，affine/scaled/output 分阶段追加；
- 原非有限 float 在 JSON保存前被拒绝，修后以 little-endian 8字节 hex标签无损编码，RETURN先保存，然后 finite后验拒绝。

修订说明明确：强制终止、存储故障或尚未登记/保存的指令窗口不能宣称全部机器步骤 durable；失败时保留已有真实前缀，不把缺失尾部计作完成。此限制与外层非零退出/timeout/不完整输出拒绝一致。

child上限CPU10/15秒、AS256MiB、alarm20秒，单文件2MiB、总16MiB/64件；root outer30秒单次，无重试。outer先核独立源审与source/protocol原字；保存真实stdout/stderr/退出；逐manifest全字读回，核sourceafter及输出数量；同时要求exit0、非timeout、stderr空、execution_passed。`candidate_correct_all_eight`单独报告，不混成正常退出门。

因此本次给出的结论是：修后可进入所声明的有限新参考实验；没有以静审或旧 U>0 冒充该实验结果。即使八项参考均正确，下一步仍需另行真实 owner替换、完整生成、硬bytes/费用/NDU和保存证据验收，且只能说明这两个已曝光开发样本的拟合，不能推到N7或其他样本。
