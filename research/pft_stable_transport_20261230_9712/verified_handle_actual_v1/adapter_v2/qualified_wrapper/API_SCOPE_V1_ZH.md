# 已验证记录账本 wrapper：最小实现范围 V1

## 状态与依赖

这是供独立静态审阅的源码草稿。尚未 import/运行新 wrapper、资格测试或实际数据。现阶段完成的是实现和拟定协议，不能把预期控制结果写成已通过。

原 affine_exact.py、ledger_model.py、envelope_ledger.py、ledger_codec.py 在 legacy/ 保留原字节；入口 loader 先核对固定 SHA，再按原模块名称加载。已预加载的同名模块若来自别的路径会拒绝。本实现面向新的独立 Python 进程，不声称可无条件混入任意现有解释器。

本实现依赖已经审阅的条件定理：同一完整 Context、可信串行同进程 Python、注册对象不被外部强行改写。不能使用 monkeypatch、object.__setattr__ 修改已注册值、Fraction 私有字段写入、ctypes 或外部可变容器引用破坏不变量。这里的句柄边界不构成安全沙箱、远程认证或对敌对插件的隔离。

## API

- Arena.open(context_bytes, binding=..., limits=..., trace=...) 完整读取 Context，检查 Context 规范字节摘要、旧四核来源摘要、新三文件 wrapper 来源摘要，以及实际 ArenaLimits 摘要。
- admit_message_json(bytes) 调用原完整 restore_message；Addition 按完整 canonical addition_payload bytes intern；Removal 按同 Context 内完整 tag 值 intern。
- admit_state_json(bytes) 调用原完整 restore_state，逐项 intern 全部保留 Addition，规范化为共享的已验证值引用，并把整个注册变更作为一个事务。
- empty_state() 经原 empty 路径建立空记录一次；重复请求返回同一空句柄。
- apply(state_handle, message_handle) 只接受同 Arena 的 exact typed 已注册句柄；命中真正重复时返回原父句柄。
- export_state_json(handle) 使用原 checked_state_bytes 显式完整编码，计入实际编码/字节成本。
- usage() 返回新的数量/字节统计字典；不暴露内部状态值。
- close() 通过关闭哨兵使全部旧句柄失效，释放 Arena 所持的记录根。

首版仅提供 JSON admission；没有公开 raw object 注册捷径、unchecked flag、binary packet admission、fast join、跨进程句柄或 State 内容 intern。旧 JSON/binary codec 均不修改。JSON 解析沿用普通 json.loads 后的原严格字段/规范数值 gate，不宣称重复 object key 拒绝或线上的认证。

binding_for_context_digest(context_sha256, arena_limits_dict) 只是生成来源绑定。其摘要不替代完整 Context 的严格解析与相等检查，也不证明消息发送方诚实。旧 Context source_version 不被改写；新来源与独立 Arena 容量在 wrapper binding 中另绑。

## 不变量与转移

句柄由私有发行函数建立，包含 Arena owner marker 和不复用的 slot。检查必须同时满足 exact class、owner is 同一个对象、slot 为 exact int 且在界内，以及 registry[slot].handle is 输入句柄；bool slot、原始 State、伪造/复制未登记句柄、跨 Arena 和关闭后句柄均拒绝。

保留 Addition 在每个 State 内按 tag 唯一排序，tombstones 永久保留。每列 visible 始终是零线与所有未撤销批次包络的原 canonical 上包络。同 tag 不同完整 payload 可以在 Arena 的独立分支存在；冲突只发生在同一 State 已保留该 tag 时。payload 身份包含 origin、raw_sha256 和全部规范段，不以 hash 相等代替完整 bytes 相等。

真正重复 Addition/Removal 只查询保留索引并返回父句柄，不调用原 assemble、Fraction 运算或完整 State 序列化。不同内容的已撤销 tag 仍冲突。tombstone-first 后的首次 Addition 必须加入保留历史；首次未知 tag Removal 也必须产生新 tombstone。真正变化调用原 assemble，继续执行原历史/并集/段数/位长/编码大小 gate，保留撤销后的隐藏线恢复能力。

新 payload、State、索引、容量和返回对象先在局部准备。所有可控验证、预算拒绝和分配步骤在唯一 registry-root swap 前完成；此前的失败保留旧根。trace 仍记录已发生的部分工作。进程强杀或异步异常跨越提交点时，不能从缺失返回推断未提交；运行封装必须保留未知终态，不能自动重试。

## 有限容量及计费

首版硬上限（实例只能调低）：

| 项目 | 上限 |
| --- | ---: |
| State 记录 | 16 |
| 不同完整 Addition 记录 | 16 |
| Removal tag 记录 | 32 |
| intern payload bytes 总和 | 16,777,216 |
| 全部已提交 State 规范长度累计收费 | 67,108,864 |
| 单次外部输入 bytes | 8,388,608，同时受原 Context raw cap |
| 单次 wrapper 高层工作单位 | 100,000 |

不逐出、不复用 slot、不隐式重置；多个 Arena 和调用者保存的输出另由运行协议限制。缓存只保留 payload 身份 bytes 与原不可变数学值，不缓存完整 State JSON。完整 State 长度复用原严格路径实际完成的一次 checked_state_bytes 记录；不为收费而再次序列化。

State 内批次均引用 interned 值，故不计共享节省的段数量界为 N_A m G_b+N_S m G_s；还可用 (Q_A+Q_S)/41 的原 JSON 下界收紧。Python 对象/allocator/临时解析/hull 内存不等于 JSON 字节数，上述容量不承诺必装进 512 MiB。进程资源上限独立控制，RSS 须实际记录。

wrapper_work 记录真实高层操作次数和已观察字节长度；payload_equality_operand_bytes 是参与 Python bytes 比较的操作数字节数，不声称知道内部逐字节访问数量。state_byte_charge_proposed 是提交前拟收费，失败不增加 usage() 的已提交收费。legacy_calls 保留原 Work 与进入/完成标志；未进入的调用不能冒充完成。API 的 precommit CPU/wall 明确止于根提交前，完整子进程成本包含提交、输出与清理。

新旧 max_work_units 接受/拒绝行为不等价：减少重复验证后可能成功，也可能因额外 Arena 容量拒绝。承诺是成功结果的精确一致、不变量保持和边界完整验证，不是所有有限预算或消息顺序都成功。真正重复也有句柄/索引/返回成本，不称零计算。

## CLI 与性能范围

handle_cli.py 输入完整 Context、binding、ArenaLimits、最多 32 个消息、64 个显式 action；支持 empty/apply/restore/export，最多 2 个导出，状态名不覆盖。CLI 输出完整 traces、规范导出、摘要及最终 usage。前端序列化成本独立计入，最终进程成本覆盖所有代码和输出。

当前只有合成资格设计，没有真实消息输入、NPZ、权重、优化器、模型 forward 或物理网络。先前 wire 实测用于定位 ledger 重复验证的成本，不能据此预告新 wrapper 加速比。后续实际实例必须另行冻结输入、操作序列与成本，并保持旧实际结果原件。
