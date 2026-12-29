# N1 R1：原 StateWords 的具名数组身份

本包是独立新 consumer。旧 df047 N1、7c11 fresh-F consumer、08d V5 encoder 和544f fresh encoder 原字均不改。R1 没有作者运行、模型调用或实际成功；由 root 审阅、安装并作新的明确一次资格。

## 确定实际失败与修复

旧 job `1a2bf18af13-49c7-e38e` 的实际 receipt 为 failed，原 error 位于 `ld_step.output_identity → natural400_common.seal`，消息 `Only F64 words are sealed`。receipt 报 wall789.0819438509934s，closing_errors为空、完整归档69,243,525B/2083成员/SHA `3f22d4876eef4805838b64d0021a20d1acf5731bf576fa70aafadd2aa53d0656`。本包逐字保留原 receipt、request/start/status/logs 四次观察和原实际输入；整个失败大档仍按这个真实 locator/pin 保留在原输出，由 root 管理。本轮作者没有重复读取或重跑该大档，也不把其中归档完成误记为科学成功。

确定源 ABI：`qvi_batch.State.arrays()` 返回四个 ndarray；实际 `gain_parent` 和 `ActiveStep.output.state` 是 `learned_mass_readout.StateWords`，后者是 `natural400_readout.StateWords` 的原 alias，其 `arrays()` 返回四个 `(name, ndarray)` 对。旧 `zip(names,state.arrays())` 使 seal 收到 tuple，而非 ndarray。该错误不是 dtype 数值精度问题。

新 `ld_identity.state_items` 精确要求这个原 StateWords 类型，保留原 `state.validate()`，并按 boundary/active/age/escape 四字段 getter 取原对象。形状仍为(1,8)/(1,8,40)/(1,8,8)/(1,8)，全部原< f8有限数组（实际dtype字符串为 `<f8`）。不做 `asarray`、astype、owned、flatten 或任何值转换。ld_step 仅新增此 helper 的 import，并将错误 zip 替换为 `state_items(state)`；其余 actor/kernel/q16/flow/codec 算术原字保持。

## 身份定义及别名边界

selected identity = 原 seal 在新 profile 域中封存：原 owner/packet/parent/physics/flow metadata；四具名 StateWords 字段；四个原 raw block；四个原 output block。每个数组由 unchanged seal 写入名称、shape及 C-order原F64 bytes。字段的 dtype/type/有限性由原验证器及新明确getter门核对。新 helper 只构造持有原数组引用的外层 tuple；数组对象不复制、不重排、不替换。别名拓扑继续由原 typed Store/GraphView 的全图比较验收，单一 word seal 不冒充 alias 图证明或对抗性认证。

Stop 和 paid 分支都给出原 StateWords：Stop来自原 gain_parent；paid来自物理cache后经 ActiveStep原对象carry。原 q.State只存在物理 step/trace 内，不再混用其 `.arrays()` 约定。新 max2 候选另行检查同边界，不自动被本包准入。

## 两种明确 F 来源

R1 只接受两个固定来源：08d556f6… 原已成功 V5 F，或544fbf26… 独立 fresh F。二者使用同19件58b6数值/typed算法门；本包记录完整原Mfs与逐件静态比较。绑定字段必须显式给实际 provider SHA/root。每次仍调用该实际 provider 的 `completed_unit`、完整 F normal/receipt/source/ZIP、42captures/44frames和ticket/observed words核验；未成功的future F不接受。不会将 fresh F 的normal伪标08d，也不会因返回值相同推断来源相同。

源外 `BUILD_BINDING.py` 只序列化 root 已提供的完整实际原件，execution_authorized须由root显式给出；两个模板该槽为false且所有futureactual为空。每个调用使用新R1 key、独立metadata/output。当前没有新F或新N1执行请求被作者发送。

## 数学、资源和收尾保持

一root/common4、一次action、最多一个event/selected branch、0/16 ticks、原gain/flow一次、最后一处ASCII94适配和完整4codec；Stop/paid Recorder99/121，独立ActiveStep0/3；原现金公式及1/16 cap不变。随机固定词不是随机性证明。0 target/quality、0 native/HIA、0 VJP、0 foundation调用（F为独立normal）、0权重更新、0 Agentd commit。

原work900/close180/absolute1080、normal1140、CPU840/900、AS3GiB、1CPU、所有capture/raw/ZIP上限不变。保留失败、全source前后、原typed关系、全部sampler原字、完整ZIP CRC/SHA/EOF和绝对关闭。原失败不回填PASS；R1实际仍是待执行。
