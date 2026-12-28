# GC 实际硬终端：一次候选前后比较

本包是独立的新执行 profile `ndu.gc-hard.N2-one-sse-proposal.v1`。冻结 GC V1R1 的真实物理 child → active raw flow → NDU/C0 图保持原字；新增四模态实际 emit、原硬评分、两次新 72-payload seal、一个明确的平滑 proposal 和一次硬门。它不是旧 GC 固定五次资格的结果，也不把旧192/128输出准入改为72。

**当前只交付源码。** 所有安装、预飞、normal、科学结果、独立实际读回、候选接纳均为 null。根是唯一科学启动者。旧 GC R1 的真实 normal 与完整 typed reader 必须先通过，原三份已曝光导出必须按新 seal 后的实际读取准入；缺任一原件即拒绝。

## 本次真正回答的问题

沿原两条开发输入 P18_08/P31_06，用当前 checkpoint 的真实生成图和硬 codec，计算 before 的原 raw-log 递归 J 及四个 normalized gross-quality H。以原监督 SSE/softmin 的同图 J 完整反向提出唯一参数候选，固定步长1/16，再完整生成、emit、评分 after。只有实际有限返回字满足 J 严格增加及四个 H 均不下降，才记录 `ACCEPT_LOCAL`；否则记录 `HOLD` 并保留原参数。两种结论均要求完整原件与读回，不把 HOLD 当执行失败。

该一次实测不能证明自然泛化、最优性、所有可行方向均无改进、硬 codec 的生成器导数或全 IEEE/精确实数改善。四个 H 各保护一个跨两行聚合指标，并不自动保护每一行。

## 入口

| 阶段 | 实际入口 | 性质 |
|---|---|---|
| 安装 | `executor/prepare_install.py` | create-only、全字核对、AST/compile-only |
| 预飞 | `executor/preflight.py` | 原24个公共/runtime文件读回，三旧export仅stat；0模型/codec/native |
| 一次实际 | `source/run_once.py` | 固定两N2 forward、一次五列reverse、一次proposal；不重试 |
| 独立读回 | `source/verify_saved.py` | 完整normal/ZIP/typed/alias/实际关系；不重算模型或数值参考 |

`templates` 保留所有尚缺的真实 pin 为 null/false。发布后的 source SHA 可填入正常请求，但 publication、preflight、上游实际结果与根授权不能由模板虚构。独立新 ROG root 为 `/home/qian-qi/work/ndu-gc-hard-one-proposal-29c21622-v1`。

## 原字来源

完整继承 `dependencies/gc`，其 MF 为 `a8425cd4fc100ac062fcedf4fcfc8c5e8e45e494e607d3e6f06ca34d2f1ca50f`。其下 active/Joint/paired/base 源不改。完整身份在 `metadata/INHERITANCE.json`。固定旧 encoder embeddings、23块公共模型、innovation kernel、价格与偏好映射不更新；11块 proposal 包括8个模态生成器块、modal drive、五动作预测器 weight/bias。后者是路由预测器，不是可任意增加的效用偏好参数。

新数字 capsule 保留两个端点的原 state/raw/output、144硬 payload、硬 Fraction、原 log words、native系数和费用。它是显式18-bundle新ABI；既有48-bundle数字终点消费者不能直接冒认。将来的严格消费者还须绑定本次 producer normal 与独立实际读回。本包不运行任何严格区间求值。
