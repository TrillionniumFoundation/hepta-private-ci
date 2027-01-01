# 旧 H36 已有生产者：只读接点补充 V2

本补充保留首个25件包29369536ae0de406e1d2c94f45e6f13900661549的全部字节。只增加 legacy_observation.py，不改变原选择核心、原六个测试、原H36 controller/audit_control或owner。无新runner，无实际执行。

## 能直接复用的已有路径

原控制快照已经持久保存完整 plan_tsv 与 setup_json。controller.setup 中的 runner.solve 是原 admitted setup 的一次实际生产；controller._plan 只校验摘要、decode和缓存，不重新求解。controller.observe/audit_control 从该原计划重放已提交前缀，原 step 再调用原 choose 和同一个 JointForward.execute。旧目标生命周期本来就存在，不需要以一个新 DENY_ALL stub 替代它。

新入口为：
four_modal_selection_increment_v2.legacy_observation.observe_legacy_plan(controller, work=..., trace=...).

它首先要求确切原类、READY且已有plan/setup字符串，未setup或残缺来源直接拒绝。随后调用已写的真实owner捕获，对保存的原字节再用原 qualified_tail_codec.decode 校验，调用原 choose，不调用 setup、solve、step、restore、raw_input、model forward、admit或complete。capture内的原observe可能重新解析/cache保存的plan，这是只读字节处理，不是重新规划。

返回 LegacyPlanEvidence 包含捕获、完整原 plan_tsv、完整原 setup_json 和至多16KiB的当前选择说明。记录保留原输入/计划/receipt/快照摘要、profile binary64字和原root报告。所有值明确标为 ORIGINAL_BINARY64_CODEC_NOT_P256；没有新构造P256误差界。

## 当前时钟与原区间角色

进入TAIL前，原节点layer=sum(progress)=当前slot，可保留该STATE的optimal与frozen policy两区间，仍只是原solver报告及原codec的二进制浮点表达。

进入TAIL之后，slot继续走而progress不变。原节点TAIL区间覆盖的是进入该节点时的整个剩余时长，不能挪作现在的值。故 original_node_values_at_current_clock=None，current_value_unknown_after_tail_entry=True。原initial-root报告仍作为历史证据保存，不称当前时刻的值。

原ACTION栏使用原最优续行，不是“该首步后沿全局固定选择表”的同一个Q^π区间。因此本入口不把ACTION栏包装为新ActionValue。即使STATE.policy有固定策略含义，也不自动转换到新目标或P256。

选择说明后再次 require_current；行政恢复epoch或任一真实前沿/余额/retained变化都会拒绝。历史记录依旧保留旧pre-frontier，不以新epoch重做旧batch。

## 仍然未完成的内容

新接口是可调用的旧目标证据观察器，不能称新 bounded-score integration closed。真正执行仍沿未改动的原 FourModalNduJoint.step；本观察器没有执行方法。

旧completion/holding目标在固定成功动作与成本的progress quotient中没有decoder内容质量项，故对decoder内容参数的该目标导数为0。旧闭环存在不等于新训练闭合，也不解决有限标签joint law、内容效用或自然校准。

新目标的readonly选择入口仍强制owner objective匹配；缺producer、不同objective、未知全策略上界或未证明新增保存容量，均不能靠此旧计划升级。

## 字节与计量范围

最多返回原2MiB plan、32KiB setup、64KiB快照、16KiB说明，共2211840字节，另有原decode的有界对象及caller trace。本入口不重新写入owner，不假称这些复制品已被其retained账本计入；证据默认私有。

共享同一个caller Work。两次capture各至多11个复合reservation，另4个legacy复合段，总至多26；这些不是native W，也不是全部解释器/SQL/torch校验工作。新增observer host费用保持None，不声称读取免费。原root completed_native_work仅是旧receipt/plan报告的已完成W，不计为本入口的新调用。

失败保留同一primary/traceback、原计划/receipt及已完成解析/选择，最终核当前状态和deadline后才returned。6个原synthetic测试不变，未增加伪造真实controller测试；新增入口尚未调用/测试。新增98生产行，总生产490行；各逻辑文件均小于500行。0 AST/import/test/candidate/reference/model/native/provider/ref。
