# HIA 字段回放与严格终点桥的独立只读审阅

## 1. 结论

对下列冻结版本，未发现未解决的字节回放或区间到 native scalar gate 的数学错误。审阅期间发现的 cleanup 失败仍退出 0 问题已修复；原失败记录保留。实际验证仍需区分三件事：字段字节机制、两个锚定实数图上的最终目标下降、完整 native 模型/未见质量。本次不会把前两者自动升级为第三者。

本审阅只读 root 与独立 validator 的源/结果，没有运行模型、重新拟合、修改候选或调用已安装 MCP 路由。自己的保护点合成检查另列于同目录，不属于真实候选实验。

| 来源 | 审阅 SHA-256 |
|---|---|
| `run_hia_row_patch.py` | `a2afb1c41e996dd98bda00375562f73c55ec281d6a2ffbacc2637420ba4da143` |
| `run_hia_endpoint_gate.py` | `3926e09b220dd9723ae05c5a615627b0943d586bcb5df8e672ac6e793045da35` |
| `HIA_ENDPOINT_BRIDGE_PROTOCOL.json` | `f0291f8d361c993ef95d49b2fe12b8978149b3867bd23bbaefaafff0051f514a` |
| `HIA_ENDPOINT_RESULT.json` | `bd3a48f09c1b29e830ce00bb34d4fb803ca4beecc8d3f8731ef1512abf8bf7d3` |
| `validate_gelu_endpoints.py` | `0c4171c02789cb585be5c7a60f8598f7e2fd4161b981c33ed668321854a88143` |
| `GELU_ENDPOINT_WITNESSES.private.json` | `d508b3dc2ebddc5cf5e77984156b0ea0d85a4b18c89b8918109a85e47793d98d` |

root HIA 文件位于 `research/pft_stable_transport_20261230_9712/hia_actual_fields/`。validator 及私有 witness 位于本轮独立 endpoint-validation 目录；不把私有分子分母或模型数组放入本报告。

## 2. 行补丁的字节绑定

driver 先绑定原输入 NPZ、候选 NPZ 的长度与 SHA，再读取所声明的 row/profile。每行要求 shape=(768,)、row index∈[4,767]，storage dtype 只能是 F32 或 F16。旧字段和新字段都转换成明确 little-endian F32 bytes，逐一与 manifest 的 original/reloaded identities 比较。

F16 候选在这里的对象是**F16 存储后重新载入 F32 的具体字节**，不是未舍入的 F64 理想行。全部 F16 值可以精确表示为 F32；NaN/Inf 会被 native 补丁程序的有限性检查拒绝。

补丁记录由逐字节位型差异产生，索引按枚举顺序严格递增，至少一项改变。比较使用 u32 位型而不是浮点相等，所以正负零、有限数最后一位等差异不会被忽略。导出的补丁、逆补丁、staged row 和 restored row 都写入独立私有目录；没有覆盖实际 checkpoint。

manifest 内全部行都会逐项回放；这并不独立证明 manifest 包含某个更大目录中所有候选。真实候选总体覆盖仍由上游冻结导出和 binding 负责。审阅读到的 row-driver 运行结果是合成 preflight，未将其宣称为真实行候选的完成回放。

## 3. 四步语义

| 步骤 | 输入字段 | 补丁 | 要求返回 | 字节要求 |
|---|---|---|---:|---|
| stage | 原行 | old→new | 0 | 等于绑定的新行 |
| stale-stage | 已 stage 行 | 同一 old→new | 13 | 原样保留已 stage 行 |
| inverse | 已 stage 行 | new→old | 0 | 精确恢复原行 |
| stale-inverse | 已恢复原行 | 同一 new→old | 13 | 原样保留原行 |

其中 stale 指的是**字段 preimage 位型不匹配**。本序列没有切换 slot generation 或 epoch，因此不是“陈旧 lease/代际写入”的实验。slot acquisition 确实绑定预期 generation 和 native artifact，但不能用这件事替代另外的代际负控。

审阅 `patch_f32.hepta` 确认其先验证 header、总长度、原 payload 有限性、全部记录的有序索引、old bits 和 new finite bits，最后才进入写循环。driver 对每次拒绝都检查 output payload 与 before 完全一致。因此这些实际回放检验了绑定输入的拒绝原子性及逆补丁恢复。

三项 frozen qualification cases 包括首尾改写、后段 preimage 不匹配和后段 new NaN；`core_admission`、`encoding_check` 与这些 workload 结果各有范围，不能被统称为对任意未来补丁语义的完整形式证明。没有访问或部署已安装 MCP transport 的结论。

## 4. 清理与保留的失败

初版在 finally 中捕获 `owner.close` 或 `service.close` 错误并将报告改为 failed，但主流程原先成功时仍可能进程退出 0。独立审阅指出后，root 在保存报告之后增加“非 passed 则抛 RuntimeError”，没有改变 native 补丁计算。

以下记录由 root 实际执行，本审阅读取其文件，不冒称独立重跑：

| 记录 | 结果 | 限定 |
|---|---|---|
| 第一次 preflight | failed，缺 sparse-checkout native resource | 原失败保留；尚未取得 owned native call |
| 精确 materialize 四个已有资源后 | passed，4 owned calls、0 active leases，12.930577760002052 秒 | 合成行；native image 与既有版本一致 |
| 显式注入 service.close 异常 | failed，4 owned calls、0 active leases，12.871681682001508 秒 | 异常在真实 close 之后抛出；失败报告已保存 |

三个结果 SHA 分别为：

- 初次失败：`e08032a2d313eca2436ef453c61327ee9570fd48ccd010f795cc64af3a5925c9`。
- 合成成功：`732f620b5ef1a199a9ede1092476179399559faf6b62d39cdf654b337bf622f2`。
- cleanup fault：`4782bd6a214b83d6935bfd2add4446d10efc913c59b2be5fdb964c08fdcded2a`。

成功和 fault 运行保存的 native image 均为 22,032 bytes，SHA `bb9d73732aeace7d4f32a3810a81fd4bcb88e6ff25518cfd2a10e45ac455d8eb`。从当前代码可确认清理失败报告后存在非零退出路径；进程退出状态的实际捕获由 root 的执行记录负责，JSON 本身没有 exit-code 字段。

## 5. 严格终点区间的组成

独立 validator 将全部固定 F64/F32 位型解释为 dyadic，以整数 dot product 和 Fraction 计算线性部分。变化的前四个 hidden channel 为

\[
 (H3_{\mathrm{anchor},i})_{0:4}+
 \phi(z4_{\mathrm{ref},i}+B1\Delta A1\,h_i)-\phi(z4_{\mathrm{ref},i}).
\]

head 分两个明确 profile：主 profile 用 exact stored `baseW3+B3 A3`，次 profile 用冻结 F64 merged head 加 exact `B3 ΔA3`。两者均保留同一 H3/z4 anchor，因而都不自动成为完整 native 或全模型实数图。

每组使用原质量 mass、精确候选数 7，损失为 `mass/(2·7)` 乘组内中心化残差平方和。负系数、cross-zero 区间平方、区间减法与向外舍入均正确；body 完全不变时 GELU 差直接置精确零。正则项使用实际 stored physical normalized norm²，未用浮点 QR 坐标范数偷偷代替。

实际结果为原 12 项、每项两个 profile 的 24 个终点 regularized gain lower 全部严格正；没有新 candidate、optimizer step 或 model forward。旧 70 个 accepted step 的 68/70 严格下界检查和 overall false 原样保留。这里闭合的是“最终已存字段相对自身 baseline 的两个明确实数替代目标是否下降”，不是“70 个中间浮点 gate 全严格正确”。

## 6. 从精确有理界到 native HIA scalar gate

令 D 是严格 data-loss decrease lower，n² 是精确 actual physical normalized norm²，λ≥0，G=D−λn²/2 为终点 regularized gain lower。driver 取

\[
 p\le D,\qquad r\ge\sqrt{n^2},\qquad \widehat\lambda\ge\lambda,
\]

其中 p 向下转为 binary64，r 从有理平方根上界再向上转 binary64，λ 向上转 binary64。输入 native 函数为 `[p,0,lambda_hat,r,0]`。对表示后的五个浮点位型作精确 Fraction 解释，有

\[
 E=p-\widehat\lambda r^2/2
 \le D-\lambda n^2/2=G.
\]

native 返回的 lower 再转回 exact dyadic，逐项重验 `native_lower≤E≤G`。只有 finite 且 lower>0 时 gate 为真。因此本次接受不依赖默认 round-to-nearest 恰好向保守方向舍入。五参数 scalar gate 不负责 model forward，也没有自己推导 D；D 来自已绑定的独立有理 witness。

最终 driver 要求显式 `--witness-sha256`，使用前检查完整 witness bytes，且绑定输入、旧审计、validator source、validation protocol 和 native image。24/24 native gain gate 实际接受；12 个已有精确物理预算 flag 另列全真，不能表述为 scalar gain 函数自身重新计算过预算。bridge wall time 为 0.019546802999684587 秒，只是该薄桥执行时间，不能当作端点区间证明或训练总成本。

## 7. 初步 schema 疑问的更正

初读尚在写作的 validator core 草稿时，成功 private record 未显式出现 status，因而曾提出 bridge 读取 status 的疑问。随后直接复读封存 source `0c4171c…` 及实际 witness `d508b3dc…`，确认全部 12 个成功 record 均含 `status='evaluated'`。该初步疑问不适用于最终冻结字节，已撤回，不算最终代码缺陷，也没有因此修改已封存 witness。

本报告所述剩余限制是范围限制：真实行候选的实际字节回放仍须以自己的绑定结果报告；保护点定理需要另行绑定真实 P；native model 舍入、原 70 步完整严格性、未见质量、生产 adoption 和全参数唯一恢复仍不由本次桥接证明。
