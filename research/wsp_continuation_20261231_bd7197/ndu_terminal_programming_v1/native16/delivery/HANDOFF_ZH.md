# NDU 固定端点比较：可调用的 16 例原生接线

完整活动源码为 CI tree a16ebbab5314fece58324c6a4e4cb77b977f913f，30 个原件合计 1,600,025 B；SOURCE_FREEZE SHA256 057727cd47dcddd36167cd9eef1e926c55ec2515687c380a939cc8e9519c9ad3，28 个绑定。所有 30 件已从 Git 逐字读回。此运输附件不改变原冻结。

## Root 的精确顺序

1. 全读 source_stage.py；SOURCE_STAGE_REQUEST.json 是完整 H process_start 参数对象，含固定压缩 stdin，新的 source-stage-v1 key。只做 30 文件字节物化和 10 个 AST parse；85 秒内部 / H 90 秒，CPU 12/14 秒、AS 256 MiB。尚未派发。SOURCE_STAGE_STDIN.json 是同一 stdin 的独立原字。禁止将失败前缀覆盖或自动重试。
2. Root 根据完整 Core 原字和 9 个旧 helper 对象给 DERIVED_CORE_REVIEW.json；按 CONFIG_TEMPLATES.bound.json 的 generation_binding 写 GENERATION_BINDING.json。已固定 source freeze、Core 与实际 V8 STATIC_BUILD_RESULT，只有 Root 的真实审查 descriptor 待填。这里不伪造 H generation 回执，也不再运行 author。
3. REQUEST_TEMPLATES.bound.json 的 metadata 参数已填本次 freeze；仅 GENERATION_BINDING 的实际 SHA 待填。沿已有 copied Python 3.12.3 / 固定 329f 编译闭包执行一次 metadata，H 50 秒。完整 metadata、外层原件和结束状态必须分别保存。
4. Root 全源审查后填写 INDEPENDENT_SOURCE_REVIEW.json、真实 METADATA_EXTERNAL.json、RUN_CONFIG.json 和 ROOT_ADMISSION.json，再用同文件的 qualification 请求。模板 review/admission 仍为 false，不能直接充当许可。元数据与科学权限分开。

源根固定为 /home/qian-qi/HeptaRuntimeTasks/wsp-ndu-terminal-gap-bd719729-v1；运行根为同级 wsp-ndu-terminal-gap-bd719729-v1.qualification_once。正式入口是 source/run_supervisor.py --phase qualification，不从私有 runner 绕过 SDK。没有 hia_adopt 或参数 owner 调用。

## 计数与资源

16 输入 = 13 个独立手写成功预期 + 3 个格式拒绝。使用标准 Session.evaluate 同 artifact 的 baseline/candidate 两角色：2 compile、32 VM、32 native；四份 runner 完整返回和八份 streams。64 个 native raw backing 共 134,910 B，由各参数 ABI 逐项计算。64 个完整输出 hash 比较，64 个输入 hash 比较，64 个 VM/native buffer parity 项。未定义失败 scratch 不当作 oracle；当前 16 例没有触发 overflow status 3。

保留原固定21控制的 SDK 240,000 ms、单 native invoke 10,000 ms、VM fuel 10,000,000、工作240秒/owner244秒/H245秒，一 CPU、物理cgroup1GiB、worker CPU200/241秒与AS4GiB。原 raw stable_read 仅观察既有返回，不增加目标读取/调用。entry attempt 在任何形状验证前登记；reference 用原 planned，native 用已保存 baseline VM 的官方 prepared；candidate VM 的 value/trap/resources 同时核。失败/UNKNOWN 完整保留，自动重放为 false。

## 已完成和未完成

Root 原12项测试未重跑。新28项数学测试实际通过，另保留先前 v1 名称遮蔽导致的失败；实际 source-author 在 V8 构造一次，生成 746,320 B Core、10函数、9 helper 原对象相同。Node generation driver 未执行。HIA compile/VM/native 当前均为0，原生16待 Root 唯一派发。

新原生任务只验证给定有理均值差、两个方差与 beta/Delta 的精确 NDU 端点比较。固定金融 law、完整 joint moment 缓存和实际可控 payoff 的绑定不因原生通过而自动成立。
