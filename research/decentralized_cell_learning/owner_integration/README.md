# 实际 ridge head → 现有 artifact owner → FinalUse → 原生 forward

本次实际 ridge 候选已通过冷加载与原 FinalUse fence，四个完整 native
输出一致；原四个 guard tests 通过，16 类拒绝路径保持零 encoder 进入。
完整结果、初轮配额失败与修复范围见 [RESULTS.md](RESULTS.md)。

本目录只新增独立研究 caller 与 fixture，复用
[`qualification/head_learning_contract_20261208`](../../../qualification/head_learning_contract_20261208/README.md)
已有的真实接口、消费者和测试签发器，不修改 production owner、权限条件或
CellHead 数值格式。执行结果由 `results/RESULT.json` 提供；没有该结果或
`status` 不为 `pass` 时，不应把准备好的 fixture 当作已执行的闭环。

## 接口评估

| 接口 | 此次连接方式 | 必须保留的条件 |
|---|---|---|
| `compile_head_ridge_v1` | 采用本次已经实际运行的 `centralized_0.json` 中的 16-action 子头 | 原生 trainer hash、参数、数字 head digest 均固定 |
| 独立 expected contract | 从公共 fixture 与既定目标/先验重新构造 canonical framing | 与候选 digest 相等是验证结果；不拿候选声明代替 expected pin |
| `LearningArtifactOwnerService::publish` | 原 `prepare` 发布参数 envelope；检查精确重试 receipt | Candidate / `DENY_ALL`，不产生选择或 Evaluation 权限 |
| `load_pinned_candidate` | 新 `binding` 和 `resume` 进程从真实 registry snapshot/payload 冷加载 | 原语义、数字 head、encoder、generation、shape、字节校验全部保留 |
| 原 `final_use_test_issuer` | 独立研究进程签发既有绑定格式的测试 grant | 私钥只在 issuer 内存；不新建生产 signer |
| `claim_final_use` / `with_verified_effect` | 原消费者持有 active-effect fence，覆盖前后 registry 检查与全量输出比较 | 原 nonce 消耗、到期/撤销/绑定检查及失败拒绝不变 |
| `SharedEncoderOwnerV1` / `CellHeadV1::evaluate` | 对固定四行 provided features 执行实际 native forward | 四个完整输出必须与独立整数参考逐项相同 |

`HeadLearningContractV1` 允许 1–64 特征、1–16 actions；原 probe 的
action-order 负控需要至少两个 actions。本次 63 特征、16 actions 可直接
使用现有边界，无需扩容。原 probe 接受 1–256 cases，本次固定四行。
有效路径只在原 FinalUse fence 内进入 encoder；旧 unfenced `resume` 调用
仍必须失败。生产 controlled-profile owner 会拒绝 legacy claim；这里使用
的原兼容构造器不改变该规则。

## 复现

首先在具备原 workspace 工具链与依赖的 Linux 环境中构建原 caller：

```sh
python3 qualification/head_learning_contract_20261208/build_probe.py \
  --workspace . --out /tmp/hepta-ridge-owner-build
python3 research/decentralized_cell_learning/owner_integration/prepare_fixture.py
python3 research/decentralized_cell_learning/owner_integration/run_qualification.py \
  --build /tmp/hepta-ridge-owner-build \
  --out /tmp/hepta-ridge-owner-public-results
```

`--out` 必须为新目录。独立 caller 运行原有四个 fence tests，再执行原
27 次进程资格矩阵。公开输出中保存二进制与 unchanged qualification 源码
hash、原始 stdout/stderr、public trust/grant 与结构化汇总；运行时私钥和
nonce/owner 状态只存在仓库外私有临时目录，遵循 `TMPDIR`（未设置时使用
系统默认目录），不复制进证据，退出后清理。远端 ai395 使用既有 task
目录 `/home/qq/hepta-dcl-13e483/tmp`；初轮 `/tmp` 写入问题和失败证据保留。
参考 [PROTOCOL.md](PROTOCOL.md)、[fixture_provenance.json](fixture_provenance.json)
和 [trusted_fixture.json](trusted_fixture.json)。

## 闭环不扩大结论

这里验证的是实际训练得到的**数值候选**能够进入既有受限 owner 消费路径。
artifact owner 仍使用原研究时钟 `NOW=20`；FinalUse 仍是系统时钟、没有
external anti-rollback frontier 的 synthetic compatibility authority。
原 probe 的各个冷进程读取同一临时 synthetic artifact-owner key 以重建
研究 owner context；这不代表独立生产 writer 与 consumer 的凭证隔离。
数据是已公开的小型 frozen-feature fixture，没有接入真实用户，也没有
执行大模型 encoder 或 teacher。有效 grant 仅覆盖有界研究算术。

原 probe 的 manifest 把 `training_code_digest` 设为 probe 可执行文件，
把 `source_dataset_digests` 设为可信输入文件的摘要。独立 provenance
记录能够连接这次数值候选与先前 native ridge receipt，却不能把该 manifest
自动升级为完整生产训练 lineage。真实数据权利、独立 Evaluation、受保护
时间、外部持久 frontier、当前选择授权和 Agentd 产品接线仍需各自 owner
提供。此资格验证不签发 useful-work，不计奖励，不证明 foundation-model
质量或分布式训练规模收益。
