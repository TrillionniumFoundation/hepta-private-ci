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

留出 episode ID 必须与训练及保护样本分离，其特征不会进入求解。ID 不相交
只能检查调用合同；真实效果标签、来源完整性和独立 episode 分区仍需上游
已审核的轨迹适配器提供。已有 UNKNOWN 不能被转换成负标签。

## 验证

本次实际环境为 Python 3.12.16 / NumPy 2.3.5。依赖固定在 requirements.txt。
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

## 冻结请求与 CLI

`tools/propose_edit.py` 读取一个已固定 SHA256 的 JSON 和原 7,952 字节 FP32
读出。请求 schema 为 `hepta.phone-stem.frozen-edit-request.v1`，必填字段是
`schema`、`original_sha256`、`features`、`targets`、`mask`、`protection`、
`training_episode_ids` 和 `validation`；`ridge` 为唯一可选字段。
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
