# 两假设读出的直接二进制交付

[父头](fast_prior.safetensors) 和 [子头](belief_pair.safetensors) 各 280 字节。张量名 gate，形状 [2,26]，小端 F32。每行前 24 列按 [原读出](../DIRECT24_PLAN_ZH.md) 顺序，后两列是 [两假设的归一化有符号质量](BELIEF_ZH.md)，假设顺序为 0、6。文件仅为读出层。还需原细胞产生的观测特征、两假设质量和 [门程序](gate_readout.py)。两行分数之差为第 2 行减第 1 行。父头后两项为零。

## 实际写入与撤回

控制器端的原生发布操作返回仅 Linux 可用。本次实际实现在 ROG Linux 用 [独立 Rust 程序](store_head.rs) 构造候选，rustc 1.100.0 (0ef1bc386 2026-11-09)，另用 [SafeTensors 官方读取器](https://github.com/safetensors/safetensors) 的 Python 接口 0.6.2 逐字节验证三份文件。没有调用线上激活。父文件从正式父权重构建。32 项存储差异中数值变化 12 项，另有 20 项只改变零的符号。补丁按小端保存，依次是元素序号 1 字节、原数值 4 字节、新数值 4 字节。[回执](store_check.json) 含完整十六进制补丁与整文件摘要。逆向恢复后与父本完全相同。重复位置、原值不符、位置越界、非有限替换及截短输入均拒绝且未生成新文件。工具只接受声明的规范头，命令行调用方负责核对整份输入身份。

## 数值复测

384 行训练特征转 F32 后按列顺序逐次累加。Rust 与 NumPy 逐项 F32 对照字节相同。相对 F64 参考，路由差异 0，决策差异 0，最大绝对分数差 4.15734e-8。固定 354 条中违反边际 0，最小超额 9.99851e-6。静态仍为 114/128。这是单独的 F32 存储和前向试验。比较环节在 F64 进行，未对整个 524,288 对每组的面板给出 F32 资格。

## 复现

依赖 [信念读出重放说明](BELIEF_ZH.md) 和 rustc。在本目录运行以下 Python，输出必须为新目录。不要把本目录设为输出。

~~~python
from pathlib import Path
from store_check import run
d=Path("storage_run")
d.mkdir()
run(d,Path(".."),Path("inputs"),Path("subset_train.json"))
~~~
