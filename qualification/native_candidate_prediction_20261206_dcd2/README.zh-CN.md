# 显式候选预测：原生数值消费资格

## 本次实际完成

在真正的 common780 detached worktree 上新增 --predict-candidate 显式入口，读取保留的 strict CellHeadArtifact 与完整原配置，调用现有 FrozenCellActionHeadV1 和真实 identity encoder owner。它能返回实际14维特征、action logits、value、uncertainty、abstain、唯一 argmax 描述、每次 encoder/head 调用次数和时间收据。原 --inspect、默认 worker、原 Mac 服务和原四个二进制均未改变。

唯一新增 integration test 实际运行1次、1 passed、0 skipped，Nextest ID 39692382-cec7-42c6-a23e-72c2f2af0229，测试1.994秒；连同必要本地 crate 重编的 test 命令约152.5秒，准确外层结果见归档。六条原封存合成输入的完整数值输出逐项匹配独立整数 oracle。拒绝案例包括相同输出目录、错误候选 pin、改写动作含义并重算配置 hash、不同 request ID 的相同 Q24 输入，以及 authority custody 重叠必须零新目录/零文件。

这六条是既有合成训练/retention输入，未引入 fresh 泛化评估。没有新增 provider、teacher、fit、Memory授权、ModelUpdate签发、adoption或effect调用。actual结果保留 DENY_ALL、candidate_adopted=false、current_source_permission_revalidated=false、independent_usefulness=false、pouw=false。真实用户 batch 的两条 capture 与账户额度拒绝不在本资格数据中。

## 源码与构建身份

父提交780177fcc42ea65f4410d14116d9c342ab3dc871，tree ddf853e51f8ec459b81dc8c7804b140f361fc3da。原Mac checkout有14项既有格式工作树差异，因此没有复制其dirty source：实际 git worktree add --detach 后逐一校验全部12,413个tracked项。再只安装8个预测source/fixture路径，成为12,420项，全部regular源码/build输入刷新mtime并重新核对内容与mode。

目标目录通过实际 cp -cR 从既有target建立独立副本；sentinel内容相同、inode不同，原target及保留bin不被写入。本次没有宣称独立校验每个旧target字节；所有本地源码路径实际重新编译，外部依赖缓存保留。原source工作树diff和原target sentinel在准备前后相同。

实际test调用的二进制为78,538,832B，SHA256 54a4806d454809d23bc3f65996ceed2a02ad0e35716e4081e7cc62aa0e5f9a74。它是Cargo integration-test构建，feature union可能不同于普通production构建，不能称为已部署的新production binary。本证据不包含78MB二进制，仅保留实际路径、hash和来源。

最终scope为9项：8个原预测source/fixture路径，加旧operator_action_sample.rs中被operator binary实际使用的一个reexport的局部lint保护。没有新增Cargo依赖。测试fixture的include_bytes由原BUILD宏的tests/** compile_data范围覆盖；本次没有执行新预测层的Bazel build/test。common780的独立Bazel lock-update证据在另一个资格目录，不能扩称本层Bazel测试。

## 保留的失败与接续

| 原durable job | 实际结果 | 接续范围 |
|---|---|---|
| 1a24c557303-e37d-1476e | test1/1通过；随后 scopedfix101；outer1 | Clippy在不消费该reexport的旧integration目标中自动删除NativeCalibratedDatasetV1，导致真实operator binary unresolved import |
| 1a24c5e0f52-e37d-147c7 | 必要reexport恢复并加局部allow后，scopedfix0；scope守卫1 | 唯一越域runtime改写是等价method-reference，但Clippy用了全限定路径，与守卫预先写的短名称不同；原差异完整保留 |
| 1a24c5f79b4-e37d-147dc | 精确恢复旧runtime，justfmt0；outer0 | 没有重跑test或fix；全source最终范围核对通过 |

局部allow有明确原因：同一源码被不同integration目标与operator binary独立编译，后者确实需要该pub(crate) reexport。它不改变类型、可见性或权限。没有降低全局lint门槛。原fix101及其实际删除diff、后续守卫拒绝均未覆盖。

Clippy对新预测模块仅去掉两个冗余借用并将ToString闭包改为方法引用；fmt只改变源码布局。源码收据分别保留测试前、fix前、fmt前与最终完整身份。按仓库AGENTS要求，fix/fmt后没有重复已通过的测试，不把最终格式字节说成再次实跑。

## 原权限与正式采用边界

配置pin绑定候选顺序、动作含义、instruction、score semantics、policy、objective、OOD与归一化范围。按该完整原配置重建的parent必须逐字相同；候选必须是同Cell、encoder ABI、维度的恰好下一generation，且所有非action参数保持原值。新输入复用原canonical decoder和profile encoder，不接受新的动作顺序来重新解释旧权重。

历史完成result是描述证据，不会被转换为ObservedTurn、当前Replay许可或再次签发权。数值入口不打开原authority custody，不恢复Memory owner，也不声称原source grant仍有效。真实正式采用仍需要当前source/registry/selection/activation和effect相应owner；现有tabular终端候选消费API不能充当dense CellHead已经采用的证据。

每次实际数值调用之前fsync admission、之后fsync完整attempt。输出目录create-only；有admission而缺结果只能保留unknown，无自动resume或重试。明确另开目录再次请求不被称为durable attempt去重。

原完整静态设计和独立审查按初始冻结身份保留在归档。独立审查指出的custody预检顺序问题已在实际CLI拒绝案例中检验。测试通过只证明该有限数值消费路径及拒绝边界，不证明模型质量、跨用户因果增益、独立usefulness、Foundation Model或PoUW。

