# Calls4 控制器核心 V1：源码审阅边界

状态：SOURCE ONLY。本文伴随三份新核心及原件的精确复用；没有导入候选、构图、调用选优界函数、原生求解、模型或训练执行。后继资格、实际输入、运输及 RUN 均须另行冻结审阅。

## 1. 新问题与绑定

命名空间为 four_modal_ndu_tail_calls4_v1，类为 controller.FourModalNduTailCalls4Joint。原 FourRegistry、JointForward、JointOwner、Binding/Cost 和模型 codec 保持精确源身份。新硬预算显式为 (4726272,4,619,68688)；只改变 neural_calls 请求上限，原 H36、偏好、报价、holding、profile、quota80 和 retained64MiB 均不变。

portfolio.objective 直接调用原 contract.ndu_draft(HARD_LIMITS)，再绑定实际 registry generation、support、resource_digest/resources、全部8件本包源及真实 NativeIdentity。不会调用 limited_contract.descriptor，设计稿的 source_only/native_execution_observed 字段不进入可恢复 objective。模型 generation 仍是原真实 generation；新的 objective 和控制器输入/源码身份使全部5个 Binding 对应新请求，不伪造新的模型权重身份。

## 2. 物理状态与格式记录

limited_contract.py 和 limited_graph.py 精确复用原已审设计字节。build_structure 的函数尚未执行。运行时它应返回93物理前缀、28不可达格式记录、121总记录、200服务边、120尾宏、320总边、37层、最大宽27。

portfolio 再显式检查物理映射唯一性、顺序、预算、padding 无动作和服务边不能进入 padding。四 BIND 中的状态映射和 context 同时绑定实际请求、全部数值节点及不可达记录；只有93个物理进度进入 ids。不可达记录的原生工作仍纳入实际 W 和 setup 费用。

controller_state.physical_node 对 every committed progress 要求原硬预算可行、ids 中存在、节点 padding=False、层等于进度之和且节点身份一致。选择服务时再次拒绝 padding 后继。恢复也重建同一绑定和映射并执行该检查，不将 padding 解释为模型 payload 或 owner 状态。

## 3. 原生调用与真实返回策略

native.py 和 qualified_tail_codec.py 与原四NDU核心逐字一致。本包通过相对导入产生本包的 NativeIdentity/NativeRunner 名义类型；资格入口须使用本包类型，不能直接传入旧包另一个同字段 class 实例。

仍然先由 owner 准入一个 setup attempt，再调用一次冻结 binary。30s/1e7 原生门、host45s、输出字节门、root gap<=1e-8 和 DENY_ALL 不改。原生 stdin/stdout/receipt 原件保存，失败不重试。

新 require_tail_path 仅检查已解码的实际 table：前4槽均为真实 service，随后进度为(0,2,2,0)，第4槽原表确实选择 TAIL。它不会改写任何 choice、继续值或计划。该条件来自预声明选择余量证明，不作为偏好调参。若不符则在 setup 已准入但尚未 complete 的回调内失败，原生原件及 owner 失败状态保留；不能注入预期策略来通过。

完整原始表、实际 W、setup receipt 及费用作为原 controller codec 支持的字符串/整数提交。restore 只读原表，不创建 runner，不调用原生或 raw loader。缓存仅缓存该原始字符串的严格 decode，重算时仍核同一输入摘要和选择条件。

## 4. WAIT、真实计费与终止

类接口保持 create/restore/observe/setup/step/cleanup/close。create 的实际 owner initial budget、choose 的合法动作、audit_owner 的 initial/remaining 全部显式使用 HARD_LIMITS，无全局常量 monkeypatch。

操作名使用 four-calls4-ndu-setup、four-calls4-ndu-slot-NN、four-calls4-ndu-cleanup、four-calls4-ndu-close。每个 service 保持 controller+model 两票据；WAIT 为空 model actions、独立 controller 准入/提交。slot4 的 first WAIT 成功提交后为 slot5/tail_remaining31；之后仍真实提交31次 WAIT。不存在宏跳过剩余时槽或额外 g 映射。

deadline 时对所有未完成成员与 controller 联合 cleanup，再 close；stop/close 声明费用到对应提交才计入。typed owner 操作上界51，仍保留 quota80；预期选中路径为45。实际计数只能由后继资格报告。

## 5. 资格层交接

natural 负责新资格层，包括真实 first-WAIT complete_batch 已提交但 bridge 尚未返回时 exit75、fresh PID 缺失5份 raw、只用 DB 恢复全部5成员/fence、31次真实 WAIT、0新增模型和0原生重算，以及正常/恢复终态对照。保持旧 full-budget TAIL=false 证据。

后继资格还须保留16坏表、旧/错 objective 及失败 owner 拒绝、一次已准入的真实原生失败、不退费，以及每次失败的有限 JSON/live 计数。不得从本核心源码审核推断实际 TAIL 覆盖已通过。实际调用计数、序列化尺寸、W、延迟和费用均仍待运行。

此候选只请求源审，不请求运行。此前 baseline79 源、原四NDU57 源、原有限核及所有实际结果未修改。
