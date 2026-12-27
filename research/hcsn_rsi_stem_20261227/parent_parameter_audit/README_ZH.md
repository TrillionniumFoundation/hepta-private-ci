# selected64 父模型的实际净参数变更

该审计直接加载与 residual 分化制品绑定的 selected64 父 checkpoint，并逐张量对照原始初始化。它没有使用 last128/192 的计数代替 best64，也没有训练、GPU 计算或读取任何数据标签。

| 尺度 | blocks 数值改变 / 总元素 | blocks 比例 | input_projection 数值改变 / 总元素 | 合计改变 |
|---|---:|---:|---:|---:|
| 0.1B | 42,856,433 / 100,761,600 | 42.532505% | 1,894 / 9,216 | 42,858,327 |
| 0.5B | 186,189,397 / 503,562,240 | 36.974456% | 4,246 / 18,432 | 186,193,643 |
| 1B | 184,550,422 / 996,536,320 | 18.519187% | 5,215 / 23,040 | 184,555,637 |

每个模型先通过同一打开文件进行 SHA 校验与 CPU 加载；每个被计张量先核对 key、shape、dtype 和原 checkpoint 保存的 initial tensor SHA，再执行同 dtype 的逐元素数值 `!=`。非有限数拒绝计数。带符号零的位差不等于数值改变；逐张量哈希也保留在详细报告中。所有头以及后来独立 worker frontend 均排除。

100M reference 的整个 checkpoint 是 head-only64；本审计只比较其中 194 个 input/body 张量，它们逐位符合最初 step0 的哈希。500M/1B reference 则是重建并逐张量验证的 step0，全模型未接受读出训练。不能把不同 reference 的旧头质量当成 head-only64 对照。

三档相同 64 步并不意味着相同参数覆盖比例。数值发生变化也不等于新能力成立；这些计数仅证明实际参数变更及范围，质量须参照各角色的独立评价。

所有父模型、reference、计划、源文件、逐张量 shape/dtype/hash、数值净变更量、耗时均见 JSON。counter 源 SHA 为 `22ea37560d1864cd72c0b86a35ba1e9c5ca65ed379e8b710594ab32bca3b24ea`。本地合成资格检查数值计数/符号零、排除头及错误 dtype/shape/reference/NaN/keyset 的拒绝。完整模型仍保留在用户 Pocket4；本交付不含原始逐笔记录。
