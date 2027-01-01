# HIA 真实 140 条 raw-F32 gate 的有限执行协议 V1

## 1. 本包已经完成什么

状态是 **BYTE_PREPARED / HIA_NOT_SUBMITTED**。只运行了一次纯字节准备函数：从已经发表、完整 SHA 绑定的原文件提取真实 F32 位字，按固定格式重编码门体，并复制先前已经取得的 route 期望。没有运行新的量化、距离、半径构造、VM、native、模型或 NPZ 解码。原 Q16 fixed64 V2 成功与 V1 时钟失败保留为各自实验，本包不修改或重跑它们。

Core 沿 source-only tree 56233fd2302f09c82da7ea53c86855517c73748b 原字节：Q16_DISTANCE_GATE12X128.core.json 为 22,277 bytes / SHA256 66a7f83192865b82df680ba29b99af0e3f1356e008eb1ab938cda8ca279a7291。其去最后 LF 的 canonical 文本为 22,276 bytes / SHA256 064d00e820a4826b6c948a63d5c2ada9569b315e0e606169767ec6a4675c0772。正常 whole-program admission 尚未执行；本地/元数据结构检查不是服务证明。

WORKLOAD_RAW140_V1.json 是 3,666,920 bytes / SHA256 df1e12c52fb9287a8a5b139963cbab8cf9bc0eccf46cdb2840f9f26981359f06。GATE_BODY_U64_BIASED_LE_V1.bin 是 12,384 bytes / SHA256 f674861d0106689abe14ed0387e93a11f4e525f75e9e1cc5b9bd0a12dc097bcf。

## 2. 原数据与固定顺序

140 case 的顺序严格为 teacher12、原 protect32、先前 parent_new32、已曝光 retention64。前 76 个 raw F32 均取 AFFINE_INPUT_V1.json 的原 capsule；不能把旧 Q16 除以 65536 倒造浮点。后 64 个 raw F32 取已发表 GATE_REPLAY_CAPSULE_V1.json 的 parent_hidden_base64。每行 128 words / 512 bytes，全部逐行 SHA 和原定位绑定在 BYTE_BINDING_V1.json。

原 7,776-byte CELL_FIELD_BODY_V1.bin 的前 6,144 bytes 是 12×128 个 signed-i32 Q16 中心，接着 96 bytes 是原 u64 半径，末 1,536 bytes 是候选 head 行。本包只把中心逐项加 2^24 并写成 u64 little-endian；半径原 96 bytes 逐字节复制；候选尾段仅核原 SHA，不参与 gate 执行。新 body 的 12,288-byte 中心段后紧接原半径。中心、半径、顺序和候选身份均未改变。

期望 route 直接来自此前封存的 140 条记录，12 条为 1、128 条为 0。本次函数没有计算期望；它只核查旧 76 行记录、后 64 raw words、中心和半径的来源一致。后 64 点也已被先前实验观测，不能再称 fresh holdout 或据此作统计泛化结论。V1 source-only 文件中的 8 个手算 fixture 是未执行建议；本协议选择固定真实 140 点，未追加这些 fixture。

## 3. 正常支持与准入边界

使用已经 issued 的默认 compiler/target/backend/lowering/validation profiles 及 hepta.hia.agent.workload.v2 borrowed-byte 路径。foreign_buffer_exports 仅有 q16_distance_gate12x128，max_buffer_bytes=12384。每个 case 提供两个独立 readbuf snapshot：query 512 bytes 和 body 12384 bytes；参数类型 readbuf×2，返回 u32，共 4 个物理 ABI words。原 scalar-independent checker 不支持这里的循环、借入 buffers、分配及 checked-shift 组合，保持 unsupported。

Core 的 4 函数 / 21 blocks / 135 source operations 沿用原数学说明。全 body 1548 word 范围检查及全 query 128 word 量化都在距离早停之前。scratch 为 1024 bytes。合法 signed Q16 在 ±2^24，偏置坐标在 [0,2^25]；差平方 ≤2^50，完整距离和 ≤2^57。固定球顺序 0..11，坐标顺序 0..127；部分和严格大于半径即拒该球，完整球 ≤ 半径才命中。最大值是非严格的 ≤2^57，不能写成 <2^57。

原 RULES_V1.json 规定非法 query 使用 parent route0 并记录诊断。Core 返回 2 是 invalid-query 诊断值，不能作为 candidate route1；外层映射为 route0 + invalid-query。Core 3/4 分别是非法 body / 分配失败，必须拒绝本次调用，不能冒充正常 route0。该 u32 ABI 只报告诊断类别，不返回 first-invalid-word 索引；若将来要完整复现原逐词失败记录，还需单独绑定该诊断来源。本次 140 个已绑定输入均由先前记录确认为合法，验收只接受 0/1，不能声称非法路径已经实际覆盖。

core_admission 由原 whole-program verifier 执行；encoding_check 会重新 emit/link 一次，须保存两份 build 及全部费用。相同 ELF 在 baseline/candidate 两角色只是有限可达性/正确性检查，不构成独立全输入机器证明或优化净收益。没有 adopt，也没有模型 head/body/full decoder 验证。

## 4. 运输路径是当前明确未闭合项

当前正常 artifact profile 已通过一次原身份只读任务确认：
- schema=hepta.hia.agent.artifact-profile.v1；
- inline_utf8_characters=65536；
- max_path_bytes=8388608；
- path_authority=administrator configured roots only；
- path_root_count=1；
- path_roots_sha256=a070fca02db275ed770a95fe2a9d86da89a5d0b0a77d0dd562c7bdedbbcf092e；
- symlink_capture=false。

profile 只给根摘要，没有给实际路径。原 V1 四项注册用 inline utf8，V2 复用这些 artifact，不能由它们推得 capture 根。normal effective_config 契约明确不公开 private paths；不能把其 capability 开关或代码默认目录当实际 capture 授权。此次只读 job x230/1a2cfb5ef0b-17916-3c7 已 succeeded/exit0，stdout 1306 bytes、stderr0、完整持久、无截断；完整本任务回执保留。

3,666,920-byte workload 超过 inline 上限，但小于合法 path 8 MiB 上限。必须先从正常授权配置/既有路径回执获得真实允许的 host/path，并将它填入独立最终实参冻结，不能猜目录、遍历私有配置、放宽 profile 或把 JSON 分成多个 context 改变实验。root 未取得路径时，本包不能派发。

既有 h_binary_upload 提供合法分块运输能力：同一 upload_id、expected_version=absent，13 个 262144-byte chunk 加最后 259048 bytes，共 14 chunks，然后一次 commit，完整 size/SHA 校验后才发布目的文件。这个方案未执行，host/path 仍为 null。运输不确定时只按原 upload_id/offset 恢复；没有证据不得换 ID 再写。正常 file_info/返回版本与完整 SHA 应在注册前核对。再用 hia_artifact source.kind=path、expected_sha256 和 max_bytes=3666920 捕获；不得传占位符。

## 5. 独立预算与唯一链

本次拟定预算为 context 总 wall 600000 ms、合计 native wall 30000 ms、memory 268435456 bytes、max_candidates=1、max_model_tokens=0。它是新的 140-point gate 实验事前预算，尚待 Root 准入；不是给旧 V1/V2 加时。正常 target 声明的范围允许这些值，但资源上限不是执行成功保证。

共 2 项新 artifact 注册（Core、workload），复用已 issued 且内容固定的 objective 与 cost-policy。之后唯一 context→candidate→verify_core→emit→verify_encoding→evaluate，共 8 个 mutation requests。所有 Core/workload/字节检查、请求模板和预期、上传和 artifact 注册都须先于 context 创建完成。context 创建后仅连续必要链路及原身份有界观察，不能等待新人工推导或插入无关收取。

warmup_iterations=0，repetitions=1。完成时是 2 reference batches×140=280 顶层 VM 调用，加 2 native batches×140=280 顶层 native 调用；合计 560。每个合法顶层调用量化 128 个 query words，四角色共 71680 次原 quantizer 调用，内部 magnitude helper 另有对应调用。这些是计划数，实际返回前不写成 observed。

每调用 source 展开上界为 30651+9N+22P≤64551 ops 和 3871+2N+2P≤6967 terminators，N≤12、P≤1536。它不等于 VM 解释器全部 Python 指令或机器指令，也不代替 wall/CPU。每 case 外部字节 12896，140 case 合计 1805440 bytes，小于当前 workload 32 MiB；这按每个 case 的独立 snapshot 计，不能声称 body 只传一次。每buffer 12384B 小于 1MiB；Core scratch1024B 小于16MiB参考heap。原10,000,000 VM步骤限制按其已读 reference contract保留，不能靠手工上界假装 verifier/runner已通过。

任何 unsupported/refuted/expired/failed 立即保留原响应并停。accepted/unknown 只观察同 host/job/request identity；不得换 key、重建 context、改词、改 claim/profile、改 budget 自动重试。未确认终态不能填 0 CPU 或宣称未执行。

## 6. 严格有限验收与成本

最终必须同时具有以下证据，才可写 finite_gate140_passed：
1. 原 installation/catalog/profile 与请求 freeze 相符；新 raw/canonical Core、workload、context、candidate、object、ELF、build/proof/evaluation 全链相符。
2. 140 条 observations 按原顺序，每条 function、完整 arguments 和两 readbuf 原 SHA/length 均相符；四角色均 returned，values 唯一且等于已封存 route。没有 trap、mismatch、预算截断或缺角色。
3. VM 原账本显示原 canonical Core；成功返回的所有内部 owner/loan 清理完整，external roots 与内部 Core heap 分开。不能把借入参数记成内部可释放 owner。
4. 两 native normal batch planned/completed 均140，warmup0/repetition1，原子进程 termination_confirmed、returncode0，完整输出和原 buffers 的 SHA/length 都在；不能只看 aggregate outcome。
5. planned_workload_complete/report_complete/termination_confirmed 均 true，same ELF 的 outcome=unchanged，adopted=false，非独立 refinement/非net-benefit声明保留false。

保留所有原请求、accepted/job refs、terminal/status/read、context/diagnostics、两build/object/ELF、验证报告、完整measurements及成本。公开 full_cost_ledger 只能投影本实验确切 context/request identities，并绑定全ledger SHA/计数；其原件可能含其他实验历史，绝不可直接写入PUBLIC仓库。全原件继续由已授权私有store/原HIA artifact保全。

收取事前上限32MiB、1024页、每页32768bytes；原测量包含arguments及多份结果，不能用8MiB输入上限冒充全部output上界。若到收取上限，保留剩余artifact/cursor，retained_complete=false，停止而不重跑。服务/VM/native/build/client读取费用各自列明；不可观测CPU/RSS保留null。native call latency含FFI，snapshot reset/hash在子进程wall内，不能据此宣称真实模型或端到端加速。

纯字节准备原 receipt 的 elapsed_wall_ms=865 在最终workload SHA前截止；完整functions工具观察为约4.2s，非精确wholeprocess计时。whole CPU/RSS均null；追加hash/readback/publication成本不伪装进865ms。原receipt不修改，单独 TIMING_SCOPE_ADDENDUM_V1.json说明。

## 7. 当前交付与下一最小动作

完整 raw workload 已独立Git读回等于原3,666,920bytes和SHA。body与byte preparer、逐行binding、来源身份、原profile读取证据和本协议同包保全。此时唯一已执行的是一次byte preparation及本次profile只读任务；新HIA artifact/context/verify/emit/evaluate/VM/native均0。

下一最小动作是正常确认capture根及目的路径，再由Root审查最终路径实参、Core/ABI静态意见、预算和唯一驱动。后续正常服务若拒绝，以原拒绝为事实，不通过改变权限/白名单或替换科学对象推进。
