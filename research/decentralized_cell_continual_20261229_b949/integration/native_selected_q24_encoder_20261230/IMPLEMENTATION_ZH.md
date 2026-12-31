# 真实选定参数到 Native SharedEncoder 的有界接通

## 固定范围与当前结论

源提交 `7b768b4a8365e027998196fd8a45b06f5b493639`，tree `1e932e6072ccb7423061c23303d02017bcd0f191`，基底 `4010cf9be3ca9060a0268ddd274a6410c45d4b37`。相对基底共 24 个源码、测试及构建元数据文件；逐文件 Git blob 和全文读回结果见 [SOURCE_SCOPE.json](SOURCE_SCOPE.json)。24/24 匹配是发布完整性检查，**不是编译或原生测试结果**。

实现将真实 Artifact owner 选定并校验的 base、adapter 两份数字 payload，实际送入已有 `PinnedQ24ProjectionV1`，再经已有 FinalUse fence 和指标 WAL 返回真实 `SharedFeatureBatchV1`。它补上此前任意外供 driver 与 encoder digest 之间缺少实际权重字节执行关系的具体接口。

本源没有执行原生资格。测试使用明确合成的参数、teacher 响应和测试签名密钥；没有提供预训练模型、质量结果、PoUW 收益或默认生产部署。原四种子二次读出请求与本工作独立，未重新投递。

## 实际输入、数字模型和身份

独立 schema 为 `hepta.native-q24-affine-parameters.v1`，严格 canonical JSON、拒绝未知字段；完整 weights 和 bias 参与 payload digest。base 输入宽度 1–1024，中间宽度 1–64；adapter 输入和输出均为 1–64，完整形状必须衔接。每份 payload 至多 1 MiB，参数绝对值不超过 Q24 的 8。

输入来自原 Native opaque capture 中完整的 TurnStart request bytes。每个 byte 转成 `byte << 16`，即 byte/256 的 Q24 表示。原 request ID、完整输入 digest、原长度和真实当前 head generation 全部保留。超过所声明 base 宽度就拒绝；不足时按明确 profile 右侧补零。原长度仍参加物理 source binding，追加零字节不是同一请求。不裁剪完整 request、不重贴 EventStem ID、不用已计算 hidden 代替实际 body。原外层 Native 输入上限 4096 没有修改，新物理 profile 明确更窄。

两个真实 `PinnedQ24ProjectionV1` 依次执行 base 和 adapter：完整 Q24 矩阵乘法、原算子的 round-to-nearest-even、再加 bias；超出算子输出范围时拒绝。数值 encoder identity 绑定两份完整 payload、输入 profile 和 padding/rounding law；物理 plan 另绑定实际 kernel digests、原来源/请求、bundle/head 和 runtime/device。旧 Native 输入 profile digest 保持原值。

这是有限的两层 affine profile。没有从接口或合成 fixture 推导“综合基础模型能力”或“替代全面 BP”，没有将 Python 560 维、256 输出实验宣称为当前 native action-head 合同。

## 真实 owner 和执行次序

`LoadedNativeQ24EncoderV1::load` 沿已有 ArtifactSelection verifier、实际 CURRENT、完整 V2 manifest/DAG、原 pinned payload loader 加载两份真正文件。它核对实际 `CellParameterBundleOwnerV1` 的完整组件引用与真实 `LoadedPublishedCellHeadV1`；缓存绑定两 selector claim/trust、owner/storage、bundle 当前 head、数值 head、两 payload 及 manifest。bundle 生命周期 generation 与数值 head generation 分别绑定，不混为一个计数。

调用者从既有真实 Native capture 得到 `NativeStoredTurnV1`，再由原 Memory owner 的 Replay grant 得到同进程 opaque `NativeReplayTurnV1`。准备入口重验原 durable record 和 source admission，并从当前真实 head 配置 SharedEncoderOwner 的 generation。反序列化 DTO 不能获得观察能力，API 不自动授予训练或采用权。

| 边界 | 实际检查/动作 |
| --- | --- |
| 准备 | 原 request/terminal 记录及 opaque Replay；Memory policy/revision/content；实际选定参数、bundle、head；独立物理 deadline |
| worker 前 | 原 Memory owner 重读；完整 CURRENT/manifest/DAG 重读；再次来源重读；新时钟 retained-view 复验 |
| body 入口 | 原 worker 消费独立签名 FinalUse，原重放 fence，实际 dispatch intent WAL；等待后重复 owner/source 复验 |
| 实际 body | 两个真实 pinned Q24 kernel 执行，保持原完整 input 和 request ID |
| body 返回前 | 完整 CURRENT 重读、来源 DB 重读、新时钟 retained-view 与来源时间复验 |
| WAL 返回后 | 保存真实历史 completion ACK，再次 source/current/source/新时钟复验；失败不释放 SharedFeatureBatch，仍保留 ACK/成本 |

`CurrentNativeQ24EncoderV1::revalidate_readback` 只复验最近真正读取所得 opaque views。它对两份 registry view 调原 `revalidate_current_registry_view` 并重新 verify 两 selector，对完整 bundle 各 target 调原 `revalidate_current_artifact_view_v2`。来源查询或 CURRENT 读取耗时不能继续沿用入口旧时钟。

纯复验**不读 CURRENT**，不产生新授权、不认证训练历史。真正 CURRENT、完整 DAG 和 manifest body 仍由前后读取负责。保留原 target provenance 语义：历史 ancestor datasets 不会被错误 union 到当前 target。

独立 Artifact、Memory、FinalUse owner 之间没有全局事务锁。同步文件 I/O、scoped source 查询线程 join 和 runtime teardown 不具备硬实时抢占保证。deadline 是进入/结果接受边界，超期拒绝不表示物理线程恰在该时刻停止。

## 缓存、撤回、代次和历史成本

任一当前 Artifact/selection/bundle/head 检查失败会关闭两份 loaded cache，要求显式重载。已加载 cache 拥有不可变旧字节；后来覆盖磁盘 payload 会使冷加载失败，但不会把已持有 allocation 悄悄替换。因此没有宣称覆盖文件会“污染”全部旧 cache。CURRENT/来源/选择资格仍在使用边界重验。

真实 head 更新要求新 current binding 和真实新 generation 的 SharedEncoderOwner。测试源包括实际 head 8→9、重载同一真实 base/adapter、重新执行原请求，并拒绝旧第 8 代 batch 直接满足第 9 代 head。没有重贴 feature generation。

worker 保留原 plan replay barrier；同一 prepared 重复调用或相同真实 plan 再次准备不会记为新 projection。旧 completion ACK 只表示旧实际工作发生过，不能恢复后来撤回的 Memory Replay use，不能变成新训练/采用许可。

`NativeQ24EncoderWorkV1` 记录实际 backend/source owner 进入次数、来源等待和算术耗时、projection 次数，以及“已进入完整矩阵”的 MAC 上界。MAC 上界不是逐指令测量，失败行可能提前停止。RSS 是一次实际进程采样，不是峰值。未采样 CPU/lock wait 保持 None。准备阶段的全部 I/O/内存成本没有被这些字段全面测量；原观察 encoder_attempt 是同次调用历史成本，重复读取 proposal 不增加 work。

## 宿主装配和仍缺的真实材料

这是显式 opt-in API，没有自动装入 CLI、普通 provider 或默认采集。真实宿主需要提供符合新 schema 且已由原 owner admission 的 base/adapter 文件、真实当前 bundle/head、两项 ArtifactSelection，配置实际 Linux 可执行映像的受保护 expected digest，并由真实 issuer 对精确 prepared plan 签发 FinalUse。fixture 自行计算测试进程映像 pin 不是生产发行者认证。

Memory Replay 的 consumer、workspace、parameter_scope、policy revision 和原内容 revision 必须独立许可。Artifact 发布/选择不能替代这些许可，也不能替代 CellUpdatePort 学习权限。API 可将实际新 features 送入既有 `observe_cell_head`；候选独立评估、发布、采用仍由原 owner 分别决定。

`CurrentNativeQ24EncoderV1` 执行期间持有实际 head 的 mutable borrow。若宿主同时构造 `CellHeadObservationHostV1`，需用两个分别由真实文件加载并重验、指向同一当前 artifact 的 head 句柄，或释放 encoder session 后再建立后续 host。不能从同一个 mutable head 同时借出两个 owner。

实际缺失的外部输入包括生产训练/预训练参数、发行者选择及执行授权配置、真实用户许可、独立质量和收益验证。代码不合成这些材料宣布 ready。

## 分阶段审查与资格

源码按实际依赖保存六个普通提交：selected Artifact owner、物理 driver、真实来源 DB 门、真实 owner/Native fixture、等待后时间复验、完成后来源撤回控制。累计变动较大，分别审读这些阶段；没有改正在独立受测的资格源。

新增测试和最小资格见 [QUALIFICATION_ZH.md](QUALIFICATION_ZH.md)。测试支持均在独立文件。没有新增第三方或内部依赖，没有修改 Cargo.lock/MODULE.bazel.lock；Worker BUILD 明确列出新增六项 include_bytes 输入。Agentd 原 BUILD 已包含递归测试源和 native_terminal_owners_test_support。

Agentd 无 pretty_assertions 直接依赖，采用根代理已确认的显式 std::assert_eq!，没有为断言宏扩大依赖。独立审查还指出部分新多参数数字调用需补 AGENTS 精确 argument-comment 注释，以及少数已克隆值的 self-equality 可移除；这些是后继静态清理项，不是本固定源原生已通过的证据。
