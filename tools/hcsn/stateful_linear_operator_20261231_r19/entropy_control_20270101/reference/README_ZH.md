# 原 32 案保留，新增两个稀有尾高费用案例

本目录是首次数值执行前的独立增补。没有读取控制候选源码，没有导入或运行参考/候选。原 `entropy_control_new/independent_qualification/` 下的 32 案及协议已重新核对全部原始哈希，保持原字节。

入口仍是 `independent_entropy_reference.run_reference(case)`，源码与原冻结 167 行版本逐字节相同，SHA-256 为 `daad507d120bb10e0a704f09621d801e8f4cc023e062250a8b732bea88fde6ec`。100 位工作精度参考仍直接使用 CDF 概率和与 `mp.diff`；它没有改成候选准备采用的 survival/erfcx 实现。

`CASES.json` 包含原 32 案的相同数据及随后两案；`API_SCHEMA.json` 只增加两个案例身份，返回结构不变。第 33、34 案为：

| 案例 | β,D,x,a,T,λ,g | h | κ | 完整界与零项 |
|---|---|---:|---:|---|
| `rare_survival_single_event_high_cost` | 20,1,1,1,1,1,0 | 2 | 200 | K=1，p₀,p₁均正 |
| `rare_survival_intermediate_counts_high_cost` | 20,1,1,1,1,1,0 | 1/4 | 70 | K=5，p₀…p₄均正，p₅真零 |

第一案检查普通可表示的 survival 被 `1-G` 抹零后导致价值严重错误；第二案还检查中间计数行被两个舍入为 1 的 CDF 相减抹掉。两案 p₀相同，且有独立 Mills 界保证真实 V<96.25。全部推导、logdiffexp 表达、双差路线和拒绝条件见 `THEORY_ZH.md`。

## 冻结门限

`PROTOCOL.json` 保留原 32 案的普通门、PDE 门、tiny KL 门、原子与终值平移门，不修改其参数。仅对新增两案添加：

- 全部严格正的被动/最优计数概率、ψ、ψ_T/ψ_x/ψ_xx、最优计数两矩：`abs(a-r) <= 1e-8*abs(r)+1e-110`。
- logψ、V、KL、能量、零控制 regret 和 objective：绝对误差≤2e−10。
- 由支持严格判定哪些行必须正、哪些必须真零；完整行均比较，不只比较初态 V。
- 两案 p₀须位于独立 Mills 上下界，V<96.25；第一案还核对由 Mills 界得到的双侧 V 区间。

这些门在执行前确定，不能根据结果调整。新增案例若拒绝或抹掉严格正概率，不能记为扩展通过。修复候选后，原 32 案也应绑定修订候选身份重新回归；旧候选的结果不能替换新候选的回归。

`BASE_CASES_32.json`、`BASE_PROTOCOL_32.json` 和 `BASE_REFERENCE_MANIFEST_32.json` 是原字节证据。归档的 base manifest 中的原相对路径属于原 `independent_qualification/` 目录，不应拿它直接校验本目录同名的 34 案文件；本目录复制件及新文件由新的 `REFERENCE_MANIFEST.json` 绑定。

数学界和数值合同不等于已执行结果。此版本准备阶段只进行 AST、JSON、原始文件保全和哈希检查，科学执行数为 0。
