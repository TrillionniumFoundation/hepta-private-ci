# 真实 adapter 的语义拒绝与自动逆修改：q2 原始结果

## 已完成的闭环

本次把正式 Rust MCP → typed native provider → owned HIA 的真实 F32 字节修改，与原有 Torch CPU ACT2 head 的真实评价接通。在真实 9,988 字节 adapter 的隔离副本上，预定失败控制被实际输出判为 `REJECT`，协调器随后自动发出一次 inverse；完整 adapter、72 行 ACT2 logits 及原 v2 inference 返回全部恢复。外层作业和 resident worker 都取得可信 `succeeded / exit 0` 终态，最终 active owned leases 为 0。

本次不是新候选搜索，也没有证明模型质量提高。控制在执行前固定为把 `model.act_head.2.B` 的两个 F32 字清零；使用的是已经暴露过的同一 72 行缓存，其中 32 行为 PRICE 输入、40 行有 ACT 标签。未访问或修改 live 模型、未执行交易、未重跑 encoder、没有新增 holdout。实际 head 评价仍由冻结的 Torch CPU 子进程完成，native `quality` 与 `affine` role 没有参与模型评价。

主要数据在 [PUBLIC_RESULT.json](PUBLIC_RESULT.json)。实际执行身份、公开派生身份与原始证据的关系在 [SOURCE_PROVENANCE.json](SOURCE_PROVENANCE.json)；公开目录不包含私有 checkpoint、缓存或账户路径。

## 实际结果

| 项目 | 原缓存基线 | 固定清零候选 | inverse 后 |
|---|---:|---:|---:|
| ACT40 raw 正确数 | 20 / 40 | 20 / 40 | 20 / 40 |
| 原 v2 recommendation 诊断成本均值 | 0.5 | 0.5 | 0.5 |
| ACT40 非 `None` 的 v2 概率数 | 40 | 40 | 40 |
| 与基线不同的 ACT2 logit 行数 | 0 | 72 / 72 | 0 / 72 |
| PRICE32 输入上的 ACT2 logits 逐字保持 | 是 | 否 | 是 |
| 全部 72 行原 v2 inference 返回一致 | 是 | 否 | 是 |
| 固定联合门的决定 | 基线 | `REJECT` | `ACCEPT` |

这里的 PRICE32 门检查的是 **PRICE 输入上的 ACT2 logits**，没有调用 PRICE forecast scorer。这里的 coverage 是“能返回非 `None` v2 概率的 ACT 行数”，不是 ACT 推荐比例、部署覆盖率或交易覆盖率。诊断成本采用原 ACT/ESCALATE 规则，也不是 NDU 或交易收益。Brier 和 NLL 在 evaluator 中作为描述性统计保留，但不属于本次已冻结的四项接受门。

四项接受门分别要求 PRICE32 的 ACT2 logits 全字节保持、ACT40 raw 正确数不低于原 20、recommendation 诊断成本不高于原 0.5、非 `None` 概率数不低于原 40。候选通过后三项，但违反第一项，因此被拒绝。协调器直接读取实际输出的 576 字节 logits，逐行核对原标签、原温度、概率与 recommendation 的绑定后重新计算决定；没有将 evaluator 的 `status=passed` 当作候选接受条件。

## 字节路径与参数保留

原 adapter 共 9,988 字节：472 字节 header，9,516 字节 F32 payload，共 2,379 个字。两个待改字是 payload 索引 64、65，对应 B 的 `[2,1]` 支持。实际 stage 返回仅改这两个字；另外 2,377 个字和 header 保持不变。

| 工件 | SHA-256 |
|---|---|
| 原 adapter / inverse 后 adapter | `94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0` |
| 固定清零候选 | `c0181aac1d645767352f19ce63c9f0df252cc5e7fc78dfa907d8021b9c7de912` |
| 实际原 payload / inverse 后 payload | `258d13b4e6afc3bcdb99a66466d26ded45cc670075bf28b9873fa59a489b4030` |
| 实际 stage payload | `87579e0a7041ec6fe6fa716f550f40acbbabfceae9b11a7286ffad7d24f4fe86` |

stage 和 inverse 的 immutable artifact 都由相同 Rust binary 的 `binary_read` 分三页取回；36 字节 patch 各另取一页。实际 inverse 的输入就是取回的 stage payload，不是本地推算出的替代 buffer。返回后再次对齐 patch、payload、精确修改支持与完整 adapter SHA。

stage 与 inverse 各使用一个固定 request key。每次完成后，对相同内容同 key 再次请求，均返回原 job 与原响应，owned 调用数不增长。这个 q2 观测是同一 controller 下的原 key 重取；此前独立 F32 资格中的 controller restart 证据保持其原版本身份，未在此声称重新执行。

本次仅执行 2 次 owned HIA 调用：一次 stage 和一次 inverse。三个 role 的 lease 用于同一隔离 session 的能力声明，只有 `patch` role 实际调用；不能把另外两份预留 lease 当作 native 模型评价证据。编译/admission 另有一个零记录 smoke workload，基线与候选是同一 kernel image。该工作独立记账，不能把“2 owned 调用”说成包含编译验证在内的全部底层 native 工作。

## 回滚与终态的实际范围

在完整 stage bytes 确认后，真实语义门的拒绝触发自动 inverse。若源码在这个确认点后遇到评价或协调器异常，也设计为尝试一次 inverse，并保留原始异常；没有完整 verified stage bytes 时不会猜测或重新发起未知 invoke。本次实际覆盖的是正常完成评价后的 `REJECT → inverse → restored evaluation` 路径，不能外推为所有中断、机器故障和未知终态分支均已动态验证。

参数恢复、语义恢复、owned lease 清理和 worker 退出是分别验证的事实。`weight_close` 的 cleanup 确认不能代替 worker 终态；本次两者均取得。原始结果记录的 final store 为 2 owned calls、1 owner、0 active leases；原始 SQLite、close intent、reply、session journal 与 controller wire 已完整封存，供独立逐项核验。

## 原 q1 失败与 q2 恢复

q1 在 coordinator 的 `/usr/bin/python3 -I -S` 启动方式下找不到 `jsonschema`。异常发生于官方 ToolClient 首次 schema validation 的 import，早于第一次 HIA tool dispatch。原始失败结果保留为 `failed / exit 1`：owned 调用 0、head 评价 0、worker 未启动。不能将这次准备失败计为模型实验或失败候选，也没有把不存在的 inverse 改记为成功恢复。

q2 保留原 `RUN_LOOP.py`、`SEMANTIC_HEAD.py`、固定候选和四项门的字节，仅增加独立 private dependency bootstrap。它从既有环境逐字复制并核验 121 个必需依赖文件，共 1,614,285 字节；没有下载、没有升级 Torch、没有改全局 site 或服务。固定版本为 jsonschema 4.19.2、attrs 25.4.0、jsonschema-specifications 2023.12.1、referencing 0.36.2、rpds-py 0.27.1。Python 3.14.4 的条件依赖不需要 typing_extensions，未开放整个 site-packages。

bootstrap 资格实际验证一个合法 schema 输入和一个拒绝输入，并核查已加载依赖全部来自私有固定闭包；该阶段 owned HIA 与 model forwards 都是 0。根节点分别审查了恢复源与准备结果，随后唯一 q2 作业执行成功。q1 原输出、原 protocol、原 source 与失败链均在 raw bundle 中，没有覆盖或改写。

## 调用数、时间与资源

| 费用或阶段 | 实际值 | 口径 |
|---|---:|---|
| q1 准备失败整段 wall | 4.770796592 s | 无 native / head 调用 |
| q1 环境文件核验 | 4.054388863 s | 包含在 q1 总时长 |
| q2 私有依赖准备 | 0.329435248 s | 含 dependency qualification；无模型 |
| q2 coordinator 总 wall | 17.287169406 s | 包含核验、编译、两个评价进程、关闭与最终清理 |
| q2 coordinator CPU | 1.880298645 s | 不包含子进程 CPU 总量 |
| q2 环境文件核验 | 2.628909841 s | 15,458 文件、794,008,293 字节；包含在 q2 总时长 |
| q2 compile/admission workload | 1.388924708 s | 一个独立零记录 smoke workload；包含在总时长 |
| candidate 子进程 wall | 4.471422747 s | 72 head + 原 v2 inference |
| restored 子进程 wall | 3.169211385 s | 72 head + 原 v2 inference |
| 最终 `finally` cleanup wall | 0.008818833 s | 包含在 q2 总时长 |
| 实际 owned HIA 调用 | 2 | stage 与 inverse |
| 同 key 重取导致的额外 owned 调用 | 0 | 原 job/response 保持 |
| 实际 head 返回 | 144 | candidate 72 + restored 72 |
| base hook 返回 | 144 | 发生于这些 head 前向内部，不另算 144 次模型前向 |
| 原 v2 inference 调用 | 144 | 与 144 行 head 输出逐行绑定 |
| full encoder / backward / optimizer / broker | 0 / 0 / 0 / 0 | 本次无训练与交易 |

各时间项有包含关系，不能直接相加为总耗时。原 baseline 缓存捕获、此前环境准备、人工/Agent 源审、分析和材料整理不包含在 17.287 秒中；因此没有据此给出训练加速倍数或普适性能结论。固定外层上限为 4 GiB、200% CPU、nice 19、600 秒；main-body alarm 为 300 秒，进入 `finally` 后取消 alarm，清理时间单独记录。临时文件在该任务私有 home 目录，最终留存临时字节为 0，未测峰值。

## 源身份和独立复核

实际 binary 对应 Runtime commit `73e12d840c9c9a8c47661c0432483d820b01d010`，SHA `d9145aec4c88cb00fe7e11e8f0f6925b8f10e81a84388577019d50514c1d0ee8`。后续 documentary head `05e4420d26772f6e0a9f8270868f83be6b3b0923` 的 Rust/worker 源与其无差，q2 的测量仍只标记实际 73e binary；没有重写旧 42f F32 或 73e release gate 的版本身份。

实际协议 SHA 为 `131262915b77f52017407dd00a87448787469cf830b09756c7d61888cfe2f98a`。主结果为 45,187 字节，SHA `d3b5d3df3f57e3e5af71842d0561e1e3587d60970538bd472acf306ee8fd52e2`。两份完整 evaluator 结果分别为 139,380 字节 / `ad932d325fa080763f934370d30f8b78a86b11fdca0bb03073be7c2867989c3f`，139,288 字节 / `7b4cd519c230b3b1f8a37a5dfc9fd61d16da0daddee507ded27c7f6578ae93e7`。

私有 raw bundle 为 `SEMANTIC_Q1_Q2_PRIVATE_RAW.zip`，2,350,851 字节，SHA `215ac9e66fd45925d21526d245015cddfdf503a901ce7bb9ab5f610e12e945f5`，含 574 个 payload 和 1 份 manifest。manifest 为 200,754 字节，SHA `d8a81d6df432370a17421b9dd1da5a76cb66c3ad451be361c8171f4cdd2be6bf`。封存过程逐成员核 SHA 和 ZIP CRC，0 新 model/native 调用。

可按 [ROOT_AUDIT_GUIDE.zh.md](ROOT_AUDIT_GUIDE.zh.md) 从原 bytes、labels、inference 返回和 SQL 独立复算，完全不需要重新执行模型。公开 `RUN_LOOP.py`、`SEMANTIC_HEAD.py` 与 fixture 源是原字节。带 `.redacted` 的源与协议是去私有路径的独立派生表示，不是实际执行字节；保留原执行 pin，不能用公开派生文件 SHA 代替原 identity gate。`PRE_EXECUTION_FREEZE.json` 的 0 执行计数是冻结当时的历史状态，最终计数见本结果。

本次完成的是实际参数修改与真实语义验证之间的工程闭环。下一步若要用它评价有数学依据的新候选，需要事先冻结预测、校准和真实推荐覆盖的联合门，并重新区分已暴露缓存与新数据；本次控制不能承担那一结论。
