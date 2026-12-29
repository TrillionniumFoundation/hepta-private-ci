# 299 九个测试和应用目标的声明与分析

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > bazel299tests.zip
echo "b048bed8200f604a2aeafea60bf4222e74944b73a67459ec9f59812c6f451c5a  bazel299tests.zip" | sha256sum -c -
~~~

# 联合树 299 的实际测试声明与程序依赖

[已验证] 在 ROG 上以 Bazel 9.2.0 运行两次独立的 aquery，均以 `--lockfile_mode=error` 和 1 个作业完成。第一组覆盖 5 个 Rust 单元测试目标，第二组覆盖含 B04 普通请求测试在内的 4 个上层目标。两个查询合计执行 0 个构建或测试动作。所有数字来自同一私仓树 `2a16934a1858beaec3a866a0193c14d663d655be`，对应 `8b55e4b7b6cce47fc5825d29f8b66f8d045d5183`。使用独立主盘目录和 Bazel 输出基目录，同期另有独立四库构建和 Cargo 工作。设置 1 个逻辑 CPU、nice +17，保持生产关闭。

[已验证] 逐个比对新增、移除和复用的声明路径，按集合去重。表中前两列包括工具、外部库、生成文件、源文件。生产可用性仍需独立实测。

| 单元测试库 | 同版普通库声明输入 | 测试声明输入 | 新增 | 移除 | 当时主构建输出树中缺少的新增路径 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fleet | 318 | 329 | 11 | 0 | 0 |
| Neuron | 358 | 361 | 3 | 0 | 0 |
| Bellman Operator | 284 | 284 | 1 | 1 | 1 |
| Agentd | 1,537 | 1,572 | 35 | 0 | 35 |
| Infer Worker Host | 1,459 | 1,486 | 27 | 0 | 27 |

[已验证] 采集于 2026-12-29 12:23:53 UTC 开始。缺少的数量仅为当时对普通构建输出的路径观察，不能视为 Bazel 不能构建相应测试的证据。Bellman Operator 总输入个数不变但更换了一个依赖。Fleet 与 Neuron 的新增输入路径都能找到。实际链接、运行时数据及测试结果仍需各自验证。

| 上层目标 | 声明输入 | 其中私仓索引文件 | 入口 |
| --- | ---: | ---: | --- |
| hepta-agentd-b04_ordinary-test-bin | 1,477 | 51 | hepta-agentd/tests/b04_ordinary.rs |
| codex-hepta-agentd | 1,543 | 141 | hepta-agentd/src/main.rs |
| codex | 1,545 | 56 | cli/src/main.rs |
| cli | 1,536 | 53 | cli/src/lib.rs |

[已验证] B04 测试的动作环境声明了 `CARGO_BIN_EXE_codex-hepta-agentd`、`CARGO_BIN_EXE_hepta-agentd-browser`、`CARGO_BIN_EXE_codex`。四库成功与否不能替代这些程序和测试的实测。第二次查询的首次采集回执状态异常，回读确认终态查询文件存在、提取结果不存在，再以条件检查执行提取。保留首次作业标识和不存在的回读。未重复运行查询。

## 离线复核

```sh
sha256sum --quiet -c SHA256SUMS
python3 -IBO validate.py
```

使用 Python 3.11 或以上版本标准库。校验器从三份无损压缩的原始 aquery 还原参数和输入集合，复核 504 个选定私仓路径的 Git 树证明、两份锁文件及 9 个测试与程序目标的声明。以独立的两个 Python 优化模式复算 `verified.json`。包内材料不能单独认证远端主机身份。

[未解决 / 纯概念] 本包只给出测试和上层动作的实际配置，未证明可执行程序完成构建、测试通过、使用模型或生产网络成功运行。
