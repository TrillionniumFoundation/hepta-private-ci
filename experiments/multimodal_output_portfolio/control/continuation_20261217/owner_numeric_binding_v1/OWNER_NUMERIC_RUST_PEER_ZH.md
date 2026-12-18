# Owner 数值观察与五项新增测试：独立静审

结论：PASS_STATIC_WITH_ACTUAL_EXECUTION_REQUIRED；本次范围内未发现源码或数学接线阻断。
本审阅没有 AST、import、Rust 编译/测试、区间求值、H、模型、RNG 或 ref 操作。
预计 64 个完整 crate 测试及六条实际观察仍须 ROOT 的唯一工程门，不把预计数写成实际通过。

## 1. 精确源与审阅范围

| 文件 | Git blob |
|---|---|
| lib.rs | 5f8c924303d4deb01705b7008759db72b3fcac14 |
| owner_terminal.rs | 781936fba3ca7503c7307cc9bb932719f53e6e7a |
| owner_terminal_controlled.rs | 7a89b0179653d05e581f4193f9e8e6635e10bc30 |
| owner_terminal_controlled_tests.rs | cc23fee886473601f6cab13d1abcfa52b6b53fe9 |
| owner_terminal_joint.rs | 9cf0458b0140c658d4b003a7ebb441c61506aaf3 |
| owner_terminal_joint_tests.rs | 2a0b38b7ced413d24d66213c6da22b9a4f3e966d |
| owner_terminal_numeric.rs | 6fbb99d15b598dc0b2e7045628622c2976b8c25c |
| owner_terminal_numeric_tests.rs | 4941e01af3ef080566b2b66b13853098853bde8e |

实际纯文件读回八件共 74,060 B；逐件 SHA256 与 Git blob 身份均匹配 SOURCE_IDENTITIES.draft.json。
全文读新 observer 112 行、collector 126 行、适配 controlled tests 61 行及合同。
controlled core 61 行为此前已全文独审的原件，未更改。
旧 owner/joint/digest/count evaluator 已实读；现有签名 fixture 的 collect/profile/freeze 段另逐行核对。
没有冒领重新运行或重新审完全部旧 59 项测试。
四个精确文本逆差实际成立：lib 去一导出恢复 59662e4；parent 去 controlled 三行及一导出恢复 ba9f09；joint 去四行恢复 b8cb19；旧测试去六行模块声明恢复 ca1c907。

## 2. 原值来源与控制边界

观察方法以私有 FrozenOwnerTerminalJointV1 和真实 LedgerWriter 为入口；没有 caller point、公开 prediction 或 continuation 的构造入口。
它恰调用一次现有 evaluate_terminal_joint_from_owner_v1，从这次 estimate 的 count、Q32 raw、eta/value 原 F64 位字生成固定键顺序 JSON。
终端 continuation 明确正零；逐原子要求 next_state 等于私有 terminal boundary。任意 ID 不进入该数值 JSON，避免未转义字符串。
point 的借用在构造结束前终止，随后移动整个 point；模块子级读取祖先私有字段符合现有 Rust 可见性结构。
新 observation 只暴露不可变引用或 Copy digest；原 qualification-only、None 和 DENY_ALL 不变。

原 F+4N evaluation 之后至多编码 N 个原子；准入 F+5N 覆盖所有显式 checkpoint。
最后一次 owner dataset 重验后仍检查同一个 caller deadline/cancel。
该工作量是单调用结构上界，非 CPU 指令、RSS、抢占式超时或跨调用累计扣费；失败实际成本仍无专用回执。
192 KiB 数值 JSON 上限与原冻结 source/sample 容量相容；下游严格参考仍须另验自身有限域。

## 3. 真实测试与六条输出

新增两项 numeric 测试复用真实签名 durable-ledger fixture；read 为 -1,+1,+1，abstain 为 0,0，先真实 freeze/fit 再查询。
eta 为 2^-10、实际 F64 0.7、16；每个 eta 两 action，共六条原观察。
每条包含全部与选中的原 decision/outcome 配对、owner 声明、joint atoms/source membership、Q32 probability 原字、target/point/owner/observation 摘要。
打印前实际 assert None、两个 DENY 和 owner snapshot 不变；fixture 签名不授予生产信任或自然 IID。
第二项测试明确检查不足 F+5N、预先取消、真实 correction 后旧来源拒绝。
三项 controlled 适配测试保留完整 artifact 相等/owner 不变、4 单位成功/3 单位拒绝、取消、旧时间及真实 correction 边界。
它们使用 Bellman 已有 fixture，无新增 Agentd 测试依赖；没有 sleep 型 deadline 假验证。

## 4. 独立接收必须保留的边界

StableId 摘要框架为 u32 大端 UTF-8 字节长度；pair 集合数量为 u64，不能统一替换。
全 model digest 需要 read/abstain 两组；六次输出中同 action 的 count/source 必须一致。
参考目标采用整数 count/N，不能把最大余数 Q32 投影当同一经验 law。
observation 摘要为 SHA256(prefix || owner_output_digest || input_sha256)，其中 prefix 是 hepta.owner-terminal-joint.numeric-observation.v1。
Python 可重算上述身份与严格数值误差，但不能由摘要匹配代替 ledger 签名、原运行真实性或 owner 授权链重验。
严格 CE 区间极窄，真实 F64 point 不必落入；必须报告 point 到区间的严格误差范围，不据此回填生产 None 或宣称总体保证。
本 peer 未审 ROOT 的新 Actions helper/runner 或后续 Python receiver，也不把部分源码静审当工程门完成。
