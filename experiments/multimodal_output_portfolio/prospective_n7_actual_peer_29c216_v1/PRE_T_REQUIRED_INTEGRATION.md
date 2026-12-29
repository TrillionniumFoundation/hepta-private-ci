# new7 目标释放前接线审查

本文件复用已经出现的 new7 G/R 和 score helper，**不新增 producer、不替作者冻结源、不提供启动授权**。根代理仍是唯一 T 操作者。当前本地材料尚未出现完整 T/S wrapper，以下谓词须在其实际源码中连上，而不能仅作为结果中的 flag。

## 应放在哪里

新 T 正常作业先验证自己的完整源码/执行器、source publication、input binding 和 source-only/接口资格来源。接着运行下面的 admission，完成并持久化返回后，才构造目标读取器或读取 operator packet 的监督正文。原 `run_n7.py` 的 `stage == 'T'` 路径只有原四臂的 G/R 准入，不能原封不动承担新条件。

## 可直接复用的已有门

1. 完整读取并核 new7 `SOURCE_MANIFEST.json`，它必须列出实际 `REGISTRATION.json`。不能只 pin 五个 Python 或一个无内容的注册 identity。
2. 用既有 `new7_common.source_state(sha)` 核 own source、旧 N7 source 和 executor；注册必须固定原 plan `fd694da956c63607a8a129b0a88496b89c0d7338768ceb0b04fbeab894bceac8`、checkpoint freeze `a43b7cbc0cdc41e49a356c55885228ee2292c1c3e07b73852726c0a6108f99b9`、七行原观察/窗口/embedding 身份及 participant 权重。
3. 注册中 joint / Direct 的 checkpoint file 与全部 11 raw block pins 必须对应各自已经通过的训练正常作业、原科学归档、独立读回和固定训练协议。不能只接受 hash 常量或 `actually_trained=true`。原 base/kernel 及同起点关系保持明确；不重新训练来取得这些证明。
4. 对原 new7 G binding 调 `new7_artifacts.admit(binding, 'G', new_source_sha, registration)`。它检查唯一原正常作业、完整两档、source-before/after、原输入/publication、whole receipt 和完整 study。保持原 key/output，不生成别的 G。
5. 对原 new7 R binding 调同一 `admit(..., 'R', ...)`。然后检查 R 的原 INPUT 中 `generation` 是同一个 G binding，且 R 的 `generation_closure_identity == G.closure_identity`、registration identity 和源 MF 都相等。不能只因某个 R `passed=true` 就接受。
6. 显式检查 G 是两候选×七行、280 bundles / 1,120 payloads、21 phases / 5,271 named；R 是同一 14 个 row identities、全 1,120 payload、所有 full typed parameter/state/policy/event words 读回，`new_model_codec_native_target_calls == 0`。原四臂 112-payload R 无法满足本门。
7. 对两候选逐行检查 G 封口的输入式 policy/event words 与 R 证明吻合。Direct 主选择固定 static15，joint 为同一目标前五动作 soft policy；T/S 不得重跑 policy/actor、依目标重选 menu、删重复原对照或改变归一规则。
8. 完整读取 score helper 三成员及 MF，核 `aafa94ee...` 的真实当前精确字节，连同其十依赖/source MF和完整 T/S driver 一起封源。候选 actuator、joint critic、base、kernel、OWNER_SOURCE、固定 original fee source、ETA=4、七行权重、所有指标/计数必须在注册与评分源之间一致。只有 helper 的 `INSTALL.source_only=true` 不等于已完成此整层绑定。
9. 把完整分层来源写成 durable pre-target admission：old checkpoint/plan、两训练来源、new G/R 原 normal/两档/closure、14 row IDs、1120 payload 清单、原政策词身份、score helper 和 T/S driver MF、价格身份、35 个将被读取文件的公开 commitment。先写原返回、fsync并全读回，再允许第一份目标正文读取；保存失败前沿，拒绝空 pin、不匹配及超预算。
10. T 按原七行 commitments 和每行4模态的明确映射，一次释放原35文件并保全原 bytes/manifest。S 再逐字准入同一 T receipt 与 pre-target admission。评分 helper只消费已释放数据，不额外授权目标访问；其 whole-box失败、计数错误或非完整图应保留原返回并失败，不回退换模型/阈值/费用。

## 不应误接的字段

| 字段或对象 | 可以证明 | 不能单独证明 |
|---|---|---|
| 原 GR `T_barrier_active=true` | 该只读作业当时原 T 输出不存在 | 新候选、评分源或未来 T 已完整准入 |
| 原 G/R 成功 | 原四臂28bundles/112payload闭合 | 新两候选280bundles/1120payload闭合 |
| `REGISTRATION.T_access_permitted=false` | G/R 不拥有目标释放权 | 某个独立 T 入口已执行全部检查 |
| score `declaration.runner_must_bind_source_and_G_R_T_admission=true` | helper明示调用方责任 | 已实现调用方的目标门 |
| score INSTALL | 自述 source-only安装及依赖核验 | 实际评分、T normal或完整训练来源 |
| Direct16菜单 | 完整保存的静态诊断表 | 以新目标选出一个可部署最优mask |

## 已有声明路径，可供根先对账

以下来自实际可读源码，不代表本代理已经观察到远端存在：

- 根：`/home/qian-qi/work/ndu-modal4-prospective-new-candidates-93254713-v1`
- 完整清单：`source/SOURCE_MANIFEST.json`；注册：`source/REGISTRATION.json`。
- G：`first_generation_v1/ARTIFACT_RECEIPT.json`、`first_generation_v1/science/RESULT.json`；原 key `ndu-new7-joint-direct-generation-93254713-v1`。
- R：`first_readback_v1/ARTIFACT_RECEIPT.json`、`first_readback_v1/science/RESULT.json`；原 key `ndu-new7-joint-direct-readback-93254713-v1`。
- 独立 score source：`/home/qian-qi/work/ndu-supervised-new7-score-93254713-20261227-v1`，MF `aafa94ee6aa07f2a31286500083c74d4714542e116455c4fb88e2979f9ab6cbd`。

本次没有原 new7 REQUEST，不能由这些声明反向捏造一次实际请求。根先只读对账已有 job/产物，若外部已开始或完成便接受同一执行，不并行造新 key。
