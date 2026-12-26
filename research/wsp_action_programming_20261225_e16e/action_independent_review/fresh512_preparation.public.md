# Fresh512 独立 evidence verifier

## 固定范围

仅验证完成的固定 15 标签：6 个原始 endpoint、各自既有 maximum_NDU ray 的 6 个参数、E6/zero159/exact_fixed_eta_teacher 三控制。分别计算 IID256、OOD256、等权合并512；每个 cohort 保留两种 law 和两个父基线。

审核器没有读取 fresh 数值结果来选择算法或标签。family、qualification、entropy/public-world 清单在 root 报告图生成期间已允许读取；最终源代码在 root 完成通知之后、任何 fresh statistics/PMF 读取之前固定。此时间边界不冒称整个审核器在采样前已冻结。

独立核心沿用此前已经冻结并验证的 loss-CDF/变分公式，显式把世界数从固定 177 泛化为 256 或 512。原始 evaluator 的风险算法、Actor、模型、采样器、拟合器均不导入或执行。

## 可移植调用

从包含这三个 fresh512 Python 文件及 plan 的目录运行。必须已得到 root 完成通知，且 RESULT.completed 为 true；其他情况会在读取 outcome 文件前失败。

~~~bash
python3 -B fresh512_verify.py \\
  --run COMPLETED_FRESH512_DIRECTORY \\
  --inputs FROZEN_INPUT_DESCRIPTOR.json \\
  --source-root RELOCATED_SOURCE_ROOT \\
  --completed-run-authorized \\
  --output REVIEW_OUTPUT_DIRECTORY
~~~

source root 下应包含按原相对结构保存的 fresh_evaluation 和 ndu_ray_search；检查字节身份，不要求原 workspace 绝对路径。私有 descriptor 保持原始字节；搬移其引用材料时可重复指定 `--override ROLE=PATH`，ROLE 为 reference、fit、direct_search、adam_search、history、model、materials、qualification_helper、qualification_archive 之一。另可用 `--value-core` 指定搬移后的参考 value-core 源文件。所有输入依然必须匹配固定 pin。

可加 `--result-sha256` 绑定 owner 提供的完成结果摘要。输出仅为 `fresh512_review.public.json`，采用排他创建；原始私有证据留在原处。CPU 24/25 秒 soft/hard、512 MiB 地址空间、90 秒墙时限制；失败只记无私有路径的错误码，不扩大限额重试。

## 核查内容

- FAMILY、INTENT、fresh/ray 来源、固定开发 archive/parameter 数组及原始 source closure 的哈希。12 个安装参数逐字节匹配既有开发参数，不重新产生参数。
- 6,480 个历史签名摘要、一个保存 entropy tape、完整连续 proposal 序列；签名使用原约定去除 id/packets/packet_sha256 后规范 JSON。恰好保留每个 domain 首 256 个非历史 proposal，不把 peers 加入拒绝集合，不重新运行 RNG。
- 已冻结 publics、graphs、actions、PMF 的身份与顺序；全部逐文件 pins、合法动作、fee-state keys、计数身份，不执行 Actor 或状态图 rollout。
- 90 个精确分布、540 个原指标哈希、240 个原 pooled 预算布尔值及另外 480 个 domain 预算判断。完整 CDF 包含原子并列，再计算 t+20 E[(loss-t)+]，不是原来的排序截取尾质量算法。
- 96 个 paired empirical 差值、192 个 Hoeffding 组成标量哈希、96 个 simultaneous 标记。只检查已保存 bootstrap draws 的字节身份与 percentile 计算（允许 1 ULP 的 F64 插值差），不重新抽样或重放 bootstrap 权重。

## 保留的来源与推断边界

fresh Actor/proposal 的 source closure 与 risk evaluation 的 original value-core 保持不同角色与哈希。完整 original177 qualification 是运行方保存的有限输入身份验证；此审核器只验证记录与 fixture pins，不重新执行 Actor，也不把它扩大为任意未来输入的实现等价证明。

接口源码中存在旧 4304 history helper，原 proposal adapter 也保留旧批采样函数；fresh 驱动仅调用接口加载/单 proposal 抽取和计数包装，实际排除集由本次固定的 6480 摘要驱动。不能把旧 helper 的常数误写为 fresh512 运行的排除集大小。

当前 RESULT 直接 pin 了 family、qualification、statistics 和 bootstrap draws；并未直接 pin 顶层 graph/action/PMF 清单。审核器验证清单内的成员 pins、保存顶层清单的读取时摘要，并匹配全部精确统计身份；不把读取时摘要冒称原运行的顶层承诺。public-world 清单另有先于本次 outcome 读取捕获的固定 pin。

calls/fees/completion 从保存的逐世界期望精确聚合；没有从 payoff-only PMF 重建调用轨迹。原始隐藏特征与父输出仅留 hash，没有逐行数组可用于此次独立复算。熵质量、实际 OS 调用时序及 bootstrap 权重配对不能仅由这些哈希证明。形式 mean/calls inference 只针对 IID/OOD 等权总体混合；domain 结果为描述性，population CVaR 未建立。没有候选选择、native admission、生产采纳或真实市场 PnL 的声明。
