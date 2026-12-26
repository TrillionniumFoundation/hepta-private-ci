# Two-regime：高精度参考与资格协议独立静态复核

复核对象：SOURCE_FREEZE SHA256 017332d0e3559291112a1a9d42e686f55809d9ddacdfafcc3abda44c9149e89e。7 个 manifest 成员的文件名、字节数和 SHA256 已逐件严格核对；连 manifest 共 8 件。核心 2ec03b120dd68adecea24982c7c10ac9d4f37f5b3d9910ddb829495c2739d8a6；oracle 0051c97046df218d7c5e21a070707c81fc18661864ef6515ab8580c1fc5ce264；driver 8a236a95fd95395b09611a8e3c95a751651b6362214be92e2a5891bb8106b4cb；protocol 1ca03c7bf90f9c202e0b0f568c8a43e46f4dcd49e1700608f8a73dc68ed3d10e。

本次只读源码、协议与身份，没有导入被测模块或执行科学函数。结论是**参考与协议接线静态通过**，不是数值资格或原数组审核已通过。

## 高精度参考

- 八参数严格由实际 binary64 浮点提升为 MP；同时保存原 float.hex。未把浮点 refractory 常量替换成符号 log(2)。
- 正支由主 Lambert W 得到 y；非正支用直接 cyclic b 及独立微分。cyclic db 中 dq 系数为负，符号正确。
- 参考截距用线性表达式及其导数，与 native 的稳定 reset 商式分开。
- Records.oracle 中 mp.workdps(100) 实际覆盖 evaluate 和字符串序列化。100 是工作位数，不是 100 位均正确的区间证书。
- 参数扰动固定保存状态 x，未重新以扰动后的 b 构造状态。
- computed seam 与物理 MP δ 的符号和分支分别保存；不确定带内不要求分支标签一致。
- 原生与参考的 U/Call/smooth-risk 八参数 Jacobian、状态导数、事件值和远离接缝的事件 Jacobian 对齐；native 阈值或制度接缝使用预定 C1 容差，不宣称 O(h²)。
- 正常 event API 返回 R 与 N 的联合 Jacobian。制度接缝处严格 active 的 R 单独仍可 C1，而 N 一般有导数跳变；联合拒绝不等于声称 R 也必然不可微。

## 规模与判定口径

4 个固定主点，2 个固定制度接缝邻点，6 组 MP 参考。4 主点 × 8 参数 × 2 步长给出 64 组中心差分，共 128 次 ± 参数扰动。两侧 count 斜率按保持 λ、q、H 的 δ=0 坐标极限解释，没有冒充原 binary64 物理基点的唯一事件 Jacobian。

手工核对的显式 API 次数：

| API | 次数 |
|---|---:|
| boundary | 135 |
| evaluate | 134 |
| event_forward | 138 |
| event_jacobian | 14 |
| diagnostics | 6 |
| MP reference | 6 |
| 新点与旧核比较 | 1 |

这些是显式计数。diagnostics 内部另调 evaluate 两次，event_jacobian 内部另调 event_forward 一次；旧核比较包含一对旧 boundary/evaluate。source 与报告已区分嵌套 helper，不能把这些显式数误称为全部底层函数调用数。MP Lambert 数仅记成功参考，失败成本仍计入 MP phase。

## 保存层修复已核对

初稿 legacy comparison 在连续计算旧 boundary 和旧 smooth 后才保存，可能在第二步异常时丢失已成功的 boundary。最终 driver 已改为：

1. 保存 legacy 输入。
2. 单独计时旧 boundary，成功立即保存。
3. 保存旧 smooth 的完整输入。
4. 单独计时旧 smooth，成功立即保存。

I/O 未混入函数计时。运行时还将记录实际 loaded SciPy、NumPy、mpmath 版本。其他 native 调用在调用前保存输入，在返回后立即保存输出；实际预定拒绝保留异常类型、原因与 traceback。计数和缺失门使失败不能被静默省略。

本轮限定为 moderate 固定点与声明的导数拒绝控制；未继承父核旧面板来声称所有普通 DomainError、极端浮点范围、长期率、动态反馈或 action-state log/inverse 已资格化。正式执行仍应由 root 在发布冻结源后唯一授权完成，再独立读取原数组。

