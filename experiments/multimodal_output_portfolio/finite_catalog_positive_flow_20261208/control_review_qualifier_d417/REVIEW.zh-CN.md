# finite-catalog qualifier 独立静态审阅

结论：在已声明的固定 generator / last-layer actor / 无 verify 和外部反馈 / 正确有限 catalog posterior / H2-R64 候选范围内，当前 qualifier 与 callbacks、两层 engine 的数学和接口未发现阻断。此结论是源码审阅，不是实际 native 资格。

## 已核对

- 全部 case 原 PUBLIC.pt、完整 typed-public/target bytes 和 TARGET.npz；按实际公开字节重新分组，Fraction 类质量与每个 posterior 整数位置全枚举，重复 target 的 case 质量保留。source metadata 与完整文件索引交叉核对。
- 虚拟根只按 class 质量抽公开初态，没有 private member/target score token；所有 root、inner、outer 和 leaf 共用 engine 的全局 call ID/cap。
- 实际生成在 target 查找前完成，leaf 使用 fresh posterior 成员的 1/(1+k)，没有先平均 kernel 或使用 root 私有 target。只读 canonical readback 再算核，不再生成 path 或抽样。
- 只 original forward-only native kernel；whole-H 与 trace 梯度表示必须为 None/False。固定 model、flags、buffers、None accumulated gradients、global Torch RNG 不变。
- 五个内容动作共同正支持，outer softmax score 在同一实际 path 上由 autograd 与独立局部解析式交叉核；inner 只有诊断解析值，不返回 gradient token。
- 原 acceptance coin 的 binary64 有理 numerator/denominator、整数 draw 和原 stream seed 对齐；只检查原 coin，不重抽。完整 generation seed binding 排除 private target/member。
- 最终梯度严格是已返回 alive outer edge 的负 score 和；virtual root、inner、reject 不加入。primitive cap 清空整份梯度，ordinary exception 不被吞成 cap，失败前缀保留。
- 每个已开始 primitive 都有唯一 callback 原件，engine/events/native counters/media 数一致；r+C+L=R≤64，r≥1、L≤C，因此 L≤31、四媒体≤124、C≤63，外部返回边数≤2。这些是安全界，不保证同时可达。

## 资格范围与后续 outer 所需门

- 这里实际只执行 stdlib AST/byte-pin 检查，未 import Torch/模型、未构造 catalog、未调用 RNG/provider/optimizer；完整 native 结果仍未知。
- inspect_catalog 是完整原文件与重新分组门；Catalog.verify 单独不替代它。整体 outer 仍须绑定 sealed population、所有模块/inputs、祖先、runtime、原 task key 及全文件/资源 retention。
- 当前检查利用已 pin 的 kernel/emission/engine 实现及真实保存 packet，不是重新生成后与另一独立随机实现比较，也不证明 finite PRNG 数学独立或 binary64 理想无偏。
- 若一个实际估计没有 outer_score_autograd_calls，则该分支在此估计中未观察。可按预注册总体 coverage 要求失败或明确限制结果，不能事后补抽/重派或把零调用写成已实证该分支。
- 完整 primitive cap 的输出只附相对原梯度的偏差界；尚无 scalar 截断目标、共同缩放、同最优点或 positive-flow proper-distribution 保证。

没有修改被审源码，没有增加 neural/随机测试。
