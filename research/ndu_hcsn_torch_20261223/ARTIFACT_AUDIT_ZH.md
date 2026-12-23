# Torch 资格原始产物的独立审阅接口

`audit_torch_artifact.py`、四个 `torch_audit_*.py` 辅助模块和
`TORCH_ARTIFACT_AUDIT_PROTOCOL.json` 组成六文件审计闭包。
`TORCH_AUDIT_SOURCE_MANIFEST.json` 给出完整字节数和 SHA256。
这些文件在任何 Torch 资格结果出现前编写，已完成 root 与独立 peer 的源码审阅。
冻结闭包 SHA256 为 `8782f890bfe93f414b9845d8d58a88784bf98d71acd3f7c33e35bf2de7fb8c3f`；
当前尚未执行读取器或 Torch 科学资格，源码审阅不代表数值结果已经通过。

## 输入与运行

审计器只使用 Python 标准库，不导入 Torch、NumPy、候选或原物理模型，
不执行 forward、backward、训练或模型选择，也不解压覆盖输入。

```bash
python audit_torch_artifact.py \
  --archive /absolute/path/torch_scientific_results.zip \
  --sha256 EXACT_TORCH_SCIENTIFIC_ZIP_SHA256 \
  --training-archive /absolute/path/hcsn_three_arm_results.zip \
  --original-archive /absolute/path/confirmation_results.zip \
  --vjp-audit-sha256 EXACT_APPROVED_VJP_AUDIT_RECEIPT_SHA256 \
  --audit-source-manifest-sha256 EXACT_TORCH_AUDIT_SOURCE_MANIFEST_SHA256 \
  --output /absolute/path/new_audit_directory
```

训练 ZIP 固定为 `f369c7e1c82fbb8168579fc35c79149ca24704c7b5c7a4d6997004027957f87f`，
原输入 ZIP 固定为 `fb65bafe5905fddebe487cb5bf810bef3347a7f9381cd57ebefc4b0bec7f6264`。
VJP 前置回执必须是实际独立审计通过的回执；首轮原包丢失后重建的 witness 不能替代它。
Torch 原 ZIP SHA 与审计闭包 SHA 由运行授权方另行提供。
输出目录必须不存在；退出码 0 表示全部门槛通过，1 表示失败。

## 独立复算范围

读取器核对完整 ZIP、每份 manifest、冻结的 22 文件科学闭包、两个原始输入、
全部 checkpoint 和 493 份 NPZ 的每个 NPY 字段。标量保持零维形状；
dtype、shape 和 word hash 均按原始字节核对，非法输入中的非有限值也不跳过。
原数据只解码训练 `x/id`，不读取标签、目标或 held-out 数组。

逐元素重算 96 组保存的标量参考与 Torch 候选对照，使用原定 F64/F32 阈值。
336 个坐标的 1,344 个 stencil 目标值由保存的 latent 与 cotangent 独立点积核对，
再从已核原始 F64 scalar 重建两档中心差分、Richardson 与误差判据。
独立求和的舍入容限与科学差分阈值分别事先固定；不把重算求和末位差除以步长。

20 项结构记录中，行隔离、梯度线性、保存结果一致性、投影裁剪算术及版本操作前后的
可见数值由数组复算。35 项非法输入记录中，保存的形状、dtype、非有限值和参数越界
条件逐项核对。全部计划 case 必须被消费，不接受缺失或额外索引项。

## 证据边界与失败保留

实际图复用、梯度是否缺席、version counter 拒绝、二阶求导拒绝、设备与 engine 绑定，
以及实际依赖和线程状态属于生产者保存的语义证据；本审计器不宣称独立重演这些操作。
编码器矩阵乘法与物理轨迹也不重放。保存的 preactivation、hidden、输入和 checkpoint
绑定原字节，并核对 `tanh` 关系。small-series 物理分类不重算，但保存的完整分支标签、
边界几何和各 stencil 的标签一致性仍全部核对。
FD baseline 的 candidate latent 仅核布局、有限性和原字节；不把它描述为另一次
reference/candidate 比较。两者的数值对照在预定的 96 个 numerical case 中逐项复算。

每次运行生成 `summary.json` 与 `case_results.csv`。失败时保存阶段、异常和已有结论，
原 ZIP 不改写。预期数量与实际完成数量分列，未完成项不会计为通过。
只有独立数组门槛与原生产者完整资格记录都通过，最终结果才是 PASS。
