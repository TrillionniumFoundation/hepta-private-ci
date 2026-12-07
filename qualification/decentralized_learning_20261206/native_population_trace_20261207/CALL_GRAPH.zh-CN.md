# HCSN native 调用来源：冻结范围与结论

审查基线：native commit 19abea1ce8eada2716361c87f8113f1af3b7c227，codex-rs tree 97921812e7b0c4b595ad429f4a0441500a7efc5b。本地 immutable projection baseline commit 6ea8dadd498c6c8dd54734a0817dead62ef94450。

结论是：下列已逐函数阅读的具体 native 路径没有承载本次 Python 的 26 active + 2 age、dt=FP32(0.025) 的 Thomas / bottom escape / reset 数值律。因此新 profile 是独立原核移植，不是给既有同一个核加 trace。不能把这个有范围的结论扩大成“仓库或任意外部 provider 不可能存在 PDE kernel”。

| 路径 | 实际调用/行为 | 对本次数值律的含义 |
|---|---|---|
| hepta-neuron/src/continuous_time.rs | profile.validate → plan_hcsn_interval_v1 / plan_hcsn_batch_v1 → checked step/event counts 与 plan digest；commit 时重新规划并比较、更新 checkpoint | PopulationGrid / PopulationAge 是积分规划和预算枚举。文件本身不执行状态网格求解，也不调外部数值后端 |
| hepta-neuron/src/population_v2.rs | population_sparse_tick_v2 → checked Q24 temporal/projection → inhibition → population top-k / global top-k → eligibility/checkpoint/receipt | 这是一套离散 sparse activation/temporal 信号机制，不能与 PDE 的 active 概率网格混同 |
| hepta-agentd/src/hcsn_pen_model.rs | signed owner / live source revalidation → HcsnPenPhaseV1::load → HcsnPenPhaseV1::predict | 确有原生模型执行，但 profile 明确是 HCSNPD01、raw-u8-8x2、24 cells、10 logits |
| hepta-neuron/src/hcsn_pen_phase.rs | fixed scalar-f32 analytic hit/reset、dt=0.2、threshold=0.5、exp/ln/FMA | 是另一套 scalar phase law；不是本次 26+2 population resolvent |
| hepta-infer-core/src/neuron_feature.rs | bounded typed feature/replay/receipt 契约 | 接口不能单凭类型名推出 worker 实现了某种 PDE |
| hepta-automation/src/hcsn_taskflow.rs | AuthorizedEffectDriver::dispatch 检查 identity / grant → HcsnSupervisorCommandV1 → supervisor.exchange → observation/receipt | training job 的权限和进程调度接缝，不拥有 tensor graph |
| hepta-automation/src/hcsn_job.rs | HcsnSupervisor trait、payload 上限和 hash、状态与 process/evidence identity | payload 只被检查为 JSON object 与授权 exact bytes；接口不指定 Python/C++/HIA 数值实现 |

上述 PopulationAge / PopulationGrid 标识符在 immutable codex-rs 范围内，除 continuous_time.rs 及其测试之外没有其他命中。该查询和逐函数阅读共同表明，不能从这两个规划分支推断存在下游数值 kernel。查询不是独立的“缺失证明”。

HcsnSupervisor 的 immutable codex-rs 查询找到的具体实现是测试中的 ProbeSupervisor / FixtureSupervisor；产品接缝是泛型 S: HcsnSupervisor。未发现该冻结接口在审查范围内绑定本次 PDE Python 文件的生产调用链。任意部署注册的外部 provider 是否运行 Python、C++ 或 HIA，是另一个需独立定位的证据问题；此报告不宣称排除所有外部注册。

## 本次确定存在的原始完整 Python 路径

来源 commit 951e6f06b6b5a0595a3714df7767426f8e71c546：

1. qualification/hcsn_continuation_20261205/dynamic_network/deployment_precision/backend.py：Network32.forward 计算 state features、输入与 recurrent 线性组合、30*tanh(raw/30)。
2. 同文件 Network32.step32（非 tanh_state_matched 分支）调用 rate32 与 solve32；随后执行 FP32 escape、reset 注入和两段 age shift。
3. rate32 通过原 F32 常数、固定 force/dx 表和 bernoulli32 / np.expm1 构造 up/down，top up=0。
4. solve32 执行 FP32 三对角系数构造、Thomas forward elimination 与 back substitution。
5. 本次 capture 运行上述原 forward，只替换构造器为已固定 TABLES；复制观察器本身前后 bit invariance 已验证。
6. 新 Rust step_hcsn_population_v1 接受该原路径的实际 rate tape，自主维护自己的 96 条状态链，移植 solve / escape / reset / age，输出实际 intermediate bits。

原始 Python 四个算术方法未被重写为“看起来相同”的 Python fixture。原生路径也不声称计算了 rate32 / tanh / expm1 / 全模型反馈。

## 可复核材料

- INPUT_MANIFEST.json 提供每个原始文件 / parent / TABLES 的 Git blob、URL、SHA256。
- callgraph-review/query-0.json 与 query-1.json 提供 immutable Git grep 的完整 argv、stdout、stderr、exit code。
- CALLGRAPH_PRIOR_QUERIES.json 提供前一轮 rg/read 依据；无命中只用作定位辅助。
- reference-native/ 保留从 baseline Git 读取的相关原文件，随 MANIFEST 固定。
- 新代码来源、实际编译环境、状态拒绝规则、后验数学证明和全部限制见 PROOF.zh-CN.md。

这条来源闭合没有改动现有 TaskFlow、owner、source authorization、Cell runtime、Chain 发奖或 HIA validator。
