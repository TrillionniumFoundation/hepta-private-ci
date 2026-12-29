# Run / context admission：待底层全文核对的最小设计

此文件只提出设计约束。原候选、生产代码和 Git refs 未改；没有 Rust
编译或测试。`lane_b_runtime` 和 policy finalizer 的完整固定版本尚待取得，
因此这里不宣称存在某个可直接调用的 rollback API。

## 调用方已经确定的两条失败边

`state.rs` 在持有 `runs` 锁时先调用 `start_run`，再读一次真实时钟，然后调用
`attach_context`。第二次时钟报错、到期，或 attachment 被拒绝都会提前返回。
调用方未显式撤销刚才的 start。其后 `finish_canonical_admission` 的职责必须
按原实现核实，不能把“保留 policy receipt”自动解释成“回滚 runtime owner”。

旧基底使用同一旧 `now_ms` 调用 start 和 attach；新候选增加的实时钟检查不应
被删除或改回旧时间来消除这条失败边。那会恢复已识别的过期准入问题。

## 首选的新接口语义

在唯一 run coordinator 内增加一个原子“建立 run 并附加 context”的受控方法，
而不是在 Agentd 外部克隆或改写其内部 owner。

- 对 run snapshot 和 attachment 的全部身份、代际、fence、deadline、容量、
  revision 与 phase 约束先作完整校验。
- 需要构造临时 state 时只在 owner 内部完成，并保持原类型；是否可复制、具体
  commit 点和事件记录必须以底层实现为准，不假设 `Clone` 或凭空增加 `abort`。
- 使用实际新时钟作为最终提交门，时钟错误或 deadline 耗尽均不得提交新 run。
- 成功一次性返回真实 attached receipt。失败时应明确选择无新 owner 状态，或
  保留真实已发生的取消/失败状态；不能一面保留插入一面宣称无副作用。
- 既有 run 的幂等 retry 必须核完整 snapshot 和 context，不覆盖已有状态；
  不得因本次失败删除一个先前已经 admitted 或 dispatch 的同名 run。
- policy Decision 若已提交，不属于可回滚的临时 run 插入。所有失败继续携带
  真实 policy receipt；不能回退 WAL、序号或实际资源消耗。

这里的“原子”指该 owner 锁内的提交行为，不表示时钟在提交后不会继续推进。
后续 physical dispatch 仍需原有 currentness/deadline fence。

## 若底层仅有补偿式取消

先核该取消方法可否对 start 后未 attach 的确切 phase 工作，以及取消是否本身
可能失败。若采用它，必须保留原 start receipt 与取消 receipt，并同时返回原
admission 错误和取消结果。不能忽略取消错误，也不能用事后删除掩盖历史。
这与“失败时完全无新状态”是不同合同，需明确新版本。

## 必要的将来验收（本次零执行）

1. start 前到期：owner 无新状态。
2. start/attach 临界点到期：最新时钟仍拒绝；检查 owner 的实际 phase、revision、
   active/unresolved 计数，不只检查返回 `Err`。
3. 第二次时钟失败、attachment mismatch、owner capacity、同 ID 不同 snapshot：
   全部保留原 prior state，错误不能被吞掉。
4. 同一 exact retry 与此前已经成功 attach 的 run：不重复、不错删、不退回 phase。
5. 已提交 policy receipt 在上述所有失败路径仍可见；不生成 physical dispatch。
6. 原普通 `prepare_and_admit` 的两步路径也需采用同一 owner 方法，避免只修
   ObjectiveStart 而留下另一个调用方。

最终方法签名、源差分及“底层是否已经具有补偿”结论需在取得固定依赖后补齐。
