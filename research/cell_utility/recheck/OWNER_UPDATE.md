# 精确纠错的范围、撤回证明和两端代价

[预案](OWNER_UPDATE_PLAN.md) · [整数实现](owner_integer.py) · [边界试验](test_owner_integer.py) · [地址检查](owner_increment.py) · [结果](owner_increment.json) · [内核](owner_kernel.py) · [云端](owner_kernel.json) · [另一台 CPU](owner_kernel_repeat.json)

**固定地址修改可以用一次外积准确实现。撤回一个地址必须同时改变当前解和余下的对偶向量。** 本轮把参数、对偶、标签、地址、来源一起与只看余下行的重建比较。云端和五台设备的四面板输出全文一致。双精度外积对这四个输入足够，直接把修正加到单精度序列化读出上却得到 571 至 1,086 个不同的参数，即使八条记录仍全对。

## 推导

用 \(s=2^{40}\)，\(A=sX\) 是输入的整数表示。这里的 A 指特征矩阵，与 TensorCell 里未启用的残差矩阵分开。令 \(Y\) 为目标矩阵，行是地址，每个输出目标为正负四。用无分数消元构造

\[
G=AA^T,\quad d=\det G>0,\quad Q=\operatorname{adj}G,\quad Z=QA,\quad N=Y^TZ.
\]

则 \(W=sN/d\) 满足 \(XW^T=Y\)，各行都在线性输入的行空间里。任何其他可行解仅能增加一个和该空间正交的分量，故这是唯一最小范数解。修改第 i 个标签行，只需给 N 加上标签差列与 \(Z_i\) 的外积。此结论依赖特征冻结、非奇异 Gram 和从零求出的原解。

删第 i 行时记 \(J\) 为保留集，\(p=Q_{ii}\)，\(h=Q_{Ji}\)。按分块求逆再取余子式，新的量满足

\[
d'=p,\quad Q'=(pQ_{JJ}-hh^T)/d,\quad
Z'=(pZ_J-h Z_i)/d,\quad N'=(pN-Y^TQ_{:i}Z_i)/d.
\]

最后一式中 \(Y^TQ_{:i}\) 包含被撤行，恰好消去该行贡献。结果等同 \(Y_J^TZ'\)。中间除法要求余数严格为零。删空后没有活动模型。恢复时，对新特征行 \(a\) 定义 \(g=Aa^T,t=Qg,p=d aa^T-t^Tg,v=da-t^TA\)。若 \(p>0\)，新行放在末尾时新行列式为 p，新伴随矩阵的旧块为 \((pQ+tt^T)/d\)，末列为 \((-t,d)\)。新对偶的旧块为 \((pZ-tv)/d\)，末行为 v。再按键还原顺序。依赖输入、非有限值、形状不符或冲突来源均拒绝。

## 可复验范围

四组均由[原样本](OWNER.md)构造。语义键 0 修订影响 7 个输出行，技能键 0 影响 4 行。前后互换、撤掉更正键后相同、各 8 个单删和恢复、各 28 对双删的两种顺序均与保留集重建一致。包括两组纠错前后，共 32 次单删、112 组双删。并非 144 个独立训练任务。对精确解执行一次舍入，最大目标误差约 1.13×10⁻⁷，按舍入参数的有理点积计算。另用单精度逐项有序累加，四面板所有结构仍全对，最大误差约 3.10×10⁻⁶。没有运行真实撤销系统，保留集重建也不能证明训练历史、其他副本或服务已删除。

## 数字内核计时

每台机器单线程，各方法预热一次、轮换九轮。下表列中位微秒，每格先云端 NumPy 2.3.5，后独立 CPU NumPy 1.26.4。正向是原值到纠错，反向是恢复。内核输入已在内存，不含完整 TensorCell、持久化、网络和授权。单精度差异按字计，两机一致。完整 SVD 与双精度缓存外积相对整数解一次舍入的差异均为零。

|方向|双精度缓存准备|SVD 重解|缓存外积|单精度外积|单精度差异|
|---|---:|---:|---:|---:|---:|
|语义正|360 / 279|163 / 107|24 / 24|14 / 11|1086|
|语义反|394 / 311|162 / 117|30 / 23|15 / 11|1070|
|技能正|534 / 354|315 / 211|36 / 39|17 / 22|748|
|技能反|353 / 342|164 / 175|37 / 36|19 / 23|571|

双精度缓存含全体对偶和未舍入读出，分别 61,440 和 110,592 字节。仅存一个地址的单精度对偶和原读出为 19,968 和 44,544 字节。整数版本的行列式占 631 位，连同伴随矩阵、对偶及读出分子只按绝对值有效位合计约 456 万或 818 万位，实际对象更大。另一台 CPU 的整数纠错连舍入中位 6.21–18.05 毫秒，整数重建 18.09–45.76 毫秒。整数撤回在四格中有两格比余下行重建慢，不能认定删行必然更快。

## 独立验收

[另一个仓库的验证器](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/de30e4cc122747f114dd1ad61e27c3e039611ab3/qualification/trajectory-useful-learning/minimum_readout.py)只拿当前整数特征、目标、系数 \(C=Y^T Q\)、分母和交付参数，不依赖消元器。它核对行空间见证和插值，用相邻浮点数的精确中点核实每一项舍入。

[运行器](owner_witness.py) · [结果](owner_witness.json) · [耗时](owner_witness_ns.json)。共通过四面板各 37 份，检查 1,136,640 个权重，拒绝 148 次单字节改动、144 次用未撤模型冒充撤后状态以及 8 次旧证据或旧参数与新标签错配。按面板的验收中位 23.76、23.23、56.36、53.61 毫秒，尚未含证据生成、输入、网络或独立进程启动。直接叠加在毫秒级更新上会显著改变整体成本。标签与特征仍仅在本地。没有授予任何工作凭证。

在研究目录下，REPO 含原始对象，OUT 为新的临时目录，CHECK 为已通过公开项目预检的指定版本 minimum_readout.py 的绝对路径。

~~~sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B -m unittest recheck.test_owner_integer
python -B -m recheck.owner_data "$REPO" "$OUT"
cp recheck/owner_integer.py recheck/owner_increment.py recheck/owner_kernel.py recheck/owner_witness.py "$OUT/"
(cd "$OUT" && python -B owner_increment.py) | cmp - recheck/owner_increment.json
(cd "$OUT" && python -B owner_kernel.py > measured.json)
(cd "$OUT" && python -B owner_witness.py "$CHECK" 2> measured_ns.json) | cmp - recheck/owner_witness.json
~~~

[留一反例](OWNER_STOP.md)仍然成立。[后续计划](OWNER_TABLE_PLAN.md)将核查能否提前验证所有二值标签列并摊薄在线成本。
