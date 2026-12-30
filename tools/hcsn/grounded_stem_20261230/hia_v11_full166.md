# HIA V11 的 Full166 序列复验与单权重干预

[Hepta 固定分支快照](https://github.com/TrillionniumFoundation/Hepta/tree/da1756d9ee9a7b60e6418c8b63ab43edc07a093d) 的 `docs/HIA_HCSN_FULL166_SEQUENCE_V1.md` 标注新版本为 SOURCE_ONLY。此次独立运行了该快照的组装器、Core 校验器和 Python 参考 VM。实际装载的程序使用 `hepta.hia.program.v11` 和 `selfhost_elf` 标签，含 50 个函数、371 个块、4,706 个操作。模块标签没有证明 ELF 编译或链接完成。

## 原仓回归

| 原测试组 | 通过方法数 |
|---|---:|
| Full166 序列 | 17 / 17 |
| 投影、边界和读出 | 10 / 10 |
| 相位缓存与边界 | 10 / 10 |
| State400 更新 | 7 / 7 |
| 有限值非线性函数 | 12 / 12 |

两轮原测试均 56/56 通过，没有跳过、改阈值或替换测试项。方法数包含正常输出、异常拒绝、分配失败、所有权释放和格式边界检查，不等于 56 个独立任务。重放脚本先验证并仅复制 `hia_v11_sources.sha256` 中的 49 个文件到临时目录，再核对所有项目模块的实际加载路径。V9 试验目录未参与。

## 直接编辑与独立数值对照

测试输入为上游 `integration_fixture(3)` 的同一行五维输入重复三次。原检查点为 HCSNQ001，含 198 字节固定头和 166 个 binary64 参数，共 1,526 字节。两个干预各从原始测试参数独立出发，将一个 8 字节参数写为 0.5。另一次从投影编辑后的检查点写回原词。已有的两份训练导出仅用作未改动的数值对照。

原 [Rust 模型](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/cd79f5edd17f6e50c24c00702c6d1b12644d28ad/codex-rs/hepta-neuron/src/hcsn_qvi.rs) 的 18,313 字节源码与 V11 文档指定的 Git blob `2494aed61430e9b3b712dd669d8b1e8de253cc67` 一致。通过 rustc 独立编译原模块与新写的 `hia_v11_reference.rs` 帧适配器。两端读取完全相同的 HCSF011 输入。Rust 直接执行原模型的 decode、encode 和 forward，验证原始检查点往返一致。适配器按 HCSO011 顺序序列化 State400、特征、logits、事件、诊断值和全部逐步轨迹。每组对照包含 32 字节帧头和 1,772 个数值词。

| 检查点 | VM 步数 | 两端首选索引 | VM 与 Rust 全字段最大绝对差 | 不同位型词数 |
|---|---:|---:|---:|---:|
| 原回归参数 | 980,945 | 9 | 2.22e−16 | 56 |
| 读出偏置 156，从 −0.15625 写为 0.5 | 980,945 | 0 | 2.22e−16 | 56 |
| 输入投影 0，从 −0.078125 写为 0.5 | 980,945 | 9 | 2.22e−16 | 60 |
| 恢复原投影 | 980,945 | 9 | 2.22e−16 | 56 |
| 原训练导出 trained_raw | 986,252 | 7 | 8.88e−16 | 96 |
| 原训练导出 trained_anchored_folded | 985,786 | 3 | 8.88e−16 | 122 |

六次 V11 VM 输出均与上游 HIA 字级参考的完整 14,208 字节逐字节一致。Rust 使用平台数学函数，在上述少量词上有舍入差异。六次均满足最大绝对误差 ≤ 2e−11、质量误差 < 1e−12、最小概率 ≥ −2e−14，首选索引一致。每次创建并释放 57 个内部所有者，内部有效载荷峰值 10,144 字节。外部输入、输出、暂存和解释器内存另计。

- 读出偏置 156 只改变第 0 个 logit。其余 1,771 个数值词保持原位型。此处观察的是局部性，改变首选没有正确率含义。
- 输入投影 0 改变 55 个终态词、全部 8 个特征和 10 个 logit、152 个逐步轨迹词。事件与诊断词在该短序列上保持不变。
- 写回原投影后，检查点与完整输出恢复为原始字节。

## 复现

令 `HEPTA_V11` 指向上述 Hepta 快照，`NEURON` 指向固定 hepta-private-ci 的 `codex-rs/hepta-neuron`。用支持 Rust 2024 的 rustc 和 Python 运行。实验版本见 `hia_v11_full166_results.json`。该文件还记录完整模型、输入、输出、Core 摘要、按字段的差异和原测试方法集合摘要。

```bash
src=tools/hcsn/grounded_stem_20261230
python -ISB "$src/hia_v11_full166.py" "$HEPTA_V11" "$NEURON"
```

另做了四步预算实验。使用原测试函数及同一组预算，分别保留和省略轨迹，两次均触发 `E_HIA_BUDGET_STEPS`。如下独立命令复现这两次观测，未并入 56 个原测试计数。

```bash
(
  cd "$HEPTA_V11"
  env -i PATH="$PATH" python -ISB - <<'PY'
import os, sys
sys.path.insert(0, os.getcwd())
from tests.test_hia_hcsn_full166_sequence import (
    SOURCE, assemble_program, integration_fixture, invoke_sequence,
)
from hepta.hia_program_runtime import HIAProgramBudgetExceeded
checked = assemble_program(SOURCE.read_bytes())
model, rows = integration_fixture(4)
for retain in (True, False):
    try:
        invoke_sequence(checked, model, rows, retain)
    except HIAProgramBudgetExceeded as e:
        assert e.code == "steps"
        print(retain, str(e))
    else:
        raise AssertionError("expected the original step cap")
PY
)
```

## 保留限制

原回归调用上限为 1,000,000 个 VM 步、16,384 个内部堆字节、深度 8。四步耗尽只描述本夹具在原测试预算下的行为，不代表 HIA 语义的长度上限。没有放宽预算。后续需要分别验证编译、链接和受限原生执行，以及更长序列的计算资源。本次没有读取新留出集，未覆盖原七族 golden、每份训练导出 1,495 条 80 步样本、部署和设备动作。166 个 binary64 参数与另一路 0.1B–1B 的 F32 权重采用不同的图和协议，本次结果不能用于后者的前向资格。
