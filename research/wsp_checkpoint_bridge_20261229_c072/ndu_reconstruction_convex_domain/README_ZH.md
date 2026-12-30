# 四臂 NDU 缓存输出的凸域诊断

执行后更新：固定单次诊断已经完成，16/16 缓存、1,884,700 个精确括号、68 项原身份前后一致；原作业 durable succeeded / exit 0。8 份 speech 的全部有效点在充分盒域内且括号严格为正，8 份 image 共 18,712 个负括号。完整结果与适用边界见 RESULTS_ZH.md、RESULT.public.json、EXECUTION.public.json 和独立结果审查。未运行模型前向、训练或参数编辑。

以下是保留的执行前准备说明，其中“尚未执行”描述准备时状态，不替代上面的实际终态。

## 执行前准备记录

本包已经完成只读定位与源代码准备，尚未执行科学诊断。原研究提交为 `82655405824dbd8bd56d55fd86ae0d11ae35d849`。这批数据来自图像/语音 HCSN 研究，与 Laya PRICE/ACT 分开。

## 已核实的只读事实

- 四臂 `original_mean`、`original_ndu`、`context_mean`、`context_ndu` 只有 FINAL VAL/TEST × image/speech 的 16 份重建缓存，总计 20,055,024 B。原 artifact manifest 没有 TRAIN 重建；原保存源码只在 final VAL/TEST 评价中保存这些值。
- H 文件身份工具实际核对 16 份缓存、7 份匹配输入文件、原 artifact manifest、source freeze、normalized metadata，共 26 份现存文件，SHA/字节均匹配固定原证据。另核对原 Python 解释器身份及现有虚拟环境配置，没有导入 Torch。
- 五次初始并发 SSH multiplexed session 请求被拒绝，之后仅对这五个已知文件逐件补查，均成功。源路径的两次初始 GitHub 404、一次 metadata 短暂读取失败及成功的定向读取已记录；没有科学重跑。原始只读工具回执保留在 Git 外私有审计目录，公开件不含 SSH 地址。
- `upstream_sources/` 和 `upstream_metadata/` 是固定 Git 原文本的精确副本。只读准备时的一次本地来源检查因按 basename 错选归档旧源码而失败，随后改为完整 relative_path；原复制字节本来就与当前 frozen source 相同，详情见 PREPARATION_HISTORY。

缓存六键、FP64 和形状由固定原保存/验证源码及原 normalized metadata 给出；这一步尚未实际反序列化缓存。下一次诊断必须实际核验，而不能将源码推断当作新缓存解码结果。

## 准备执行的固定范围

三模块为 `diagnose_cached_domain.py`、`cache_io.py`、`cache_math.py`。`INPUTS.declared.json` 固定全部缓存、匹配目标/长度、generation、原 metadata、33 件原源码及解释器身份。`PROTOCOL.declared.public.json` 固定三源码、声明和数学说明。

数学细节见 MATHEMATICS_AND_SCOPE_ZH：有向 binary64 端点经过 Fraction/相邻数校验；每个有效坐标的二阶导括号使用整数精确符号及精确 extrema；饱和边界另列。原图像目标的 F32 除法必须复现并匹配原 normalized SHA。输出只含摘要和预声明逐行统计，不保存私有重建或目标数组。

拟复用已存在的 ROG Python3.12.3/Torch2.9.1+cpu 环境，2 GiB、单 CPU、nice15、外层180秒/内层150秒。准备阶段未运行新 import probe，也未加载当前模型或执行新的前向。运行时的版本、self-cgroup 和原解释器身份不匹配即停止，不安装替代环境或扩资源。

根代理和独立同伴审查批准之前不得派发该诊断。后续即使得到完整结果，也只描述已暴露开发缓存点的充分盒域和标量括号，不能作拟合、选新权重、未见泛化、完整参数凸域、Laya能力或交易收益结论。
