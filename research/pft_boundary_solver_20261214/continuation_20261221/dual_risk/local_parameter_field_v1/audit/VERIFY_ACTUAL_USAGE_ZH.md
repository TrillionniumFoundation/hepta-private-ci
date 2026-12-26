# 局部参数场独立实际复核器

入口为 verify_actual.py，依赖同目录 verification_records.py、verification_math.py、verification_observations.py、verification_execution.py；只用 Python 标准库和 NumPy。没有模型、tokenizer、拟合器、执行 runner 或原 field 导入。

## 使用条件与命令

须先等正式实际执行终结、父状态复验完成并收齐公开白名单；执行方在 OUT 目录生成 PUBLIC_ARTIFACTS.json，其 SHA 必须由独立下载/文件校验取得。不得以本复核器读取尚在变化的输出。

在 dual_risk 目录运行如下命令；把 OUT 与 PUBLIC_MANIFEST_SHA 替换为已经核验的正式目录和 SHA：

```bash
python -B local_parameter_field_v1/audit/verify_actual.py \
  --study-root . \
  --candidate-dir local_parameter_field_v1/cloud_fit_v1/run_v1 \
  --manifest local_parameter_field_v1/actual_v1/MANIFEST.json \
  --expected-manifest-sha256 a1568e825cadb79e7324d4094e5864a430d26d24a6a25b55266cab365ca70dba \
  --artifacts OUT \
  --expected-public-artifacts-sha256 PUBLIC_MANIFEST_SHA \
  --results-name RESULTS.json \
  --output local_parameter_field_v1/audit/actual_review_v1/REVIEW.json
```

公开投影若名为 PUBLIC_RESULTS.json，用显式 --results-name PUBLIC_RESULTS.json；输出路径须不存在，程序拒绝覆盖旧回执。只用结果中的相对文件记录，没有私有主机路径。

exit 0 表示复核完成且证据一致性检查全过；科学成功由 independent_scientific_success 另行给出。即使实际科学门失败，也可以有一致且完整的复核。检查数量以新回执为准，不沿用旧实验的 1112、1597 或候选 210 项。

## 核验范围

- 冻结 manifest、源文件、旧输入、候选、完整公开白名单文件及 NPZ 每个数组的形状、dtype 和原始字节 SHA；复核结束后再次校验其字节。
- 六个质量面板、teacher path、baseline 和 field 的真实 autoregressive prefix。真实标签不在可写集合时，保留其冻结真标签 logit；完整词表 logZ、NLL、forward KL、token-ID 平局和 top1 均独立重算。
- 33 个原型的实际几何、严格支持边界、唯一活跃单元、门值和修正；实际 F32 输出必须逐字节等于以保存修正执行指定加法和舍入后的结果。独立 F64 求和重算也报告误差和最终 F32 位型比较；此项没有对所有输入的区间误差包围。
- 零门可写列逐字节保持；全零面板还比较完整父/候选数组 SHA。混合面板未保存每个冻结原 logit，完整冻结列和零门全词表保持依赖执行记录的完整数组比较、重建和 SHA；不夸大压缩证据的独立性。
- 不重新分词第三段。检验已保存固定 offset、token 范围、语料/tokenizer 身份、250 个既有 context 和 64 个第三 context 的精确重复。这不证明语义独立或总体分布泛化。
- 父 tensor、backbone、head、module route、hooks 和梯度元数据及执行后源/输入/候选/模型/语料复验；真实生成长度 Lb、Lf 下的逐阶段 head/backbone、输入行和 token、field 次数/行数、wall/CPU/RSS。
- 科学门直接用原阈值 .95、1e-5、2e-5、0、2.5e-5 与 .01，数值交叉检查容差不改变任何门。基于旧有限面板的局部函数族成功不等价于旧共享 head 问题或全模型权重逆解。

## 准备证据

ACTUAL_VERIFIER_SOURCE_MANIFEST.json 绑定五源、冻结实际 manifest 和审阅文档。ACTUAL_VERIFIER_PREPARATION_CHECKS.json 是一次无模型准备检查：五源 AST/import；Lb=3、Lf=33 的计数与单个 head count 篡改拒绝。核心数学原先的三组合成检查见 PREPARATION_CHECKS.json。没有追加真实拟合、模型或第三段读取。
