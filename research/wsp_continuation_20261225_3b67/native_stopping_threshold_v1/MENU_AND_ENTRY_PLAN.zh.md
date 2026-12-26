# 固定菜单与后续入口计划

本文件不是启动授权。当前 source-only 准备已经固定 40 个原 hand threshold 与 20 个新拒绝 packet 的源码；没有调用 grouped_cases、expected、single_threshold 或任何 HIA 执行。

## 菜单来源

CASES.py 的 PAIRS AST、S/ONE/HALF/TWO/BIG 和 P52..P55 常量赋值与原逆解资格 test_tiny.py 相同。PREPARATION_RESULT.json 保存这项纯语法比对和原 source pin。二十对中每对只变 strict 位，生成 weak/strict 两例。手算 threshold literal 不由新 native 产生，也不据新结果调整。

| 数学类 | 成功案例数 | 保留边界 |
|---|---:|---|
| 原20对 weak/strict | 40 | signed zero、subnormal、even/odd midpoint、偏置 plateau、原双 RN 反例、最大 e |
| extent | 4 | input 39/41B，output 15/17B；覆盖优先于 NaN/域错误 |
| nonfinite | 6 | u、b、T 均覆盖；正/负 infinity、NaN；覆盖优先于整数/值域错误 |
| domain | 10 | strict 2/max、e 1021/max、u/b 正负超 A 一字、T 负次正规与大于1一字 |
| 总计 | 60 | 40成功、20正常拒绝；不预期内部状态2 |

拒绝的 output 初值和长度原样保留；成功比较全部16B。输入只读 SHA 也必须保持。输出 sentinel 为 a55ac33c969669a55aa53cc36969965a。初值故意不是合法结果对，不能只比较输出前8B。

参考 oracle 直接使用原单行逆像构造，不执行数值二分。其已知阈值到二分计数的映射只用整数 rank/区间 cardinality；这是计数核对，不是第二个浮点算法。参考的 Fraction conversion/两 RN 验证必须单列保存，不能记成0总舍入工作或算进 native query count。

## 后续可审批的最小链

1. 先固定本源、所有支持/依赖、解释器/编译器、目标和资源身份；没有真实 compile 结果时，不填写猜测 kernel hash。
2. 独立 compile 只做 import、admission、emit、encoding 及原件前后门。保存真实 ELF/Core 身份、日志和可信终态。
3. 闭目录 gate 在 RESULT 写入后覆盖完整目录；总预算必须含 RESULT，不用“写结果前≤32MiB”代替最终上限。
4. 仅在真实 compile 成功及审批绑定后，构造固定60例一次，独立 oracle60次；两个同实现角色逐例各1次 Core、1次 native，总计120+120。不得隐式 probing 或失败加例。
5. 比较 status、完整2-buffer 元数据、所有 bytes 和查询次数。新 entry 的外部状态接受0..4，状态2应判本固定有效域内部失败。不得复用旧 binary-entry 的“marker &3”把新 domain4 改成0。
6. 原 runtime borrowed 路径只报告 borrowed 资格；0 owned-slot、0 live 参数编辑、0模型/世界/PMF/训练。cleanup 与保存结果完成后再做最终闭目录门。
7. 任何未知终态只查原 job；失败保留原件，不换阈值/菜单/资源/key 重跑。

## 固定资源候选（未授权）

优先选择已可复现并逐字绑定的环境；候选为 Bias3 已使用的 Hepta311 + support204 + active dependencies121 原闭包。具体目标待根批准，不能把 Colab 纯 source-I/O 通过视为该编译运行环境已资格。原 RN64/Bias3 installation、source 和结果保持不变。

compile 与数值入口建议延用父 CPU soft60/hard65、AS1GiB、单文件8MiB、alarm90s、外层105s、1CPU/512MiB/nice19。原 native child60/60 与父hard65兼容。每例 Core 默认10M，不启用扩展profile；本源静态116927 ticks低于默认限额。该差距不是墙钟完成保证。

全输出目录含最终 RESULT 的上限32MiB；单个结果≤8MiB。独立闭目录门必须实测当前原件总量，并绑定两次稳定文件身份。若资源不足保留失败，不因结果调整上限。原 kernel、默认 runtime 与任何 live 服务不改。

## 当前边界

本准备没有选择实际e、T、业务预算、偏置向量或策略；人工 e=0/1/1020 只来自旧固定菜单。新入口输出一个精确机器阈值，不保证所有行同时可实现、prefix安全、实际三偏置距离、最优NDU、真实BLAS数值合同或发布原子性。后续阶段必须分别绑定这些证据。
