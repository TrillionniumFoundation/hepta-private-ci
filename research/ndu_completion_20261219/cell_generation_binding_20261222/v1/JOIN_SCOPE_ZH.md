# Cell / generation 源码合流

固定 research 父39c0ecdfb3911a9d9fbd79f74802e4cf6f6cb232；main 原料父cc50d7e0cabefe53f9da8f02d29b139f72107122。本包19目标209214B，24 hunks +2503/−3；七组实际源变更235/435/357/443/471/265/300行，均<500。九旧路径有完整父pin，十新路径有固定树缺省证据。SOURCE_MAP给出逐件正文和补丁。

这是source-only候选：0 Cargo/AST/模型/H/宿主/ref写。main、HIA、历史worker40/10及全部失败原件不变。实际构建与测试为null，不宣称merge、部署或媒体模型通过。

## 原生命周期与新绑定

恢复main已有CellSequenceReader/input/bridge/staged及测试，沿用原Unix FinalUse、control/metrics两WAL和Cell owner，不复制Owner或grant。readout仍是明确scalar-axis，不是通用训练encoder。

新增235行GenerationCellObservationV1必须从原CellOwnerJournalReadbackV1构造。已有readback持共享journal锁、重放完整table、核独立witness；原writer须先释放独占锁。构造核definition/runtime、provider generation/encoder、frontier、head/width、完整HCSQ0001、semantic request、committed lookup、当前checkpoint及DENY_ALL；pending/错接/历史state拒绝。原reader.encode复核HCSQ全字段并复制已有Q24，无新增神经forward。

绑定私有保存state/receipt/input；外部clone不能修改内部状态。使用前再次核exact current state/lookup/no-pending，再核decision observation与request payload。通过后恰一次调用原session.execute；没有新完成分支或重试。原execute再次self.plan()并保留worker/model/generation/request/grant门，begin后真实driver、terminal与validator才进入refinement/emission。Cell receipt、planned selection、reservation均不是output；完成仍查询原session.completion()。

## 保持性质和明确前提

新门拒绝不调用execute；通过恰一次原execute。因此原single-use、费用、失败、terminal/validator行为保持。当前性依赖原锁/witness合同，不证明全机无不守约writer；host仍负责witness/source/table真实性。HCSQ摘要不同于Cell operation和SharedFeatureBatch canonical-Q24摘要。实际driver消费这些bytes仍需独立合同。

Cell cost原字段保留；新readback/hash/copy开销需未来caller单列，不能伪称零MAC。generation modeled units、worker tokens/memory与Cell cost分别记录，效用不签发资源权限。Cell monotonic μs、source expiry与worker now_ms不自动同域；各原准入负责时域，不刷新grant。

readout含reader/input源fingerprint，provider/runtime也绑定原文。新增module/export行虽不改数值主体，仍改变source profile；不得沿用旧main head/runtime/definition身份冒充新资格。未来table/readback必须绑定候选实际源与executable。

## 有限验证

计划为main staged3＋bridge6＋新generation8=17个exact lib test名，全部未运行。新八例用原Unix/Cell journal和Q24 Reader；generation是明确scalar fixture，实际计算3×1+2，validator核保存8字节，不是媒体模型。源码预期九次Cell fixture、七次scalar driver；原runtime_profile经OnceLock调用sha256sum绑定executable，不能称未来零子进程。

覆盖reader/input/observation错接、未提交lookup、reset/pending、driver/validator失败计费、refine后重复request、取消/超时及advisory abstention不等于完成。原encoder八例及generation行为仍需目标树回归；本包不派发或重分类旧40。

真实Native CLI与库wrapper分离，JSON-mask状态与Cell状态未定义映射；逐步NDU/FinalUse承接仍缺。见CALLER_TRACE_AND_BLOCKERS。这里不删CLI拒绝门，不伪造映射或completion；后继per-step provider另作增量。
