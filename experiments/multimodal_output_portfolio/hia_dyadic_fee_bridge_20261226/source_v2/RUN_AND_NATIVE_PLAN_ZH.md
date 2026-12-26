# v2 唯一首次资格执行合同

当前仅源码。完整新源须由 root 审查、发布并实际回读；以下是待授权模板，不是已提交作业。v1 的19成员与 HOLD 保留在2058370a7d9030721af097b1528b33890309a006；不得在旧目录或旧身份上替换。

## 1. 数学与实际执行边界

数学接口仍是 hia.exact-exp-to-risk-budget.eta4.v1。exp、原 gate、五 u32 ABI、host50及28个有效请求原字不变。v2 新增实际执行控制合同 hia.exact-exp-to-risk-budget.fresh-native.v2。

本轮只有一个实际 HIA 程序 risk_budget_general。root 明确要求遵守原 fresh-proof loader：同次新 assemble、emit、link、一个 supplied-byte validation的五项义务、一次 sealed/live binding，然后28个新请求。不是调用历史 report 授权 load。旧35义务、1152 native、结构/host拒绝大矩阵和三个mutant都不运行。

原 proof 只固定旧科学事实、Core与独立checker闭包。新object/ELF及其proof subject以本次真实返回为准；执行前不填成旧hash。新 wrapper 只能把 build_one 实际 prove 返回的对象交给原 sealed_load；不会读取历史proof作为加载凭证。字典字段完整本身不是freshness证明，来源是本次顺序调用与原始证据链。

## 2. 已发现保全窗口的最小修复

v1 qualify_bridge_host.save 在保存已完成值前调用check。期限恰在exp完成与保存间到达时，可丢失已付68次除法的完整prefix。该具体HOLD已保留在peer603fe96ca2069ee474b1be9c68f787b454fe1370。

v2仅删除save内这个check；start/compute入场检查保留。ExactRecords.retain亦不在已返回值保存前查期限。host最后两组仍是原固定callback异常，不增矩阵、不声称物理fsync故障测试。真实文件写入依原retention.raw_write的create-only/full-write/fsync/逐字读回。

## 3. 原环境的明确复用

ORIGINAL_ENVIRONMENT_LOCK.json为实际旧226da120…锁，保留55535f4f…原source字段，不重新捕获或改写。outer与child均调用原runtime_identity核CPython、executable、Z3 binding/library、Git、ld、平台和当前job。environment_use记录“新source使用同一已核实际工具链”，与原lock的来源分开。

原capture job与本次job允许不同；outer/child/current before-after必须相同。HEPTA_RUNTIME_JOB_ID只是关联，不是授权。其他所有HEPTA_*名称仍先拒绝，绝不清空或改服务owner。

## 4. 精确待执行CLI

使用正常h受限进程，不raw SSH，不接别人的作业。由root提供实际publication收据和新source MF：

```text
/home/qian-qi/work/ndu-hia-z3-deployment-29c21622-20261225-v1/first_deployment_v1/venv/bin/python -I -B \
  /home/qian-qi/work/ndu-hia-dyadic-fee-bridge-29c21622-20261226-v2/source/execute_bridge_once.py \
  --commit ROOT_ACTUAL_COMMIT \
  --source-manifest FROZEN_V2_SOURCE_MANIFEST_SHA256 \
  --environment-lock /home/qian-qi/work/ndu-hia-dyadic-fee-bridge-29c21622-20261226-v2/source/ORIGINAL_ENVIRONMENT_LOCK.json \
  --environment-sha256 226da12021e4c1fd37bb9191d5530935bb6df0c5bb2390a771f3273fd2b3495f \
  --base-checkout /home/qian-qi/work/ndu-hia-efc259-clean-29c21622-20261225-v2/Hepta \
  --publication ROOT_ACTUAL_PUBLICATION_PATH \
  --publication-sha256 ROOT_ACTUAL_PUBLICATION_SHA256 \
  --output /home/qian-qi/work/ndu-hia-dyadic-fee-bridge-29c21622-20261226-v2/first_qualification_v2
```

这些大写项不是可执行默认值。正常h：稳定key ndu-hia-dyadic-fee-bridge-v2-first-29c21622-20261226、420s、5GiB、1CPU、nice15。线程环境 OMP_NUM_THREADS/OPENBLAS_NUM_THREADS/MKL_NUM_THREADS/NUMEXPR_NUM_THREADS=1，PYTHONDONTWRITEBYTECODE=1。解释器不带-S，因为继承实际Z3 venv。输出目录存在立即停，不换名重试。

实际publication JSON的schema为 hia.exp-fee-bridge.actual-publication.v2；包含实际commit/tree/source_manifest_sha256、remote_files_verified=true，以及与SOURCE_MANIFEST.files完全相同的相对路径到bytes/SHA字典。此文不生成任何假passed或假Git回执。

## 5. 固定工作与资源

host50：28个正请求、12输入拒绝、4fee字面量、4wire拒绝、2callback故障。成功计划42次prepare尝试、28返回、29完整exp、1972定向除法、928series steps、119新量化行；另28 host独立比较各4重建除法。native阶段复用28保存请求，不再exp，再做28实际native及28独立比较，各4重建除法。

独立proof1次、必须5项全满足；compile1、显式emit1及compile内部emit1，合计2。一般实际CPU/wall包含所有Fraction/gcd/序列化/I/O；named counters不是全部机器指令。

沿用已审原资源：child cooperative290s、outer wait300s受entry360s余量约束、CPU280/290s、AS4GiB、单文件32MiB、NOFILE128；source snapshot512MiB/单成员64MiB。Store science admission900MiB、默认proof reserve100MiB；新增exact记录最多1024项、单项1MiB、总16MiB，均属于同science额度。原件1500MiB、ZIP1536MiB，最少4GiB磁盘余量。父归档没有硬实时保证，正常h上限420s保持；失败原件可能不完整时必须明示。

完整Hepta4515原tracked文件逐Git blob核字后复制到新output/hepta，再叠两份原已审overlay。该目录与root科学commit不是整个宿主Git head，不修改原checkout。

## 6. 成功、拒绝与原件

native值0是合法预算拒绝，可与参考一致通过“对照”；它不证明真实门失败。1只在所有量化/来源假设成立时给保守门保证；不等于部署许可。有效本矩阵不应有2，任何不符、proof unknown/refuted、超界或保全失败均停本版本。

每个实际native原返回先保存native/NNNN.json，再进入passive compare；期限在两者间耗尽时原返回仍留存。attempted、计算returned、retained独立计数。已知返回未保存不能宣称完整；未知保持未知，不从计划推0或28。

host的精确大整数/Fraction原件用typed records，HOST_RESULT.exact.json保留全50；真实proof/query/object/ELF/live binding/28 native原字、CHECKER前后、完整依赖、source、publication和environment都入完整原档。最终exact index、job观察、journal、PROCESS、manifest各自尝试；outer要求child exit0、完整实际计数、无failure或finalization error、逐成员SHA/CRC和完整归档后才passed。整个外层失败不得由inner RESULT替代。

## 7. 未覆盖能力

这是Python整数fee生产者到有限HIA整数门的资格。没有HIA128/512bit exp、F32/F64张量、400状态物理推进、可见law认证、promise所有权或NDU收益/性能结论。任意F64概率不能无证压进d<=256；本轮不做这种压缩。新服务profile/adoption/模型与银行读取均为0。
