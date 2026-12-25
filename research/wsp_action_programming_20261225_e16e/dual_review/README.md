# risk159 独立 dual_witness 核验器

本目录只提供可发布的源码、理论、聚合验证结果与版本谱系。核验器不调用求解器，不导入研究项目源码，不执行 teacher DP、模型前向、训练、PMF 或采样。

## 使用方式

需要 Python 3.10 或更新版本、NumPy，以及支持 `resource` 和 `signal` 的 POSIX 环境。实际验证的 NumPy 版本与 CPU 成本记录在 `VERIFICATION.json` 中。

```sh
python3 -B verify_dual_witness.py \
  --reference private-inputs/reference.json \
  --constraints private-inputs/constraints/CONSTRAINTS.private.npz \
  --review-result private-inputs/dual_witness.json \
  --output validation.json
```

四个参数均必填：

| 参数 | 内容 |
|---|---|
| `--reference` | 原 risk159 参考目录，或包含五个路径字段的私有清单。清单示例见 `reference.example.json`；相对路径以清单所在目录为基准。 |
| `--constraints` | 私有 NPZ 文件或其目录；同目录必须保留原 `AUDIT.json`。 |
| `--review-result` | 原私有 `dual_witness.json`，schema 为 `independent-dual-witness-recheck-v1`，包含两份已保存的非负乘子和精确下界。 |
| `--output` | 新建的聚合 JSON 文件；已存在时拒绝覆盖。输出不包含原始行、状态编号、特征、参数、乘子向量或输入绝对路径。 |

路径清单只改变输入文件的定位方式，不改变科学协议字节或原内容身份。因此，搬移已授权私有材料时，无需修改原协议中保留的历史路径。目录模式兼容材料仍位于原位置的情况。

## 固定内容与交叉绑定

科学协议固定为 SHA256 `d4614bd44dfef980d168f26dac99e2c5ce0b63cf0618ff9917ff99ce12e20cbe`，评价协议固定为 SHA256 `816261dec454f0d3075a65a6de8f7b76c685d13515d300745ec61356c85796bc`。

核验内容包括：

- 评价协议与科学协议的对应关系、准备结果和 dataset 的原内容身份。
- case、prepared、saved 的名称一致；saved 的 world/features 与 case 完全一致；prepared 的 targets/audit 与 saved 对应字段一致。
- 固定 teacher 动作的完整形式支持，保留零概率边及精确费用身份。
- 支持域矩阵、浮点 RHS、世界平衡权重的逐字重建。
- 弱闭包与强 margin 两份见证的精确整数累加、原下界逐项相等，以及各自的半径排除。
- 全状态、teacher 支持、root 三个独立域的消融别名检查；明确假设下的 F64 误差预算。

每次运行设置 33 CPU 秒软限额、36 CPU 秒硬限额和 60 秒墙钟限额。失败输出只保留异常类别与固定错误标识，避免把私有路径带入公开聚合结果。

## 发布边界与谱系

`PUBLICATION_MANIFEST.json` 是本目录的白名单。`LINEAGE.json` 记录原私有运行源码、第一次便携化验证、协议绑定修订及最终执行身份；原始运行文件保留在私有证据中，没有覆盖。

原 `RESULT.json`、原 `dual_witness.json`、私有路径清单、NPZ、checkpoint、行情、原始状态/激活、乘子和设备路径均不属于 public 文件。公开的哈希只标识证据，不能替代私有材料或实际计算后端的资格证明。
