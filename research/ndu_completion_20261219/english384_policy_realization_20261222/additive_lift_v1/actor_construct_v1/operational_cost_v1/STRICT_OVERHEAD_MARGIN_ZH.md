# 原始区间给出的费用—时延充分条件

本页只对已保留区间做精确代数接合，没有新增策略、训练或 flow 执行。

采用同目录 ACTOR_OPERATIONAL_COST_INHERITANCE_ZH.md 的全部轨迹、条件律、held preference、可行性与共同值盒前提时，新实现的损失不超过

\[
3\left(K_{\max}+\frac{3D_{\max}}{32}\right).
\]

已接受的 joint96 与 retained K1024 比较给出严格差值下界

\[
g_- = \frac{21177215078063702773319556223}{2535301200456458802993406410752}.
\]

因此保留原改善的一个充分条件是

\[
K_{\max}+\frac{3D_{\max}}{32}
< \frac{21177215078063702773319556223}{7605903601369376408980219232256}.
\]

若没有 setup 附加费，且每次 query 额外费用为 \(\kappa\)、每路径至多三次 query，可以将左边的 \(K_{\max}\) 替换为 \(3\kappa\)。这个条件是开销准入阈值；目前没有把未知开销填成零。

此差值同时含 task head 与已选表的变化，不是单独 actor 更新的因果收益。\(D_{\max}\) 使用原图时钟单位，未由任何 host 墙钟测量标定。新增时延一旦改变 deadline、legal mask、control input、失败概率或任务结果，应重建与验证对应执行模型，不能使用此界。

原始区间来源：接受提交 877feda3aeebb0769e93dce00d16da0eb722d29a 的 VALUE_COMPARISON.json；Root 核对 lower(current)-upper(retained)=g_- 的整数恒等式。两篇同行稿保留其源码阶段的原始时态；后续 grid 资格与 actor 独立整数验证分别位于 bf290f1d69c54d409bb0c68f5444d3cf4f5243fc、f757df0973ae4f3df12351bb650adf1f4c0819ae。
