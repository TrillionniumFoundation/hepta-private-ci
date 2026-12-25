# Worker v9：同原提交补齐编译资源

## 本次结论与范围

v8 新 runtime epoch 的严格首末门已真实通过，worker-host Cargo 返回101：原源码选择只有 `.cargo` 和 `codex-rs`，缺少同一提交根目录的 `docs/modules/MODULES.json`。原实际仍为6/40，后续34项没有运行。本包不重分类任何旧失败，也不填薄 AudioOwnerDriver caller 的成功父。

v9 复用原 canonical v6 checkout/cache/target、原 Owner、默认 features 和 Cargo.lock。原完整10460文件准入后，只 create-only 加入 commit `3681dd297fe6b30b1bd27ca13b20e4d78c5ab655` 的原60117字节资源，最后完整核10461文件/110391893字节。原10条命令、40项名称和判断逐字保持，全部需要本轮真实执行。

## 完整输入与权限

- 运行 payload 61件，加SOURCE_FREEZE共62件/1894932字节；bootstrap含原独立Owner共63读/1902655字节，原64读/4MiB门保持。
- 48个沿用运行件和新增资源原文件共49条正常ref来源均已完整读回；资源不得以最新docs或空JSON替代。SOURCE_SELECTION为原实际769字节原件。
- 最终source+freeze+external身份120项；v8原11成员+MF完整两次消费，RESULT/MF另受外层首末SHA门。
- 作者只读并创建不可变Git blobs，零H/Cargo/import/AST/模型/宿主/ref写。Root唯一正常ref发表、create-only物化、AUTH填充和H派发者。

## 原预算与实际待决

H1800秒，work1680秒，final1760秒，两Cargo共享1500秒，4GiB/CPU200；十根完整meter总20GiB、active v6+新v9共12GiB，原10秒cadence及未知cwd边界不变。读8GiB/200000次、写1GiB、metadata8MiB、输出1GiB/256件保持。这些是拒绝帽，不是完成时间/容量保证。

唯一新增checkout写域为原来完全不存在的docs、docs/modules两个目录及其中一个原资源。此前10460成员与全部历史证据固定；失败部分写入/费用保留，无自动清理或重试。当前unit/不完整cwd观测不构成全机无writer证明，历史group_absent=false不变。

## 审阅与发表

CORE_INDEX对应已经冻结的83行资源helper、6Python/20hunks（+101/−19）及有限include来源审计；五元数据精确差分另列。差分行数只用于审查，不能当新建完整大文件的Git改动行数。PUBLICATION_PLAN按完整新增行给≤499分组；大文件的临时前缀仅可用于逐次发表，完成全文前不得执行。

正文协议、SOURCE_BINDINGS、SOURCE_FREEZE、MATERIALIZATION_MAP和REQUESTS的精确pins由DELIVERY_INDEX联结。后继40通过也只覆盖真实Rust/文件fixture/借用与内存资格，不等于权重模型、physical MAC、decoder/full-law或whole HIA后端完成。原薄caller4项仍在独立冻结包，必须等真实成功父再显式重绑定。
