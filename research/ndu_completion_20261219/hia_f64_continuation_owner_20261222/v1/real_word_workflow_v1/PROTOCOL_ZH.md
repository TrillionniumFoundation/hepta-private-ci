# HIA v8 字值资格：正常工具请求，SOURCE ONLY
## 1. 当前实际发现与准确目标
本轮仅只读 hia_describe / hia_read，实际 catalog 仍为 61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8；backend/worker 分别为 929d12c5… / 7f767953…，完整身份在 CURRENT_PROFILES.json 与原回包。
本新函数源码严格复用已发布 e7744f404c7b8ef75198af62b73a7517c1e55214 的 word_proposal.hepta（702 B / 5fe5a3c7cba314a9d18bc93e8adc91b994ae3a2f16d45f17e7ebcafa45593882），不重写或加入 opcode。12 组参数/期望沿用 WORD_CASES.json 的十进制整数字值。
资格目标是实际 direct shared image 在固定12组输入上的返回字值，以及4个精确外部 ABI 非法参数拒绝。不是 F64 求值、内存CAS、整批原子更新、模型成功、四模态部署或 HIA 采用。

## 2. 为什么正常工具路线需要五个隔离 context
当前公开 evaluate 不接收临时 arguments 或 workload，它读取不可变 context.workload；_native 明确绑定 artifact 的 context。不能把同一个 image 的 metadata 改到另一 context，也不能覆盖旧 workload。
本计划由一个正例 context 加四个单反例 context 组成，五者导入完全相同的已冻结源码；各只允许1 candidate。同 context 内 evaluate 的 baseline_artifact 与 candidate_artifact 指向该次同一个实际 emit 返回值。没有虚构 baseline，也没有与原 UNKNOWN selector 共用 context/key。
四个非法值放在第一个 u64 参数，另两项为整数0：-1、18446744073709551616、JSON浮点0.0、JSON布尔true。浮点刻意保留0.0文本，不转换为0；普通 JSON Schema integer 可接受整数值浮点，但实际 scalar_value_valid 要求 type(value) is int，故应在实际 ABI 检查拒绝。
每个反例先完成其自己的正常保留/context/import/Core admission/emit；evaluate 应被 validate_cases→validate_arguments 拒绝，期望 E_HIA_ARGUMENTS / admission / “call arguments do not have the exact declared scalar types”。更早的 schema、context、构建错误不计作 ABI 通过；必须原样记 incomplete。
这五份构建是当前工具层不可变 workload/context 合同造成的显式成本。本包没有另写动态 runner、没有借私有 lease 调用，也不调用 acquire/adopt/release/rollback。

## 3. 请求与顺序
REQUEST_FLOW.json 固定35次待授权调用：9 artifact、5 context、5 candidate、6 verify、5 emit、5 evaluate。每步 request_key 事前固定；这里只写模板，未调用任何一个效果工具。
前四项保留源码、正例objective、反例objective和费用policy。随后完整做正例，再顺序做四个反例；不同时创建五个开始计时的 context。
正例 objective 要求 core_admission、encoding_check 和独立 native lowering_refinement，允许同字节 unchanged；反例 objective 只要求 core_admission，因为它们检验前置外部参数拒绝，没有 native 通过主张。
正例 machine verify 的 subject.kind=native_artifact，并绑定该次真实 native_artifact/build_receipt；不能请求 canonical_lowering 后把 unsupported 当 proved。结果必须保留 checker/profile/assumptions/unproved_obligations 及原五个 SMT 义务；证明范围仍是独立有限模型。
每个 context 固定 max_candidates=1、max_model_tokens=0、max_total_wall_ms=180000、max_native_wall_ms=10000、max_memory_bytes=268435456。明确上界为5×180000=900000 ms context窗口、5×10000=50000 ms native预留，彼此不当实际耗时相加。
正例 warmup=0、repetitions=1，计划两个相同 artifact角色各12条 native 和VM观察（24+24），不是24个不同case。四反例预计到 ABI gate 为止，实际未报告的子调用数保持null，不从错误字符串伪造运行账。
cost_policy 外部 model_tokens/model_wall/discovery_wall 仍null、external_costs_complete=false，expected_invocations=0指未来部署调用数。实际发现、构建、验证、native、失败控制开销全部保留；不报告 net benefit。

## 4. 真正结果与未发行引用
模板中所有 context/candidate/native/build/verification 引用都为null，只能消费前序实际 completed 回包。CURRENT_GAPS.json 明确本新函数尚无保留Core/native/lease身份；发现profile不等于已取得context或许可。
render_request.py 是不导入HIA的纯JSON绑定器。它只生成一个新请求文件，绝不派发；要求前缀请求实际完成或四个精确预期拒绝，否则中止。实际JSON整数一直由Python整数处理，不经binary64。
该绑定器不替代完整服务器原回包和结果阅读。正例 evaluate 之后还须按 READBACK_REQUESTS.template.json 用 hia_read 取 measurements/full_cost_ledger，按服务器 next_cursor 无损读到结束；保留原artifact引用与完整字节。
正例准入需要真实报告 complete/planned_complete/termination_confirmed、outcome=unchanged，以及12条参数/期望与 baseline/candidate VM/native 的全部值逐项相同；检查返回是精确整数并保留大于2^53的位模式。报告顶层 completed 或 Host fake通过不够。
四反例各须其实际 evaluate 的明确E_HIA_ARGUMENTS拒绝；保留原错误相位和详情。若意外进入VM/native、timeout、unknown或缺完整终态，本资格不通过，不新建key自动重试。
原 x230 selector UNKNOWN 不属于这些新请求，不观察/采用/复用其artifact，也不把新失败覆盖旧记录。

## 5. 来源边界
discover/profile原回包是当前已安装合同的证据。固定 Hepta17a779bd 的代码作为可核的调用顺序/类型规则来源；本包没有新读取服务器所有安装源文件，故不把该Git版本的每一行自动等同于当前worker原字节。
源依据：hepta/hia_agent_service.py 的 _hia_context、_native、_hia_evaluate、invoke_lease；hepta/hia_agent_buffers.py 的 validate_cases/validate_arguments；hepta/hia_opcodes.py 的 scalar_value_valid；hepta/hia_agent_contract.py 的有限JSON Schema规则；hepta/hia_agent_store.py 的数据解码与错误相位。
若真实当前worker的拒绝层次不同，保留差异和缺口，不临时改预定期望或替代执行路径。本次所有effect、资格与Native执行数均为0；根另行审阅/发布和派发。
