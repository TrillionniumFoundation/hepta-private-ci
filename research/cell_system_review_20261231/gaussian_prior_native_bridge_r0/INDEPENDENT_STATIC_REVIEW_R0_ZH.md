# Gaussian prior native bridge R0：独立限定静态审阅

## 结论

胶囊 c20b5a88bed86ae92c30dcbb6f08ec7ea9f20845 的独立 ABI、返回码、请求绑定和新增 feature 路径未见必须先改的源码缺陷。可继续准备独立资格封套；这不是编译、链接、数值或 owner 采用通过。

执行范围有一项必须明确的缺口：当前六个正向 native 调用仅改变 opaque model tag 和 generation，**没有改变 prior 权重**。它们足以检查绑定和确定性 replay，不能证明真实 reweight 被该测试覆盖。要取得实际先验迁移的数值资格，应另冻结合法的非共同缩放权重变化及独立完整输出参考；也可以保持现有九次调用的严格绑定限定，不扩大结果结论。

未来与 ACT 的组合还存在确定的注册测试合并工作：两候选各自的 combined 测试均期待三个 owned modules，直接合并成四模块会失败。必须按真实父像重基，保留双方路径并显式核四模块闭包。

本审阅 0 候选导入、0 编译器/Rust/HIA/VM/native、0 模型/随机数据、0 候选修改、0 ref 更新。

## 固定来源与阅读范围

19 个候选路径唯一，共 601510 B；每个完整 content 与 bytes/SHA256/Git blob 核对一致。父像为 9629782fc3ce9789cb99f8b22e3b6716d94f2b26。完整输入身份另附 REVIEW_INPUT_IDENTITIES_R0.json。

实际阅读了完整非 Core 增量、三个新增 Rust 文件、五项 prior 注册测试、typed prerequisite 中完整 request/reply codec、完整 cargo_owned_build.rs、原 borrowed.rs 与 BUILD fixture 列表。共享 build/consumer/platform/object 文件以完整增量及相关链接路径为范围，没有把机械源身份核对称作逐行重审所有未改工程。

Core 固定 62809 B，SHA256 6f6b4d84bd01bfda69a81ae510f16760b555b2dd39d61cce921502df711053c4，Git 44e83c6b1d1ce78e4edf05e9810537a7901f6cf3。本次补读完整 f0/gm_unpack，检查包装、复制及正常返回时的 loan/owner 收尾；没有重新证明其 27 个数值函数。

依赖 typed-prior 胶囊 7c2377333f478e62be3000c8146fd11a68a85abc 和 source-pair 胶囊 c314a0e515e33a55421e07892d43f50fa964436f。后者是该候选记录的原 R0，不能自动等同后来 source-pair R1 或格式后生产字节。正式门须锁定实际依赖和父像。

## ABI、返回与证据

Core 精确 source/output/work 为 21072/17648/0 B。输入 64 B 头后为 old model 1712 B、new model 1712 B、frame 17584 B；偏移 64/1776/3488 与总长一致。长度或头拒绝发生在输出写入前。utility 沿原生产 1 MiB 共同 extent 和三借用入口，未新增 unsafe alias。work 使用真实零长度 slice。

内部 10/11/12 分别映射为 0xffffffff/0xfffffffd/0xfffffffc；Rust 保留 Structure/Numeric/Compatibility。未知状态保留原 NativeAbiError；短成功不按完整输出接收。任何非成功且 after != before 均拒绝，同时 attempt 仍保留 raw_status 与全 before/after，不覆盖原观测。

正常返回的 attempt 保存精确 request、17648 B 输出前后、source/archive 身份、purpose、elapsed_nanos。该计时仅覆盖方法的分配、调用、解码与保留，不是 CPU/RSS/provider/计费测量。文档明确 allocation/trap 可使 attempt 无正常返回，不能据此自动重试。

typed 请求私有字节绑定两 model、原 frame、完整 input digest、generation、cursor 和 observed clock。节点/互补数组相同、target generation 前进、模型变化不得沿用相同 opaque tag。回复要求完整 envelope/frame，并验证请求身份、目标 tag、generation、cursor、clock 和原应保留字段。numeric sequence 与 owner checkpoint/journal clock 不混淆。此层是内容绑定，不产生 producer/owner authority；shape decoder 不是完整数值 oracle。

## 实际测试范围

第一项对 seed/t1/t64 三个原 frame 各做 fresh/replay，共 6 次。capture 仅执行 candidate[32] ^= 0x80；[1184,1712) prior arrays 完全不变。因此这些正向调用是 tag/generation 重新绑定，不能用测试名称将它们解释成非平凡 prior 权重迁移。测试注释已明确独立数值 oracle 另行资格，应保留该限定。

第二项为非有限 model、异常 mass sum、prior_sum 不兼容三种真实 Core 拒绝，要求原完整输出不变。合计 9 次应用 native 调用。另两项 interpret_return 是显式注入 status/shape，0 native。原 BUILD 已声明 model/seed/t1/t64 四 fixture；没有漏掉新增 fixture 文件。五项 prior 注册加原四项 Gaussian 注册只验证 source route/feature/lock，不算数值证据。

## feature 与正式链接

新 gaussian-prior-migration-native 独立 opt-in；default 和普通 hia-native 不自动带入。consumer route 检查精确 feature、helper cfg 和 module，交叉 legacy link 名拒绝。Python 构建与 Rust receipt 均绑定完整 Core SHA。

owned 路径保留 Linux/x86_64/GNU/little-endian/64-bit、完整 lock/build report、B1/B2/B3 image、对象/archive/link receipt 与 helper 源身份。原 ELF 七节和 calloc/free 限定仍在，不把研究 ET_DYN 当正式 B3/static。完整 source 身份不由 opaque model 标签替代。

本独立候选相对固定父像为 193→194 modules，另两个辅助角色。若 ACT 同时加入且无其他 role 变化，则应为 195+2；实际门应逐条锁定最终 role/lock，不能沿用 standalone 计数或“至少”阈值。

## ACT 并行合并边界

与 ACT canonical 23 源共 14 路径：两个 Cargo.toml；utility build.rs/lib.rs；Neuron lib.rs；hia/cargo_owned_object.rs、platform_manifest.py、toolchain.json、owned_allocator_backend.py、cargo_owned_build.rs、build.py、consumer_manifest.py、tests/test_gaussian_forecast_registration.py、joint_module_roles.json。

ACT canonical 是 095b02d7e6dd90dce74ed092c0882b721d0efab8。错误 24-row/23-unique draft 不参与比较。

两新注册测试都从 owned.MODULES 构造 all_rows，却分别期待各自的 3 个 additional_native_features。四模块组合时必须保留 dedicated scope 并新增/更新四模块联合覆盖；不可字典覆盖重复 path、覆盖单方 MODULES 或丢失原 lock/feature 条目。

双方独立 allocator_profile、exact source SHA、entry profiles、selected-command、Cargo feature、helper whitelist、BUILD 与 Neuron exports 应按完整父像三方合并。Gaussian 专用两模块 rows 与完整 owner 集合是不同范围，不应混淆。

## 后续验收

静态范围内可继续准备独立 bridge 门。正式资格前锁定实际父像、依赖、格式后源与精确模块/feature 清单。真实 prior 变化的完整数值证据需与当前九次绑定测试分开计数。组合 ACT 前完成 14 共享路径和四模块注册覆盖。

本报告不派发 CI，不修改 one-edit 数值合同，不扩张局部误差界，不声称历史重权与 fresh replay 同字节，也不授予 owner 采用能力。
