# 原始 D8 Colab 产物独立审计绑定（执行前冻结）

本附件仅为已有离线审计器换回最初冻结的 Colab D8 产物合同。原 RTX4060/D8L1 审计器及其四项正常输入资格保持不变；所有三次桌面准备失败和累积成本仍保留。本变体不修改 212642 字节科学源、唯一 E3 候选、八组顺序、评分、预算或失败门，不执行模型、编辑器、DAG、训练或网络。

## 精确输入与既有证明

完整原始 CONFIG_D8_FROZEN.json 为 100999 B / de51a96717f056341f8de1d815f9021fa25c084612fab49ed879c070ea5a4119。两个配置参数都绑定此原件；不存在桌面 READY 注入。六份 worker 源及八份科学输入从配置逐字验证。唯一候选 7f03680a…d817c、原程序 f3958eaf…dd2c、父支持 28ee975e…fb28 均未变。

静态 AST 对比证明 normalize、scores、prompt、exact_budget、differences、source_zip、words、manifests、generations、wikitext、restoration、factorial 与旧审计器相同。旧四项正常输入资格只覆盖其实际测试的纯逻辑，不能冒称本变体云端集成资格。没有重跑旧测试，没有读取新的目标结果或封存的 C 质量。

## 云端准备成本与环境

DOWNLOADS.jsonl 必须有十个固定对象各一 BEGIN/RETURN、顺序及来源一致、每项单尝试、无重试、完整大小/固定摘要一致，总对象载荷 1000340605 B。该数不含 PyPI、重定向线路字节、控制器和历史编辑器开销。

INSTALL.json 与 PIP_REPORT.json 必须证实一次私有 target 的五包隔离安装：固定 --no-deps、--no-cache-dir、官方 PyPI、自动重试 0、五个精确版本、官方 wheel URL 和完整 SHA256，provider Torch/NumPy 未替换。记录实际 pip 版本、是否有 --resume-retries 0；该条件分支的版本比较由已固定 public_support.py 身份约束，审计器不重新实现 packaging.Version。逐项保留 pip wall、supervisor CPU、waited-child CPU。supervisor CPU 属于 worker own CPU，不能重复相加；pip child CPU 另列；外层 waited-child CPU 已含 pip 时同样避免重复。pip HTTP/线路/实际 wheel 传输字节未被原程序测量，如实未知。

实际 Torch 2.14.1+cu130、CUDA 13.0、NumPy 2.4.6、T4 至少 10 GiB、F32、SDPA、确定性、线程 1/1、TF32 关闭及下载前版本门必须符合原合同。cuDNN/compute capability 保留观察值，不添加原协议不存在的数值门。观察内存界仍为 host 12 GiB、GPU allocated 10 GiB/reserved 12 GiB；不能沿用桌面 4/5 GiB。

## 完整证据与数值复算

仅在正常 collect/release 后，32 个实际产物名称、每个完整字节和 OUTPUT_INDEX 逐件一致时才可完成审计。missing marker 不算原始科学输出。18 次完整参数测量、每臂支持外原值测量、24 个原字快照、全部 3762 行生成、192 个 PPL 窗口、最多 1248 次前向、最后恢复的 114 行逐 token/string 相同必须闭合。审计使用留存全模型摘要，不声称重新持有完整模型张量或重新做目标测量。

全部八组和三套固定分数逐项报告，并从保存逐行结果求全部七个非空 Möbius 系数。PPL 非线性及保存浮点损失的精确有理表示边界沿用旧说明。不能挑最好组、修补候选、改写原 B 失败或声称新盲测。

## 唯一有限执行提案

本地 stdlib 审计上限 CPU 40/41 秒、wall 检查 45 秒、地址空间 512 MiB、单输出 4 MiB；输出目录 create-only。先审源码及实际产物身份，再调用一次。完整科学产物尚未到达，当前本变体完整审计执行为 0。若审计失败保留完整失败，不静默修改结果或自动重跑。
