# observability_control_v1 固定执行协议

状态：SOURCE_ONLY。作者只允许源码保存、固定原件身份和 AST 检查；没有执行 REFERENCE.py，也没有导入它。Root 独立审阅本包后负责一次新参考执行。此协议不授权模型、旧参考、H、Rust gate 或普通 ref 操作。

## 1. 固定原件

- REFERENCE.py：16583 B / SHA256 49fe76cf44ecbffc6d2ba04a74e4c80a84df39b7a2434cd221bc4ae4c8a3cd59。
- INPUT.json：1898 B / SHA256 25b597179b66ab07e22593ddc7e3979aa9b58efdfee005c4490db9f4ce914280。
- EXPECTED_VALUES.json 是手推期望，不是实际输出。
- 完整源码/文档/输入身份由 SOURCE_FREEZE.json 与包内成员 pin 固定。不得静默换输入、温度、分组、行数、动作、概率、方向或源码。

执行前只核文件字节身份，不做探测性 import、--help、试跑、采样或第二次 reference。作者已做 AST；它不证明运行成功。

## 2. 唯一科学入口

Root 使用固定目录、现有 Python 标准库执行一次：

    python3 -I /ABS/observability_control_v1/REFERENCE.py --input /ABS/observability_control_v1/INPUT.json

-I 用于避免环境/当前目录遮蔽标准库。不给额外参数，不安装依赖，不进行模型调用或网络取数。reference 只读取自身源码和固定输入，把一个完整 JSON 加换行写到 stdout；不写文件、不调用外部进程/服务。外层 runner 可以保存命令、stdout、stderr、exit code 与身份收据。

文件名 ABS 由 Root 的具体运行目录替换，字节 pin 不变。输入本身不接受科学参数覆盖；大小/hash 不符在解析前拒绝。

## 3. 固定检查清单

运行应返回 schema=hepta.observability-control.result.v1，protocol=fixed-two-world-public-cohort-v1，reference_entries=1，check_count=expected_check_count=21。按固定顺序：

1. fixed_case_shape_and_probability
2. jensen_conditional_mean_variance
3. condition_before_phi
4. rowwise_phi
5. jensen_gap_bounds
6. phi_second_derivative_endpoints
7. condition_before_max
8. fixed_public_actor
9. hidden_lookup_rejected
10. disclosed_profile_changes_problem
11. fixed_public_actor_after_wait
12. finite_temperature_log_certificate
13. row_soft_actor_is_hidden_policy
14. conditional_probability_derivative
15. full_probability_clock_derivative
16. missing_DP_changes_direction
17. missing_Dkappa_changes_direction
18. public_actor_credit
19. hidden_cohort_public_actor_credit_zero
20. hard_tie_directional_not_single_gradient
21. edge_and_bad_domain_refusals

全部有理数输出为约分后的整数或 n/d 字符串，无浮点输出。PASS 要求 exit0、status=PASS、first_error=null、21 个名字和次序完全一致、每项 pass=true 且实际值与独立预期相符。source/input 原运行 pin 必须与冻结原件相符。只看 all_checks_passed 或作者 EXPECTED 字段不够，Root 应核关键有理值与证明。

预期主值为：条件后 Phi=-8/3，逐行 Phi 均值=-88/35，gap16/105；公共最优-2、隐藏oracle-1；公共等待-8/3、隐藏等待-8/5；完整DP/Dκ方向=-4/135；actor直接credit=2/9。完整其余值见 EXPECTED_VALUES.json 和证明。

## 4. 拒绝和留证

域/概率/策略负例在这一入口内固定调用，对应 OBS_E_RANGE、OBS_Y_RANGE、OBS_PROBABILITY_SIMPLEX、OBS_POLICY_NOT_PUBLIC。它们是预期通过项，不能与主入口失败混淆。

意外异常、输入身份拒绝或实际断言不符时，入口尽可能输出 status=FAIL、first_error、已累计原 checks 和 pin，并 exit2；参数解析失败也可能只写 stderr，因此外层必须保存完整原 stdout/stderr 和 exit code。不得清空失败前缀、补造缺项或把“没有运行”变成 PASS。

若失败，停止，不在同一冻结协议内换源码、改预期或重放。报告原失败与身份；任何修订需另存新 source freeze 并由 Root 决定新执行，不覆盖原失败。

## 5. 实际结果保存

保存原 JSON 的完整 UTF-8 字节与 exit/stderr，计算 bytes/SHA256/Git blob；需要分页时保留所有页的固定版本、offset、范围、EOF与重组后的身份。保存原请求/响应和结果，随后独立全文读回。摘要不能代替原值；不能把本 SOURCE_ONLY 包里的 hand-derived expectations 称作 actual。

实际运行通过只验证声明有限总体的代数、公共策略约束与方向公式。它不是自然条件律、信息管道认证、神经体导数、PDE、原生200M或生产资格证明。所有有限正温度的结论来自解析证明；程序只给 z=2 的精确符号证书。
