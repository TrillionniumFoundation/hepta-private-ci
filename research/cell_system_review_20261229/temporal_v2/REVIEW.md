# TemporalTrace V2 独立审阅

独立审阅以基线 `c45529d036ed800051288011535f3da3fa7ae3e2` 和原八文件集合 `cb62c2428fe6b7d45bd618f0d56e4ddf1d689a5f52552e84afdd51f351b3113c` 为对象，阅读前后核对摘要。审阅者没有执行测试、数值实验或格式化，也没有修改源码。

## 审阅结论

未确认生产实现中的 P0/P1/P2 缺陷。原冻结存在已被首次构建揭示的 E0659 测试宏导入阻断；根任务随后补充三处显式导入，取得361项通过。测试前后身份与 fix/fmt 的限定差异见 `VALIDATION.md`，不能用原冻结摘要冒充修后源码。

检查覆盖：

- i128 的有效域、极端非零递增 u64 时钟、向零商余数修正及凸组合状态箱。旧状态与驱动的差最多65位，乘以 tau 后小于102位；分母先扩展后相加。
- 完整 Q61 状态的16字节大端摘要，配置域、精度、scope、objective、body、predecessor、input、sequence 和 clock 的绑定。投影不作为下次状态。
- 原 CJ03 在线提交在 append 前重算并比较完整 checkpoint；冷恢复使用原 tick 和同一转换，不通过投影重建，不重发 model 调用。
- V1/V2 的独立 config domain 阻止即使其他外部 schema/bundle 一样的错误重开。
- mixed 的三个明确分支，六个错类型方向均返回错误；没有转成 None、隐式重置或转成 Sparse。
- checkpoint 逻辑成本 `248+16*width`，最大4344字节；不把它当作 heap/RSS、CPU成本或实际 frame 大小。

## 留存的覆盖边界

审阅提出两个可以后续扩展的具体用例：V2 proposal 提交边界的“相同Q24投影但不同完整低位状态”替换，以及 owner 路径的 checkpoint budget 恰好相等／少一字节。现有完整重算加 Eq 和既有 budget 流程已经提供对应实现防护；本次没有把缺少专属用例改写成已发现生产错误，也没有为增加通过数重复扩大测试。

超过 checkpoint budget 的当前语义是选择 abstain，并不等于禁止状态提交。历史 readback 与 `propose_cell_update` 仍有默认 Sparse 专用边界，本次 typed 冷恢复不自动改变它们。

另一独立数学复核确认 `NUMERICS.md` 的统一误差归纳、带符号修正和多个固定点反例。可变 tau 的数学推广不改变当前固定配置身份；输出引起不同未来输入时，不能套用同输入误差界。
