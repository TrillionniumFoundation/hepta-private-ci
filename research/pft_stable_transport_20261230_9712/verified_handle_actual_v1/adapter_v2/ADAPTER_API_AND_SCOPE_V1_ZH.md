# 已验证记录账本：原封存实例 adapter API 与范围 V1

## 交付状态

这是已批准设计的新增适配层。旧四个 ledger 数学模块、原 qualified wrapper、两版旧资格封装与 cleanup helper 保持原字节。新增源码仅做静态阅读与 AST 解析；8 组新增资格与实际实例均尚未执行。本包的 prepared_not_executed 是不可变来源快照，不声称旧 wrapper 的 12 项资格未完成：旧资格的实际完成证据单独绑定其原 CONTROLS / operator。

恢复的四份私有 JSON 仅完成原字节复制、长度与 SHA 核对。新源准备没有解析这四份私有 JSON、没有 import/调用 Arena、没有 NPZ、模型、优化器、binary codec 或实际网络调用。恢复回执逐项列出来源成员。该实例的公开尺寸、历史结果和源码已可见；不作数据盲审声明。

## 模块职责与正常 CLI

handle_actual_common.py 提供上限为 8 MiB 的 cap+1 读取、严格外层 JSON 解析、精确文件身份、逐键 before/after 扫描、预挂调用记录和独占写入。它的外层 JSON 拒绝重复 object keys，不改变旧 Arena JSON API 的解析语义。

handle_actual_contract.py 固定 11 个历史角色身份、3 个旧资格身份、Context 摘要和不变容量。handle_actual_bindings.py 验证实际 profile、历史 wire public/seal/operator/freeze、原 coefficient-instance public、原 package manifest、旧 wrapper 16 源与 12/12 资格来源。历史归档 SHA 是恢复来源；实际运行不重新打开 90 成员归档。

handle_actual_documents.py 只检查已经通过字节身份门的四份 JSON 的 schema、完整字段、固定计划、Context、raw batch commitment、canonical bytes 和全值相等；不构造 Fraction 或恢复 ledger State。接着 handle_actual_runtime.py 才按固定相对路径 import 原 qualified wrapper，核 module.__file__ 和全部冻结路径，用原 binding_for_context_digest 和原 ArenaLimits 建立公开 API 调用器。

handle_actual_operations.py 只调用 Arena.open、admit_message_json、admit_state_json、apply、export_state_json、usage、close。它不访问 handle 的 owner、slot、registry 或其他内部 record。返回句柄的 is 比较仅用于明确的同父 duplicate 契约。真实变化必须从可见 trace 观察到一次原 assemble，重复必须返回原父句柄且无 legacy 调用。

handle_actual_engine.py 实施 metadata-first 门与 finally 前后身份检查。run_handle_actual.py 是正常 CLI，独占创建输出目录；不修改 export 上限为 2 的旧 handle_cli。新增 CLI 的固定任务明确需要 10 次公开 export，容量不变。

run_handle_actual_operator.py 使用 handle_actual_process.py，后者以已核 SHA 的原 cleanup bytes 在独立 namespace 加载 helper。科学 child 不创建其他进程。qualify_handle_actual_adapter.py 仅启动一次新增 qualifier child，其两次小 CLI 使用相同有界 launcher。prepare_handle_actual_freeze.py 只在新资格通过且 root review 已绑定后合成 actual freeze，不读私有输入。

## 验证边界与失效行为

适用条件仍是 trusted serial same-process：正常 Python 调用、不可变记录不受外部强行改内存、没有并发重入。该 wrapper 不是安全沙箱，不增加认证或对恶意同进程代码的保护。所有源码/输入由明确 byte identity 绑定；前后哈希不声称排除对抗性瞬时替换。

Source-review manifest 不能用于实际 CLI。实际 freeze 必须同一源、一次新增 8 组资格结果、其 operator 和 root 审阅记录。CLI 没有 synthetic bypass 开关；测试通过显式 Python mock 验证新增编排，并另起两个真实 CLI 验证错误入口。

失败不抹去已完成调用，不伪造 completed。API trace 在进入前附着到 caller-owned result，finally 记录完整外层 CPU/wall；关闭失败与原失败分别保留。逐键末次哈希错误全部收集。若强杀早于内存记录写出，partial 科学工作可未知；完整外层终态与已观察成本仍由 operator 保存，不自动重试。

## 输入与公开输出

真实 input profile 有 14 个角色：4 私有 JSON、7 历史公共 metadata、3 原 wrapper 资格记录。它保留十项 Context 身份、parent/basis/gauge 来源、行 4..767、域 [0,1]、storage/u 语义及原预算。canonical Context SHA 与带换行文件 SHA 分开；不重新解码 C/D 或权重。

实际公共结果报告 13 个命名比较、完整 API attempt/completed、成本、来源前后身份、别名计数和 retained-record usage；完整 API trace 在 HANDLE_AUDIT.private.json。原/新消息、State、包络及恢复输入只进 private Library 包，不进公开 Git。5 个消息比较的观察方法明确是 state_projection；binary encode/decode 为 0。

历史原 apply CPU 10.461276729 秒仅作单次历史参考。新资格的 mock 成本不是实际性能；新实际运行也不宣称物理分布式网络、全模型训练或多次稳健速度优势。

