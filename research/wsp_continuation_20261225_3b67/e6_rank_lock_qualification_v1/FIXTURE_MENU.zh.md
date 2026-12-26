# 固定 rank 合成菜单：尚未执行

记 `d=2^-1074`，`P=19·2^-52+2d` 为 A=1 时的pair界。`PAIR_NORMAL=0x3cf3000000000000` 精确表示 `19·2^-52`；配上bias raw2即可制造精确Δ=P，不把P舍入后作为输入。所有字均为手工常数。

| 返回案例 | 预期整体 | 核心边界 |
|---|---|---|
| 已知双RN舍入反例 | UNPROVED | 中心相同但u/b交叉，两个证书都失败 |
| 低索引、Δ恰P | PROVED | 统一界允许等号 |
| 高索引、Δ恰P | UNPROVED | 必须严格超过P |
| 高索引、Δ=P+d | PROVED | 最小次正规增量仍按精确值保留 |
| 相同函数、旧低索引 | PROVED | 只能由分量单调性给弱tie证书 |
| 相同函数、旧高索引 | UNPROVED | 同函数不能证明高索引严格获胜 |
| 分量仅多d、旧低索引 | PROVED | 统一界失败但分量门成立 |
| 分量仅多d、旧高索引 | UNPROVED | 不能把严格输入变成严格输出保证 |
| u/b有tradeoff、中心差1/2 | PROVED | 分量门失败，统一界足够 |
| 三动作混合两种证书 | PROVED | 对低索引对手严格，对高索引对手允许tie |
| 三动作中一个未证 | UNPROVED | 不能忽略一个失败对手 |
| 单合法Q | PROVED | 零pair的继续赢家命题 |
| 最大e=1020 | PROVED | 原有限尺度、精确大有理数与last word |
| signed-zero分量 | PROVED | 数值单调性合并±0，不冒称原字相等 |

18个拒绝输入分别覆盖：u不是tuple、bias长度错误、word为bool/NaN/inf、exponent为bool/负值/1021、未选通道u超尺度、bias超尺度、legal不是tuple/空/重复/乱序/含bool/含终止动作、old_action为bool/不合法。拒绝必须为原ContractError；其他异常属于资格失败。

总计应为32 API、14返回、18预期拒绝。14返回中9获证、5未证，15pair中proof basis为uniform 6、componentwise 4、not_proved 5。32次均只涉及固定纯有理数分析；不调用RN量化或add，不读真实数组，不做阈值、模型或PMF。

函数STATE在调用前记录pending，保存实际返回和已完成计数；资格调用只能一次。失败由未来经批准的入口保留STATE与原日志，不重发或改期望。本目录目前没有执行结果。
