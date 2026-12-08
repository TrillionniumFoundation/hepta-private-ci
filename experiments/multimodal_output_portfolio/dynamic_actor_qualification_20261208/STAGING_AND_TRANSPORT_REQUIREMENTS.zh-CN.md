# Dynamic actor 独立资格：封存与运输需求

本文件是给执行 owner 的操作接口，不授权派发。当前科学包仍是 DRAFT；四个任务必须在 root 审定 final protocol、固定 Git commit 和运营封装后才运行。没有对原 18-update / 8-readout 研究作修改。

## 1. 当前可审查产物

`dynamic_actor_qualification_draft_v1_bundle` 有 20 个 regular 成员，其中 9 个 Python 科学源；压缩包 50,976 B。source manifest 为 `90319d0a0ab6e9fe45d895832a2ec359cc4a6cd252bb234e7483d24338e92381`，DRAFT protocol 为 `09be0a62cadf1c533978c9de59f80b2e73afd3a1e1720188486a23d31cd35091`，archive 为 `2fbca5f65871b7bd031e0355f7da7b914672ee9456d64cafc548bd433b7b6f9b`。最终仅封存状态与依赖 protocol hash 的 plan/keys 必须重新生成；不得把 DRAFT keys 用作真实提交。

独立审查原件已保存：`CONTROL_INDEPENDENT_DRAFT_REVIEW.zh-CN.md` SHA `3df8e9732b7a25a3dee826bff41b048ae3f12c00a00cf3ac89e603a9023b50c1`，JSON SHA `2a16715443dfa249e2026e4d824927c26c0678853bf13c7d7cf24a0e7c74696c`。完整 stdlib 打包/输入/计划验收为 `DRAFT_STATIC_ADMISSION.json`；原始 plan 函数体与全部 512 个声明 seed 的对照为 `SOURCE_INTERFACE_STATIC_REVIEW.json`。这些均没有 import Torch、调用模型、抽随机数或派发 provider。

## 2. 四个逻辑原任务

| 索引 | 原 ancestor | 每任务完整估计 | 原生硬上界 |
|---|---|---|---|
| 00 | hepta-17-32 | index 0 正常 grad；index 1 outer no-grad | 16 roots、32 paths、96 transitions、128 media |
| 01 | ordinary-17-32 | 同上，另一个预定 study seed | 同上 |
| 02 | hepta-29-32 | 同上，另一个预定 study seed | 同上 |
| 03 | ordinary-29-32 | 同上，另一个预定 study seed | 同上 |

每个估计固定 H=3、最多 8 个完整 root；实际首次成功后停止。原 source `62575…` / wrapper `13613…` 不变。每条实际停止序列还输出 centered-cycle 和 own-excluded-cycle 梯度，它们与原 success 梯度共享全部原 roots，不能当三个独立样本。无 success 的合法 cap 对原 success 给整零，两个 cycle 一般可以非零；非 cap 异常必须保留为失败。

四个正式 key 必须逐字取 final `EXECUTION_PLAN.json`，模式为 `ndu-dynamic-actor-88bf-<final-protocol前12位>-00..03`。一次 task 一个原 key、一个正式 provider submit；不为 FAILED 或 UNKNOWN 换 key 补跑。每个 task 是独立的新资格，不能拿旧 proper-pair 或另一个环境的结果拼成四任务通过。

## 3. 输入与代码装载

本资格直接使用已固定的原祖先文件，**不需要 training 的私有 predecessor kernel-source 冷交接**。允许官方 `--internet` 从完整 Git SHA 的 HTTPS 下载新科学 bundle、base `794903…`、原 `7db3…` 祖先与 sidecar；每个压缩包、模型、sidecar 的长度/上界和 SHA 必须在科学调用前核验。完整 URL、模型 pins、sidecar pins 已在包内原 `PUBLIC_SOURCES.json`，不得改用动态 branch/tag、未经记录的缓存或旧训练 endpoint。

9 个新执行源放在同一个 source 目录。只向 Python path 加入 base `temporal-logmass-v2/source`，不调用 temporal 的 Kaggle study gate，也不运行已封存 proper-pair qualifier。其 canonical objective 与 multiplier 只是 byte-exact 依赖，先前完整五任务资格的三份原 receipt 也作为 provenance 原件保留；它们不替代本次 actor 资格。

加载原祖先时，冻结 loader 只转移 generator，seed 0 初始化新 actor/critic heads。runner 保存旧 loader receipt，并另外声明本研究实际使用这个新 actor；first layer 与 generator 冻结、仅末层参数用于梯度计算，全部 0 optimizer。

若执行 owner 另外选择 Kaggle versioned source mount，必须先另审并预登记完整 input 语义，不能照抄原训练的“30 artifact 就等于完整 mount”假设。已观察到 Kaggle 会在挂载树增加 `__output__.json`、`__results__.html`、`__script__.ipynb`、`__script__.py`、`custom.css`；这些内容不得执行、漏计或丢弃，全部输入 inventory、实际 hash/bytes、资源和留存范围都必须明确。当前本资格的首选固定 HTTPS 路径不需要这种 mount。

## 4. 可直接封装的科学命令

对每个原 task，只运行一次下列 child。变量均由封存 CONFIG 固定为该任务的绝对路径与精确 pin；此处不展开 DRAFT key，也不提供未审的提交命令。

```text
python -B SOURCE/run_dynamic_actor_qualification_v1.py
  --protocol STUDY/DYNAMIC_ACTOR_PROTOCOL_V1.json
  --protocol-sha256 FINAL_PROTOCOL_SHA
  --source-manifest SOURCE/DYNAMIC_ACTOR_SOURCE_MANIFEST_V1.json
  --execution-plan STUDY/EXECUTION_PLAN.json
  --execution-plan-sha256 FINAL_PLAN_SHA
  --base-archive INPUTS/SEALED_BASE.tar.gz
  --base-source-manifest INPUTS/temporal-logmass-v2/source/TEMPORAL_SOURCE_MANIFEST_V2.json
  --ancestor-root INPUTS/ANCESTORS
  --ancestor ANCESTOR_LABEL
  --execution-key ORIGINAL_FINAL_KEY
  --output TASK_OWNED_TMP/scientific_result
```

输出成功入口是 `scientific_result/TASK.json`，原始全树 inventory 是 `ALL_FILES.json`。任务内 `QUALIFICATION.json` 汇总两个实际估计；每个 `ESTIMATE-XX` 都保存原 wrapper 的所有 ROOT/PAIR/state/policy/trace/coin/媒体，以及 `RECORDED_POSTPROCESS_INPUTS.pt`、`SAME_ROOT_GRADIENTS.pt`。模型完整 payload 仅在 task 根保存一次。不得删拒绝根、失败 prefix、媒体、输入或大 tensor 来满足输出界。

## 5. 资源、串行收取与完整保全

所有研究合计最多 2 个 provider compute jobs；原已登记训练在执行安排上优先。官方 submit 串行。**同一 Kaggle account 的 collect、artifacts 和 fetch 收取串行**，不能并行指向同一下载状态；各自任务目录、原 request、原 ACK/kernel/version 与 cache 路径单独绑定。完整收取或原键权威终态没有确认前，不能把下载中的原任务称为已留存。

每 job 总 600 秒，science 480 秒，留下 120 秒完整归档；dispatch 前至少 8 GiB free。每任务 raw、归档、输入、复制与 controller 派生物合计上限 2 GiB。完整 provider export 合计不超过 128 MiB、32 件；分片每片不超过 8 MiB，片数由运营封装预定。固定分片之外的 provider 文件、完整 stdout/stderr 和官方 execution manifest 同样计量，不能用 `--artifact` 假设 Kaggle 过滤其他输出。

新 raw 与完整 archive 放任务自有 `/tmp`；`/kaggle/working` 只放分片与运输 metadata，避免自动重复导出整 raw。所有实际 provider 附加件都先列入完整 descriptor/原 hash 留存范围。router 自己写的 `provider-log-pages.json`、`router-receipt.json` 与 provider export 分开核对，但仍完整保留并计本地 storage。不得把未知输入量写成 0；不能证明 complete inventory 的失败，只能记录已知下界。

超时、超资源、数值/codec/输入错误都冻结原 key。保留完整已有 prefix 和所有能收取的原输出；若完整 archive/下载没有保全，明确 `complete_retained=false`，不能以原 cache 仍存在替代已留存。只有 complete four-task scientific-file gate 与全部原 provider attempt/resource/retention gate 同时成功，才可称本研究整体 qualified。

## 6. 发布阶段建议

原 7 份复用源保留精确 bytes。新增 contract 300 行、runner 302 行可以分别作为两个 review 阶段；两个小 helper 与 actor/wrapper 已有 root/control 数学审查。其后是 protocol/manifest/plan/原 provenance 输入，最后发布小 tar。每个远端 Git blob 回读与本地原 SHA 对账，运营 source 只引用不可变 commit 的 archive URL。包与 metadata 封存不等于允许 provider 执行；仍等 root 对完整新运营路径的正式 GO。
