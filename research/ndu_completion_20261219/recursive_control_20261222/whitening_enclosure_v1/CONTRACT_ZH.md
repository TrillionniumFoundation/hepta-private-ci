# 严格 standalone whitening 参考合同

## 固定输入与入口

输入只有 FIXED_PLAN.json 的 9 个公开数学向量，数值均按 16 字符 binary64 原词固定。原 Rust 数值域保持 driver≤32、utility≤8、maximum_absolute_z≤2^29、有限 lower≤10^12、上三角零、对角正。测试 profile 仅包含数值字段；不执行或替代 Digest32、authority、receipt 和生产 adapter 准入。

先 immutable 封存整个源包并全文回读，再只调用一次：

~~~
runFixedWhiteningChecks({
  createAuditArithmetic,
  createWhiteningEnvelope,
  createWhiteningChecks
}, FIXED_PLAN)
~~~

旧 Rust 源只作 provenance，不编译、不执行、不修改。exact arithmetic 原字复用；其中 flow/exp/旧 fixture 入口均不调用。

## 数值协议

先保存 explicit left-to-right binary64 shadow，随后以准确解码的 dyadic words 算 residual 和 triangular absolute-error bound。这个 shadow 在一般多项累加时不冒充真实 Rust 执行；二维反例不依赖多项求和顺序。

固定 precision 为 64、128。每级按正对角三角递推，乘、加、减、除都对准确 rational 结果 floor/ceil 到 2^-p。完整返回先进入 result.levels，再进行判定；停止时保留之前每一级。失败保存当前坐标前缀。

只有整个区间在原 maxZ 内且两端准确 ties-even 到同一 Q24 raw，才采用。既不 clipping，也不扩大 EPS。半单位恰好取偶只由 exact point 或整个 closed interval 的单元证明确认。

案例明确允许时，两级仍未决才作一次 bounded exact fallback。每个 case 的许可固定，不能观察输出后打开。未允许的 half 例必须 ambiguous；输出 200 的例必须原域拒绝；zero diagonal 在求解前拒绝。

## 资源与实际语义

原有理核帽：4,000,000 守卫、500,000 rational results、20,000,000 GCD steps、8,192 reduced bits、16,386 intermediate bits。新壳帽：9 case、4,096 binary64 decode、4,096 component steps、262,144 grid roundings；checker≤25,000 semantic assertions。immutable limits 和 snapshot 不允许调用者重置计数。

这不是“保证任意原域输入都能在有限精度完成”的声明。极端条件数可以产生 ambiguity/domain_unresolved 或 budget_exhausted；只有准确域证据才给 outside_original_domain。算术位宽或计数耗尽不叫 SingularTransform。

完整结果至多 2 MiB。序列化超限保留原缓存与失败状态，不临时换 encoding 或放宽帽。无 H、Rust、Reader、模型、owner、参数更新、外部系统副作用。未决时已发生的计算仍记录，不免费或退款。

首次入口若失败，保存 first_unexpected_error、全部已返回 case 和当前坐标 prefix，保留所有 counters。固定计划含一个预期 SingularTransform 准入拒绝，它在 module.first_error 中也保留；这个预期拒绝不等于被隐去的意外失败。

## 独立检查

每个解析 truth 预先固定，通过准确 \(zL=s\) 核实，不调用求解函数生成 expected。checker 从 sign/bit-string 独立解码 binary64，采用 sign/absolute quotient 的 parity RNE（参考模块用有符号 floor/remainder），检查所有 interval 包围、nested grid、误差界、域、raw 和固定工作数量。

固定 truth 及子步骤数学证明不能被解释为实际 main Rust 已修复。stronger profile 仍需独立命名和生产接线；旧 shadow API 保留。
