# saved8 实际到 HIA ndu_gate：原字、ABI 与正常调用接合

状态：SOURCE_ONLY。新 exporter 未导入、未运行；本包没有发 HIA、native、模型或 provider 请求。原 saved8 完整实际为 121167 B / `80a29c4081e3c5c173f3a37154b0d394ce8a49bb9998c5a89db41e6f1a96cf2f`，根独立 join 为 3502 B / `5e4df331d7de4d2e99931051d6d0245647d47a7b435fa8b37523e0135f49849b`。二者是后继必需原件，不修改已执行的四个数值模块。

## 1. 消费范围和两份 workload

原 operation `ndu-nonlinear-fee-gate-saved8-282018-r388-v1` 实际为 8 入、8 回、24 pack、4 true、4 false、零舍入损失，没有重求 F/H/平方根/模型。后继只读 exporter 绑定 RESULT、根 join、RUN_FREEZE、SAVED_FIXED8_INPUT 完整原字，接合 source、input-before/use/after、interpreter、案例顺序、binding/projection 及未建立桥接的 false 标志。不调用旧 adapter、mapper 或 qualifier。

哈希或 `status=PASS` 不能替代终态、完整双流和独立审阅。根 join 的可信来源是已独立完成的保存数据检查；不是本 exporter 重证了旧执行。调用者入口前保留四个原始输入，失败时保留 caller-owned journal。

原 owner 并未逐件固定完整标准库闭包；本 exporter 也以正常 Python/stdlib 执行正确性为前件。source/interpreter 的原字相等不升级为整执行环境已经形式验证。

原 `workload_utf8` 为 916 B / `f8f5fab3d1d5fe96e1041a50587000e22db4323fb4046cbedaed8bd505e652ba`，只有 schema/cases，没有 warmup_iterations/repetitions。不能据此宣称 native 次数，也不能把旧 512 项的字段借来。

本后继完整保留这 916 字节，另以 Python 精确整数 JSON 创建 `NORMAL_WORKLOAD.explicit_counts.json`，仅增加 `warmup_iterations=0`、`repetitions=1`。新旧原字、pin 和字段差异分别保留；新文件不能冒用旧 SHA。禁止经 JavaScript Number、binary64 或其他浮点中介写回。

|顺序|candidate_lower|baseline_upper|extra_fee_upper|期待 bool|
|---|---:|---:|---:|---|
|N01|135107988821114880|0|0|true|
|N02|0|0|0|false|
|N03|40459828920048544|0|0|true|
|N04|801702359132512359|0|0|true|
|N05|40459828920048544|0|0|true|
|N06|40459828920048544|0|288230376151711744|false|
|N07|0|0|4611686018427387904|false|
|N08|0|0|0|false|

这是八项声明模型记录的离散接口，不是新数据、参数搜索或真实生成收益。第二个零是相对 gain 基准，不是旧策略绝对 NDU 值。

## 2. u64 gate 与原 F/H 的连接

原 Core 先算 above=(L>U)，gap=(L-U) mod 2^64，fee_covered=(gap>E)，返回二者布尔与。L<=U 时直接由 above 保证 false；L>U 时差值在 [1,2^64-1]，wrap 不改变它，因此返回 true 当且仅当数学整数 L>U+E。无需 U+E 可装入 u64，因为 Core 不执行该加法。参考比较必须使用无界整数，不能使用 wrap 加法。

原 mapper 接合 L=floor(S*G_root)、U=0、E=ceil(S*E_upper)，S=2^61。一般两项舍入损失属于 [0,2)，所以 true 保证 G_root-E_upper>0，false 允许 false negative。本轮损失恰为零。

无 setup 的五例使用输出效用单位；N05–N07 在共同 H 前比较。必须同一实际共同 C、r、同 H 及连接两根的域，才能抵消两个 RHS 的 C 和 delta*r；相同区间不等于同一实现值。若 0<m<=H'<=M，正差 d 的 post-H 下界 d/M，负差下界 d/m，不能一律除 M。本门不计算 H，也不建立这些前件。

原 encoder、共享参数更新、真实生成 law、物理计费、80 步 float 逆和 FP/score 桥仍未准入。native true 不会将 false 标志升级为 true，不表示部署授权或全局 NN 最优。

## 3. 保存的 ABI 和证明范围

只使用 r386_hia_native_actual_root_v1 原件。source 457 B /01930e6a…，Core 914 B /38e4826d…，object 1088 B /f0b730c3…，shared ELF 13712 B /fc437d14…；完整 pin 见 HIA_HISTORY_AND_PLAN.json。

原 build 为 Linux x86_64、little-endian、LP64、ELF64 ET_DYN、SysV AMD64 scalar C ABI。唯一导出 ndu_gate，三个参数依序 u64，返回一个 bool，无 foreign-buffer export，frame 144 B，动态导入含 abort。本包不增加指针/长度/borrowed buffer，不增设 ctypes 调用器，也不猜 Boolean FFI 布局。

旧正常 helper 对 512 项两臂实际做了 1024 native 和 1024 VM 观察。五份 SMT query 的范围是指定单个 unsigned scalar acyclic Core/object/final ELF 的模型化 return/abort、内存、SysV 保存状态和终止。Python checker、Core/x86/ELF 模型、Z3、实际 caller、live stack、loader、libc 和硬件仍是信任/运行前件；不是完整 HIA 语言、OS、侧信道或全模型安全证明。

## 4. 新正常 context 和调用顺序

旧 context ctx-9d5c67862b4d46d7a0dbbc7ff17378fa 固定旧 512 workload。hia_evaluate 没有 workload override；build/verify 也绑定 context。不得修改旧 context/request/manifest/receipt/cache，不能手工更换旧 receipt 的 context。

以下仅是未派发计划：

1. 接受 saved8 实际和根 join，导出两份 workload。
2. 正常 hia_artifact 保留新 explicit-count workload，完整读回核新 pin。
3. 新 key 创建新 context，绑定新 workload、合法 compiler/target、objective/cost policy、预算。所有 profile/catalog 仍须正常准入；历史 pin 不是当前可用性的保证。
4. 导入完全相同的 source/Core，正常 core admission；new candidate/ref 仅取真实返回。
5. 正常 canonical emit shared 并取得新 context 的 encoding/refinement 回执。若服务合法复用同 native 字节，也须经过正常绑定，不自行构造能力。新 ELF pin 若不同，保留差异并停止“同一旧 ELF”断言，重新审阅。
6. 同一准入 gate 作为 baseline 和 candidate，运行八项 explicit-count workload。计划两臂 16 native 返回、16 VM 对照，实际数量和前缀由新回执确认。这不是旧 512 格重跑或速度改善对照。

拟定 key 前缀 ndu-saved8-fee-gate-282018-r388-v1 只属于本未派发计划。accepted/unknown 沿原 identity 观察，不换 key 重派。tool arguments 的 artifact/context/receipt ID 只能取真实返回；本包的 await-slot 是描述字段，不是可直接发工具的假 ID。

Root 已另报告 fresh manifest 的 catalog/profile pin 与原件相同，target 支持 SysV x86_64 Linux。两项其他读取被正常服务映射到旧 unknown job，Root 保留 unknown、不绕过或新 key 重试；本包不将这两项当已成功 fresh 读取。保存的同 digest 原资料只是静态来源。

## 5. 原件、资源、失败与费用

exporter RESULT 上限 2 MiB，另三输入各 64 KiB，原/新 workload 各 64 KiB，返回 handoff 上限 512 KiB。JSON 拒绝浮点/非有限数/重复 key，解析后另有树、字符串和整数门；不是解析前零分配证明。任何拒绝保留 observed pin、current case、先前输出、首错；调用者保全原始 bytes 和有限资源监督。源码目前无新 physical owner 或运行记录。

计划沿正常 HIA 预算入口，可用候选数 1、memory 268435456、model tokens 0、native wall 600000 ms、total wall 900000 ms。它们是上限，不是完成保证，不能越过当前更紧的准入。固定 0 warmup/1 repetition 不扩大菜单。

compiler/verification/evaluation 资源必须分别记录。旧成本资料明确 external/full-search cost incomplete，不能视为 E_upper 已包含此次 selector/验证开销。验证墙钟不会自动换成 NDU 费用，本算术接合不产生净优化收益或部署许可。成功、失败和慢结果均保留。

原 cost-policy 的 expected_invocations 字符串 0 原样保留；不以它替代实际 native 次数，也不从它推出零费用。objective 仍 require_net_benefit=false，不能把这一资格调用宣称为净收益优化。

后置需要完整接合新 context/workload/build/native pins，两臂 16 返回逐项等于保存期待，无遗漏/额外 repetitions，保留双流、终态、费用及失败前缀。成立后可报告“saved8 的八个整数输入通过正常 native gate 得到预声明 Boolean”；不能升级成真实生成收益或整个 NDU 控制器闭合。
