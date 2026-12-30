# 研究目录单元测试清单与复跑

本次固定研究分支到 `59781dd9d513a13688818a9e0c6b1009ddbeab9d`。在其隔离副本增加 [测试注册入口](test_research_discovery.py) 和 [标准库核验脚本](check_unittest_inventory.py)。三次运行的 [逐项清单](unittest_inventory.tsv) 与 [摘要](unittest_summary.json) 字节一致。其余两次的仓库版本为 `fb7717964b14a6e7ae014d71649300929689e250` 和 `32440621a6fd19bfbc324394ede043045c1e76d7`。

## 结果

| 范围 | 通过 | 失败、错误、跳过 |
|---|---:|---:|
| 原有 `test*.py` 中的 TestCase 方法 | 322 | 0 |
| 其余 11 个模块中的 TestCase 方法 | 67 | 0 |
| 注册的独立函数 | 4 | 0 |
| 单独进程内的 V11 上游方法 | 56 | 0 |
| 合计 | 449 | 0 |

项目自身有 393 项。上游 56 项单列，未把调度这 56 项的 `hia_v11_full166.test_upstream` 再加一次。用标准库的语法树枚举本目录中直接继承 TestCase 或 IsolatedAsyncioTestCase 的类和测试方法，并核对实际成功返回的 ID 及重数。遇到失败、跳过、意外成功、重复或漏项，脚本退出且不写通过清单。语法树比较适用于本版本的类定义形式，不能保证发现将来通过运行时代码动态生成的方法。

`test_hia_action.py` 的 SHA-256 为 `4958292c6aee1a36c07974132dc1cffc064ceafe5dfaf2e76c0beccc6495d0e3`。本目录原有清单无该文件名或哈希的显式锁定记录。保留原件，只从新模块的 `load_tests` 注册。其余三个函数为 `compact_check.test_fields`、`mobile_next_nl_test.tests` 和 `mobile_next_nlx_test.examples`。最后一项会执行自身的 `proof`，没有读取盲题或调用其外部回放入口。

## 复现

在仓库根使用 Linux x86-64 和 Python 3.14.4。脚本自身只用标准库，被测模块要求原有项目依赖。本次使用 NumPy 2.6.0、SciPy 1.18.1、PyArrow 27.0.0、Pillow 13.0.0、openpyxl 3.1.5、Playwright 1.66.1、threadpoolctl 3.8.0 和 g++。未操作真实设备。若用稀疏检出，包含 `tools/hcsn`、`tools/parameter_field` 与 `research/hcsn_foundation_20261227/hia`。

预设以下变量。所有依赖都可保留在独立目录。

- `VM` 指向 Hepta `809f3523b585a33f2229db941de052cce9b35be8`，匹配 `hia-vm-sources.sha256` 的 26 项。
- `V11` 指向 Hepta `da1756d9ee9a7b60e6418c8b63ab43edc07a093d`，用 `hia_v11_sources.sha256` 的 49 项。V11 在单独的 `-ISB` 解释器内运行。
- `HCSN_WEIGHTS` 指向包含 `0.1B` 子目录的母体根目录，按 [母体说明](desktop_expand.md) 准备。
- `ORGAN_OUT_TTS` 指向 [语音与字体说明](organ_out_report.md) 中经核验的 espeakng-loader 0.2.4 的 espeakng_loader 目录。使用该文档固定的两种 Noto Sans CJK 字体和 364 个语音库文件。测试仅在内存中校验接收状态。
- `EXTRA` 可以指向独立依赖目录。如已通过当前解释器提供全部依赖，则可不设置。
- `OUT` 为尚不存在的输出目录。

```bash
src=tools/hcsn/grounded_stem_20261230
pkg=tools.hcsn.grounded_stem_20261230
export PYTHONPATH="$PWD/$src:$VM:$PWD${EXTRA:+:$EXTRA}"
export HEPTA_REPO_ROOT="$PWD" HCSN_WEIGHTS ORGAN_OUT_TTS
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python3.14 -sB -m "$pkg.check_unittest_inventory" --v11 "$V11" --output "$OUT"
cmp "$OUT/unittest_inventory.tsv" "$src/unittest_inventory.tsv"
cmp "$OUT/unittest_summary.json" "$src/unittest_summary.json"
```

清单 SHA-256 为 `aef7bb932f92de97c16f87b5a4daad568121811d986b349b4c4b32c0cecb758f`。未存放个人目录、原始日志、录音或语料。只执行本项目单元检查及其指定的 V11 上游方法。需要外部实测记录的验证命令、整套浏览器回放、整机设备任务和模型质量对照不属于该分母。单测通过不能推出真实任务正确率。
