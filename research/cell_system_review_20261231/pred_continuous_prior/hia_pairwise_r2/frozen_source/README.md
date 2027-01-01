# Gaussian fixed-pairwise R2：显式空输出语法修复

## 状态

R1 的一次正式 compiler-only 请求已结束为失败。原 assembler 在第 518 行拒绝无赋值前缀的 `buffer.store.u64.le`。实际计数为一次 `assemble_program` 进入、零次成功返回；没有进入 Core 验证、机器码发射、链接器、VM、native 或 owner。本目录为保留该失败后另行冻结的 R2 源码候选，不改 R1 原件，不重试 UNKNOWN 请求。

R2 当前仅完成一次文本生成、一次源码计数算术和一次 91 项静态对照。**官方 parse／Core verification／compiler／VM／native／service／owner 均为 0。** `passed_source_only` 不是正式编译资格。

## 原因与最小修复

固定 Hepta `4959d90065628ef211531e7272e74d4f980d11b3` 的原汇编器 `hepta/hia_agent_assembly.py`，blob `e197a77670b72a37b5e2ec34b8f8b7f76f8c06fa`，要求每条普通指令有赋值左侧。左侧为 `_` 时，解析结果的 `out` 是空数组；这与添加一个 `unit` 类型输出不同。

原生成器在 `typ is None` 时省略左侧。R2 只把这个分支改成 `_ = `。完整 Core 中相应修改为：

| 原操作 | 加上显式空输出前缀的条数 |
| --- | ---: |
| `buffer.store.u64.le` | 36 |
| 无返回值 `call` | 12 |
| `loan.end` | 8 |
| `owner.drop` | 4 |
| 合计 | 60 |

除此之外 Core 只有首行模块标识从 `gaussian_fixed_pairwise_r1` 改为 `gaussian_fixed_pairwise_r2`。源从 62,619 B 增至 62,859 B，恰为 60 个四字节前缀。SSA 计数器及所有既有值名、参数、常量、跳转目标和操作顺序均未变；无输出指令不会凭空新增 SSA 值。

profile、dispatcher 和模型打包器只更新显式 R2 selection 与完整 Core 源 SHA。两个原有 scalar／GEMM 选择分支保留。新的 profile／模型身份不能借用旧候选的任何执行资格。

## 完整数值及资源边界

`gp_div_normal` 与 R1 逐字相同，包含 `E=0`、`q=2^53−1` 返回最小正规数的 RNE 边界修复。固定树归约次序、首步无 hazard、全部拒绝及最后输出 marker 的位置均不变。R1 的 ABI、范围和舍入证明可按完整语义图一致性引用，不能据此声称这些证明已经过官方类型／借用验证或原生验证。

| 项目 | R1 | R2 |
| --- | ---: | ---: |
| 函数 | 16 | 16 |
| 基本块 | 147 | 147 |
| 指令与终结符 | 1,159 | 1,159 |
| seed 条件静态 tick 上界 | 2,606,801 | 2,606,801 |
| step 条件静态 tick 上界 | 7,328,998 | 7,328,998 |
| scratch 字节 | 43,560 | 43,560 |
| model／state／control 字节 | 1,712／17,584／128 | 1,712／17,584／128 |

tick 上界仍依赖所声明的正常数输入及原 add／mul／pack 循环条件，并非已观察 VM steps。复制的 lexical rule 只能确认此次文本错误已消失，不能取代官方 parser、Core verifier、code emitter 或执行门。

状态帧 offset 136 仍为**消费当前观测前**的预测；它不是消费 T=64 后的下一步预测。当前 `gp_step(T=64)` 拒绝，后者能力仍需另行算子及资格。业务 owner 当前性、完整可信历史和模型身份验证也未因本修复增加。

## 固定身份与下一步

R1 Core SHA256：`23044f6892a52839f698a848b07a6e490e63433667003d37b284b381a537c1f5`。

R2 Core SHA256：`a43572787cc9d2d1830befbf4603941106e6ce673c6b0947a40eaa91d711a510`。

`R1_TO_R2_SOURCE.patch` 是六个源文件的完整增量；`R2_SOURCE_COMPARISON.json` 保留 91 项检查及每条修改的位置；`STATIC_STEP_BOUND.json` 保留逐函数／基本块清单。`verify_source_revision.py` 不导入 Hepta 或候选 profile，只比较固定文本、Python AST、原 parser 的单条复制正则及两份静态计数结果。

下一门是新的、独立身份的官方 compiler-only 请求；应核固定安装、完整新源码、旧两选择分支及预算，保存所有失败／成功原件。本源码候选冻结时尚未创建或派发该请求；后续执行需以独立原回执报告。R1 的已知失败和更早 R0 准备请求的 UNKNOWN 状态分别保留。
