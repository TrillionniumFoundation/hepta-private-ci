# 原字核验与复核入口

完整私包位于 `PRIVATE_ARCHIVE_RECEIPT.json` 的固定 ROG 路径。全包长度 1,097,597 B，SHA256 为 `603cc8917310044d2ac40359bc33697b053724edf4fc2896abb8afc8ebab78d3`。它包含 153 个逻辑文件、126 个去重内容对象以及 `BUNDLE_MANIFEST.json`；全部内容已在打包事件中完整读回并核 CRC。

先验证整包 SHA，再读取清单中每个逻辑角色的 `object`。每个对象必须同时满足清单的长度和 SHA；不要根据本地相似文件名或旧临时路径猜测输入。原 normalized CSR 的四个逻辑名是 `original_matrix/CSR_DATA.f64le`、`CSR_COLUMNS.i32le`、`CSR_ROWPTR.i32le`、`BOUNDS.f64le`。原乘子是 `event/actual_once/LAMBDA.f64le`，完整原核验是 `event/actual_once/EXACT_WITNESS.json`。

纯精确核验不需要 NumPy、SciPy、GPU、模型 checkpoint、H48、world、训练标签或独立 law。在新的隔离复核目录中，按清单提取 `event/interval_farkas.py` 与 `event/exact_budget.py`；逐字核对其固定 SHA 后，可调用：

```python
from interval_farkas import decode_csr, verify
from exact_budget import ExactBudget

matrix = decode_csr(data_bytes, column_bytes, rowptr_bytes, bound_bytes,
                    rows=4569, columns=147)
budget = ExactBudget(operations=8_000_000, cpu_seconds=40, wall_seconds=45)
answer = verify(matrix, original_lambda_bytes, budget)
```

上述字节均须从已核固定清单取出；这里的名称是调用接口示意，不是一个已额外运行的实验。检查 `answer['verified']`、精确 δ、乘子精确和、147 个加权列下界、正乘子/访问非零数与原 witness 一致。计时字段会因复核环境而不同，不应逐字要求它们相同。新复核应另记自身资源与来源，不重放原已经完成的一次性 H key。

从对偶 LP 重新求提案是另一件事：它需要已固定 NumPy 2.3.5、SciPy 1.16.3、完整源码与本地共享库 profile，且可能不保证取得相同数值乘子。原包保存了完整 profile、参数、警告、调用结果和原 λ，因此验证本次结论无需再求一个 LP。

`margin_free/run_once.py` 是独立保存结果判读源码。其实际原合同绑定当前原字路径；迁移至另一主机时应明确另立只读复核协议，不能改写已经冻结的原合同并宣称仍是同一次事件。该判据仅需原 δ、未改写的 λ 和事前理论，不读取 CSR 或重新求解。

所有恢复和复核仍依赖原生成器的正确舍入/零下溢来源前提。单独核对 CSR 与 λ 能验证保存区间见证，并不能从这些字节凭空恢复未包含的原 H48/世界输入。它们的原完整依赖链由此前教师盒阶段的固定 manifest/归档和提交 `2d428fda88c86262d96352782bb1c78e5be60d4b` 绑定。

Library 当前配额已满，未进行本包上传，也未删除旧文件。此保存状态必须和 Git 公共文本完整发布、ROG 完整私包存续分开陈述。
