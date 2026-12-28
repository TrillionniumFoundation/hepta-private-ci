# Whitening 整体误差：Root 独立核验

## 已解决的数值论证

固定 binary64 输入视为其准确二进制实数，原方程为 zL=s。
Root 独立通过 2,891 项检查，重建全部 9 例、13 个 interval 层、33 次坐标递推和 148 次向外 grid 舍入。
没有调用提供者的核或 checker，也没有新增 H、Rust、Reader、模型或 owner 执行。
这闭合了“旧量化误差字段没有覆盖 whitening 求解误差”的反例及有界严格包围参考；生产 Rust 改造仍独立推进。

原域没有最小正对角或条件数限制。令
\[
r=(2^{54}-1)/(3\,2^{54}),\quad L=\begin{pmatrix}2^{-40}&0\\1&3\end{pmatrix},\quad s=(r,1).
\]
旧 binary64 shadow 得 (0,r)，第一 Q24 raw 为 0；准确解第一坐标为 −1/49152，正确 raw 为 −341。
真实 residual 的第二项为 2^-54，而同精度乘法 3r 舍入为 1，浮点 residual 可以显示为 0。
所以只检查 shadow 的量化误差，或用相同精度得到的零 residual，不足以保证真实原坐标。

## 可实现的误差传播

用准确 residual r=s−shadow·L，真实误差满足 eL=r。
从后向前取
\[
b_j=(|r_j|+\sum_{i>j}|L_{ij}|b_i)/L_{jj}
\]
即有 |e_j|≤b_j。完整 raw 误差应包括 b_j+|shadow_j−raw_j/2^24|。

严格参考同时直接传播三角方程区间，所有乘、加、减、除都在固定 2^-64、2^-128 grid 上向外舍入。
区间须整体落在原 maxZ 内；两端准确 ties-even 的 Q24 结果相同，才可以采用。
不能裁剪区间、扩大 maxZ、放松 EPS 或擅自允许 exact fallback。

反例在 p64 的第一坐标为 [-342,-341] Q24 tick，仍未决；p128 才唯一给 −341。
四个 signed half 例在两个 grid 都跨舍入边界，只有预先允许的 exact fallback 后才依次取 0、2、0、−2。
不允许 fallback 的同一 half 例明确未决；真解 200 超过 maxZ100 被拒绝；zero diagonal 在求解前拒绝。
OriginalIncrement 的准确原词转换保持 signed ties-even。

有限精度不保证原域所有输入都得到唯一结果。极小正对角、消去和位宽增长可以使区间过宽或达到预定预算。
未决不启动新下游任务，已发生求解、验证、细化等成本仍保留。

## 原失败与继任

原入口封源 381ac9debc91094fce70f9d9492071c6f3dafa20，完成首例的求解后，checker 在第52项把一行和整个单行矩阵比较，停止；其余8例当次未执行。
继任 c6b93431a2591f26fcdf48f8b63260a38524e2ad 仅将 checker 的 expected.legacy_raw 改为 expected.legacy_raw[0]，更新相应来源元数据并保留完整原失败。
Root 核数值核心、9输入、域、预算、期望数均未变，首例新旧实际输出全等。
继任入口一次完成9例及395项原 checker 检查。总数是一次原失败加一次继任，未抹去失败或虚构一次无失败运行。

Root 首次检查把 STATIC_CHECKS.json 也要求原字不变，124项后停止。
修正为精确核其 schema、checker key/bytes/SHA 和原 entry 元数据更新，其余字段全等；科学输入与输出未变。
初始 Root 错误及修正保留在本目录，不重跑数值目标。

## 证据

完整交付 blob f92893ada54a1da3860c01478d760ffc28a58191，165418 bytes，SHA256 abc88c0cac5827f5bfc067a048e1acd247659086dc1d4d37a52fd84a5d516ac1。
继任结果58230 bytes，SHA256 441e55f579da76cd887af999e7d538877da12326d9a26dd51a7aec3345be24b8。
原 Rust blob 23e9ef7089e59b5e7fdeafd1a8a8d26751deebc6，12441 bytes，SHA256 634634d71ec56da240fb89449705d6334cb3b78fa62a694969f6cc6872a450b1。
原API、身份和authority gate没有被参考程序替代；参考只验证固定-bit数值方程。宿主3ms/10ms记录不是生产性能结论。
