# 实现与原 v1 的精确边界

| 新入口 | 直接使用的原证据/实现 | 新工作 | 禁止推论 |
|---|---|---|---|
| `source_snapshot`, `admit` | 原 source MF、ZIP、reader、residual、v1 全20成员、原正常进程两流 | 全字身份、ZIP SHA/CRC/EOF、同 case 关联 | 不导入 ZIP 中 solver；不重复科学 |
| `load_analysis_helper` | 原 `analyze_saved.py` 22680 B / 268aa8ed… 的完整副本 | 1 次正式计数的纯分析 import | 不将 import 写成 0；不进入原 main/enclosure |
| `greedy_fill`, `Fills.call` | 保存的 Fraction 概率盒和系数端点 | 最多32次、每次最多5坐标的线性极值；请求/返回在断言前保存 | 不是新的神经或组合目标求解 |
| `Trace.meet` | 原 v1 对应区间 + 新严格表达式 | 全882次相交及失败前缀 | 空交集不能回退或放宽 |
| `enclose` | 原真实 exp/log 来源、gamma/d与原所有中间/最终区间 | simplex S/mu，pair kappa/V/Cov，等价 Q/eta，optimal-only tau | hat tau 不用驻点式；不求导公共 shift 分支 |
| `case_value`, `after_return_checks` | 原五案例、原最终误差上界 | 5完整返回；4收紧；C02保持空；逐项非增加1173普通检查 | 不要求严格改善、不扩大案例 |
| `Store`, `main` | 原 v1 文件耐久语义 | 112文件/16MiB硬cap，实际返回与ACK分列，固定一次root请求 | 不替代实际进程exit0/全流/外层归档 |

原 helper 一字未改，原目录也没有写入。新代码和冻结输入表另立 source MF。对原函数的改动不是补丁注入：没有修改 `v1_analysis.py` 的全局常量；新 `Store` 和新程序的额度在本 profile 独立声明。

新范围和 v1 原范围的对照逐字段保存在每个 case 的 REQUEST（完整 v1 返回）与 RETURN（完整新范围、全部 meet、旧新 error）。κ、μ、Cov 在 v1 中没有独立命名返回，新记录明确称 `v1_expression`，只使用原保存中间值按旧等价表达式作有理区间计算，不伪造原 producer 曾返回这些字段。

源级未执行的计数推导：正 gamma 的3/3/3/5动作四例，一例最优/hat交集共 `24+19n+10n²`；共882。每个案例的 subset 数 `8n²+16n+4`；四例656。error 比较一例 `2n²+2n+8`；四例164。所有这些是预声明成功门，必须由未来实际原件计数验证；AST 不等于已通过。
