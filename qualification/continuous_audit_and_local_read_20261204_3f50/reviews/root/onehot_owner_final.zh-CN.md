# Root 对 OneHot B2/B3/B4 的最终源码复审

结论：`IDENTITY64-01` 在 B4 后继上 **SOURCE_LEVEL_CLOSED**。这是一项源码与合同结论；新 profile 的格式化、编译、测试发现、实际运行、Worker 安装及跨仓库接入均 **NOT_RUN / 尚未完成**。原 numeric、B1/B2 及最初审查保留，不能回写成它们原先没有该问题。

## 1. 真实问题与四处修正

原 `SharedEncoderOwnerV1` 对 opaque driver 的验证绑定 request、generation、声明的 encoder、输入摘要、输出摘要与输出 values，但通用 driver 可以把不同输入映射到同一 one-hot 输出。仅凭 feature-space digest 的名称不能推导 driver 执行 identity64。

新的窄域原先按输入摘要隔离训练与保留材料，却没有处处核 input digest 与实际 one-hot values 的 identity 关系。这允许符合 generic owner 合同的结果违背新 LocalRead identity64 合同。当前私有 `LocalReadDriver` 本来是 identity，故本记录不宣称已发生生产越权。

B4 的共同 `local_read_onehot_class` 在长度为 64 后，执行 `input_digest == canonical_shared_encoder_input_digest_v1(features)`，然后再检查 one-hot 形状和允许的类别。实际四个调用分别是独立 proposer 的样本、live learner 的训练行、live learner 的保留父行和 cold material。原 paired-retention validator 已要求父子 input、feature digest 和完整 values 相等，因此父行的新检查同时约束候选行。

新计划语义摘要增加 `canonical-identity-input-digest`。同一个旧 plan digest 不能暗中表示增加后的规则。原 Legacy、Dual 入口保持原有通用表征语义。

## 2. B2 实际持久链复核

Root 全文读取两个新生产体、六个旧文件的完整增量，并读原 completion、Dual material/history 及 B1 原保留门。新 admission/use/completion/evidence 采用独立域；不匹配新 canonical dataset 前缀的输入仍进入原严格解析器。新域不能被用来放宽旧域，也不伪造 Dual 条件数或残差诊断。

原 admission 起点经过两次 current authority 检查、实际提案和原 completion 验证的 3,454 B 前缀相同。加入一项私有 evidence 赋值后，persist/status 尾部与原实现逐字相等；原 Store persist/witness 完整尾部不变。该事实只说明控制流保留，不能证明当前权限来源已安装。

冷读只解析历史数据，并重算原整数统计和 gap；它不重新运行浮点 fitter，不创建 live batch 或 permit。完整 proposed artifact、数值 receipt、成本、计划、上下文与 Candidate/NoUpdate/Err 的关系分别检查。未观测权重列被冻结，辅助 value/uncertainty/abstain 受原 kernel 约束。共享 bias 仍可能影响未观测类分数，不能据此取消 retention。

## 3. B3 六项定义审阅范围

全文读取 `cell_head_training_onehot_test_support.rs`、`cell_head_training_onehot_tests.rs`，以及已有两个测试文件的完整新增部分。使用原真实 fixture authority/journal/store/encoder owner；显式测试管理员只批准该 fixture 的确切 use digest，不被描述为生产 issuer。

六项新增测试定义分别覆盖：

1. 独立 use intent、Candidate、原真实 retention、普通 artifact、冷读、同请求不得再拟合、上下文变化拒绝。
2. NoUpdate、fitter 拒绝和 retention 拒绝分别保留实际 attempt，不能把数值 proposal 当成成功 Candidate。
3. 原 writer 为完整 admission/completion 两帧形成 witness 后，拒绝 cost/gap/statistics/profile/retention 篡改、伪 Dual diagnostics 和旧域混入。
4. 实际 authority 在 admitted 后变化，留下 AdmittedUnknown，不运行 fitter，也不从 cold read 获得许可。
5. 冷材料保留合法 feature values/hash、改变 input hash 并同步重算外层 dataset 摘要，仍须因 identity 合同拒绝。
6. 使用真正 generic SharedEncoderOwner 和非 identity driver，分别把合法 batch 放入 live training/retention，验证新窄域必须独立拒绝。

这六项是定义与静态审阅。没有通过 `cargo test` 发现或执行它们；不能继承旧 397 项结果。

## 4. 独立机械核验

`verify_b3_b4.py` 从 Root V4 完整投影出发，顺序核 numeric→B1→B2→B3→B4 五层。每个 before 与实际当层映射一致，每个实体大小、SHA256、Git blob、mode 一致，五份完整补丁精确重构。B3 为四路径 375+/0−；B4 为四路径 17+/9−。B1 测试体在 B3 中作为完整原前缀保留，六项新定义从真实源码提取。

最初机械脚本错误假设 numeric 层和 owner 层使用相同的 diff header 格式，核验停止。首次脚本与失败记录保留；后继明确区分 numeric 的 plain unified 与四个 owner 层的 Git headers。源码没有因该错误改动，后继全补丁核验通过。另按实际 validator 的 `before`/`after` 别名读取等值条件，而非猜测变量拼写。

完整结果：`ROOT_SOURCE_READBACK.json`，28,758 B，SHA256 `aef288ba862c7d039a8ecd7609fc749fa50614b1e507d65756d52bed6596e27d`。

## 5. 不得由本审查推出的结论

`64n` 只计算一遍 one-hot 形状检查，新增 digest 序列化/hash 的时间与 buffers 不在该项内；logical numerical payload 不是 RSS。三次 completion material scan 上界也不代表 admission、权限、磁盘与所有运行工作已经计量。

当前 Worker LocalRead 默认仍使用原 Dual，新 exporter 与 Chain HQLX decoder 也只接受 Dual。OneHot 的数值库、真实 learner/journal 源码、Worker 显式选择、跨库 profile 和运行资格是不同阶段。本次只关闭已发现的输入合同源码缺陷，未证明时间加速、任务效用、跨 Cell 学习或 foundation 能力。
