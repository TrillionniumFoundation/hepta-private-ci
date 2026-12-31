# a07c → v1r1：只修输入边界与停止标签

父源 manifest SHA256 为 `a07c38a769c082253a9e8908de84382868dc58723995a6bafa2b357136ef7d9e`。父六件完整原件仍在并列 `nonconcave_portfolio_global_v1`，没有覆盖。该父源的独立 peer 是 HOLD_SOURCE_ONLY_NG_B01_NG_B02；不是数学实际失败，也没有本轮数学实际。

## NG-B01

producer 在解析分量前要求 r/R/L/z0 为 list，R/L 每行也为 list。reader 独立对 expected_spec 使用同样的列表、id 字符串 1..64、输入有理数规范字符串与分子分母 64-bit 上限。保存迹中的原始 spec 与 expected_spec 采用递归类型相等；`2048.0`、`2048` 和 `True` 不再因 Python 普通相等而混用。

保存计算结果的有理数仍是原 8,192-bit、Q96 栅格合同；不能把此宽限用作原始输入的 64-bit 合同。数值算法、根的构造和独立端点平方检验没有变化。

## NG-B02

reader 的最终标签验证顺序明确为：gap≤epsilon 必须 COMPLETE_EPSILON；否则 splits=max_splits 必须 HOLD_SPLIT_CAP；否则只能 HOLD_DEADLINE。与 producer 既有 COMPLETE→CAP→DEADLINE 顺序相同。

reader 不把自己的 monotonic clock 当成对 producer deadline 的独立观察。它新增 `producer_deadline_trigger_independently_observed:false`；HOLD_DEADLINE 明确需要外部原始时钟/生命周期证据。数学上即使截止理由未独立观察，已验证覆盖和界仍给出有效 `[lower,upper]`；不能因此虚构资源触发证明。

## 原件与范围

FIXED_INPUTS 3,808 B / SHA256 `3a62408349da6edeb0dde32e3143c998143dfa1bce229d40b566e7e09d161e30` 原字保留。四例、epsilon、每例 2,048 split、Q96、原目标、最长边分裂和选点均未改。THEORY 与 README 仅把停止/保全说明限定为完整精化边界：异常、字节/位数帽或中途硬终止只有已写前缀，不能称有完整 final 的 HOLD。

本目录是独立数学源码身份。有限执行、完整分片和外部来源由另一个 runner 包承担；根审、actual 与最终准入仍为空。只做本地字节、AST、封包元数据，没有 import 或调用本目录数学代码。
