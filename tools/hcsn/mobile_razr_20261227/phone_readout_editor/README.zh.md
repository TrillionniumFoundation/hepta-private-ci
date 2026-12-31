# 手机读出多样本保护编辑候选

正式源码位置为 `tools/hcsn/mobile_razr_20261227/phone_readout_editor/`。
本编辑器将原每头最多两个监督样本的求解限制扩展到现有总量上限内的
512 个特征行，保留 28×71 FP32 读出布局、三种可训练动作头、receipt
与 unknown 列约束。它是 HOST 数值编辑器，不修改手机部署或运行状态。

固定来源为 hepta-private-ci 的
`6e9f04f982ded2696281fae86627946d45a00d6f`，原文件
`candidates/020/renewal_phone_readout/masked-readout-r2/source/masked_readout.py`
的 Git blob 为 `0eceabe0e5aece16791ff74c8290a9e9110c548c`。
原 R2 源码、历史权重和真实轨迹记录保持原字节。本候选单独发布，
没有修改 R2 中固定源码摘要的历史复现入口。

## 数值方法

保护点先按原三遍 MGS 构造行空间，监督特征和候选增量投影到其正交补。
每头一、两个目标继续执行原算术路径；三个以上目标使用薄 SVD 求解
正则最小二乘，直接计算 V diag(s/(s²+lambda)) Uᵀ r，避免构造正规方程。
报告记录完整奇异值、数值秩、剩余自由维度、条件数范围和 NumPy 版本。
谱报告的秩阈值不用于截掉 ridge 求解中的小奇异值。

低层 `masked_edit` 仍返回提议与数值报告。新入口 `checked_edit.propose_edit`
只在原 FP32 拟合和保护误差门、独立留出动作 score/margin 门、留出分数
保持门全部满足时返回候选字节；拒绝时返回传入的原始 `bytes`，且从不写文件。
这提供写回前的拒绝语义，没有执行部署回滚。

v2 增加必须在拟合前冻结的 `max_stored_update_norm`。编辑器从最终 7,952 字节
FP32 候选重新解包，对候选减原始 FP32 权重的全部 1,988 个元素计算 L2 范数。
实际存储字节的范数必须有限且不大于预算；精确边界允许，FP64 提议在预算内
但 FP32 舍入后超限也拒绝。没有缺省无限预算，bool、零、负值和非有限预算
均拒绝。拒绝时纯函数仍返回原始 bytes，CLI 不创建候选。

这同步了 main `704586985798ce8d989f6f45a8a1e1dfe78b6246` 的实际存储值检查原则。
本工具此前没有 max-norm 合同，因此这是明确的新合同，而非宣称修复已存在的
限额绕过。底层 masked_readout.py、原一／两目标算术路径、冻结 R2 源码和旧权重
均保持原字节；没有把该测试当作真实手机训练或模型部署。

留出 episode ID 必须与训练及保护样本分离，其特征不会进入求解。ID 不相交
只能检查调用合同；真实效果标签、来源完整性和独立 episode 分区仍需上游
已审核的轨迹适配器提供。已有 UNKNOWN 不能被转换成负标签。

## 验证

当前 stored-F32 预算 v2 的实际环境为 Python 3.14.4 / NumPy 2.4.1，依赖固定在 requirements.txt。
旧 QUALIFICATION.json 及历史 qualification/ 记录保持原字节，只证明其原源码与环境；
本次新增合同的结果见 QUALIFICATION-budget-v2.json 与 qualification/stored-budget-v2.json。
从正式源码目录安装依赖并执行全部测试：

```sh
python3 -m pip install -r requirements.txt
OPENBLAS_NUM_THREADS=1 python3 -m unittest discover -s tests -v
```

原 R2 对照默认读取同一个 mobile 目录下的
`candidates/020/renewal_phone_readout/masked-readout-r2/source/masked_readout.py`。
隔离读取数值测试时，可使用 `tests/test_multi_example_edit.py --baseline PATH`
明确指定同一 Git blob 的源文件。

测试覆盖三目标和 96 目标、秩亏可行目标、冲突目标、保护容量耗尽、FP32
舍入后的保护泄漏与不可表示权重、留出 veto、episode 重叠、原字节保持和
原一／两目标输出字节兼容。另一条增广最小二乘路径独立核对 SVD 增量。
CLI 测试另以真实子进程检查接受、拒绝、原文件保护、已有输出和摘要不匹配。
当前共 27 个独立测试，无重复 discovery、无跳过；新增 5 个预算回归覆盖
FP64/F32 边界差异、精确边界、非法预算、实际 CLI 超限拒绝和缺少预算拒绝。
重复 JSON key 的原拒绝检查继续运行。可运行 `python3 qualify_budget.py` 生成
当前源码摘要绑定的 HOST 结果；所有测试数据均为明确构造的合成样本。

## 冻结请求与 CLI

`tools/propose_edit.py` 读取一个已固定 SHA256 的 JSON 和原 7,952 字节 FP32
读出。请求 schema 为 `hepta.phone-stem.frozen-edit-request.v2`，必填字段是
`schema`、`original_sha256`、`features`、`targets`、`mask`、`protection`、
`training_episode_ids`、`validation` 和正有限数 `max_stored_update_norm`；`ridge` 为唯一可选字段。
这些数值字段与 `checked_edit.propose_edit` 一致。JSON 重复 key、非有限常数、
未知字段、错误输入摘要均被拒绝。

每个 validation 元素含 `episode_id`、71 维 `features`、`expected_head`、
`candidate_heads`、`minimum_score`、正的 `minimum_margin` 和 `protected_heads`。
这些约束应在求解前固定；留出输入不会被传给拟合器。

```sh
python3 tools/propose_edit.py \
  --request frozen-request.json --request-sha256 SHA256_OF_FROZEN_REQUEST \
  --original current-readout.f32le \
  --candidate proposed-readout.f32le --report proposal-report.json
```

两个输入和两个输出路径必须不同。CLI 先以排他方式保留报告输出；仅在
数值与留出检查均接受后，才将完整临时文件排他链接为新的候选输出，随后
删除临时名称。已有候选或报告都不会被覆盖。拒绝时只写报告，不生成候选。
这依赖输出文件系统支持同目录硬链接；不支持时明确报告输出失败。
退出码 0 为已创建候选，2 为请求或候选被拒绝，3 为路径或输出错误。
原读出从不写入；CLI 不激活模型。报告绑定输入、原权重和候选摘要。
如果候选完整发布后临时名称因文件系统错误无法删除，CLI 返回 3，报告仍
如实记录 `candidate_written=true`、候选摘要和残留临时路径。此时提议已通过
数值检查，但输出清理没有完成；它不同于返回 2 且不生成候选的数值拒绝。

全部新测试使用明确构造的合成数值样本；它们没有增加真实训练 episode，
没有复跑私有手机轨迹，也不支持泛化、foundation、RSI 或 App 成功声明。
所有报告继续设置 `business_adoption_allowed=false`。真机 GPU/NPU 前向、
状态事务和闭环任务必须另行完成后才能考虑部署。
