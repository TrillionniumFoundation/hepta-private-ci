# 在 Agentd 中追踪一次预测如何改变之后的选择

此前的[折扣权重](DECAY_ZH.md)在 Python 中消费预先记录的预测流。本次把同一套数值计算接到普通 Agentd 库的 [Sparse/MEM 提交后读集](../../codex-rs/hepta-agentd/src/intelligence_sparse_mem_stage.rs)。[预测历史](../../codex-rs/hepta-agentd/src/intelligence_forecast.rs)是可选的串行内存对象。实际调用它的是[资格测试](../../codex-rs/hepta-agentd/src/intelligence_forecast_tests.rs)里的评分器，原有默认配置和持久所有者不变。没有新增执行许可、参数发布、自动外部操作或生产校准。

## 控制变量

原来的 Sparse 夹具产生 1/4，真实 HIA MEM 首写值为 21/32，两个寄存器都有值。九个有界读出是三个原值、三个两两均值、三者均值、最小和最大值。先从 Q24 直接舍入到 Q22，再用四个 HIA 核得到正向候选的预测，向另一个候选给出互补值。这里的组合只用于测试反馈是否传递，不能当成已校准模型。两次结果位为人为提供的 0 和 1，评分、签发、独立选择后评估使用明确的测试材料。

| 路径 | 共享日志锚点 | 正向置信度 Q32 | 实际准备的动作 |
|---|---:|---:|---|
| 首次预测 | 5 | 2,172,339,200 | `action.read` |
| HOLD 后，同一读集，未更新 | 7 | 2,172,339,200 | `action.read` |
| HOLD 后，同一读集，结算首轮 0 | 7 | 2,121,681,920 | `action.read.alternate` |

三个决策均经原 `prepare_canonical_cell_v3_for_run_start`、实际策略选择、上下文与选择后独立评估端口到达 Ready。第二个锚点两次读集逐字段相同。负反馈在 HOLD 之后才结算到锚点 5 的原预测，预测由约 0.5058 变为 0.4940，越过预设的 1/2。测试刻意选择接近阈值的输入。每次读取消费前后有相同的原所有者日志和见证。这里观察到的是准备动作发生变化，没有派发该动作，也没有证明选择改善了用户效用。

## 哪些约束实际起作用

1. `preview` 要求原始决策模板及当前已提交的 Sparse/MEM 值。谱系绑定日志头、两个作用域、定义、写者代次、目标、策略与候选身份。模型还绑定历史头和九路损失。以宽整数验证 HIA 回答。预览失败不会创建待结算项。
2. `record` 需要真实准备结果、评估收据、同一已提交状态、特征快照、评分模型和两路实际置信度。只有一个待结算问题。相同准备重复登记不产生第二项。准备仍不代表外部效果已经发生。
3. `settle` 需要匹配的预测、非空证据和原生更新。错误结果、错配的预测或冲突返回不会消费待定项。最近一次完整重复结算可读回原头，期间即使已有新待定项也保持它。过旧的锚点不能再次学习。计算端口接收纯数值，证据的独立认证、事件唯一性和持久化仍属于宿主。只保存最近重复记录，未处理进程重启和任意深度乱序。

## 可复查的执行记录

[数值与摘要](forecast_audit.json)含 7 次内存调用、3 次预测与 2 次更新。预测端共 405 次多项式及平方、54 次分子分母积累、3 次投票和 18 次更新。[独立程序](forecast_audit.py)逐次重建内存帧、回执、预测、更新、数值端口输入和 480 次标量结果，原件核对前后摘要相同。23 份文件共 155,086 字节，包括五个动态库、两份桥接程序和受控测试原件。仓库仅保留摘要和数字。无原件时可运行 `python3 -B forecast_audit.py | cmp - forecast_check.json`，只核对已公布的结果。

测试首次构建时 JSON 宏不接受直接写入的数组映射表达式。补上分组后，限定测试 1 项通过，再单独运行 Linux 原生资格测试 1 项通过。默认 Agentd 全包 382 通过、9 跳过。第一个限定测试与全包重叠，原生资格属于另外执行的跳过项。使用 `just fix -p codex-hepta-agentd` 和 `just fmt`，保留原有警告，未在格式化后重测。限定七文件的 fix 无字节变化，fmt 修改三份，剔除空白与闭合符前尾逗号后相同。[文件身份](forecast_source.json)分别保留三个阶段。10,563 个编译输入的测试时树摘要为 `2955d309569242e45b24d8c01c87ea7659b5bd92aaa2cdb32d6a242bfaaa97c8`，限定发布后为 `db9586f2a0f80b1327c6a07fba6991e55c7ccb79f5cddc54ce733c3b8a0f960a`。

复现时从[基本构建](REPRODUCE.md)取得 `memory.so`，从[折扣构建](DECAY_ZH.md)取得四个动态库。`TREE` 是检出顶层，`R` 是本文所在的绝对目录。Linux x86-64 需要全新工作目录，原生测试不应重用先前输出。

```sh
export HEPTA_FORECAST_LAB=$(mktemp -d)
cp "$T/libs/memory.so" "$T/decay/"*.so "$R/forecast_native.py" "$HEPTA_FORECAST_LAB/"
cp "$TREE/codex-rs/hepta-neuron/examples/mem_pair_native.py" "$HEPTA_FORECAST_LAB/"
cd "$TREE/codex-rs"
just test --locked -p codex-hepta-agentd --run-ignored ignored-only --retries 0 --test-threads 2 forecast_canonical_native_qualification
just test --locked -p codex-hepta-agentd --retries 0 --test-threads 2
python3 -B "$R/forecast_audit.py" "$HEPTA_FORECAST_LAB"
```
