# 299 两版本编译器依赖清单对照

以下步骤重组并校验压缩包。原始说明附后。

~~~sh
sha256sum -c SHA256SUMS
cat part*.b64 | base64 -d > bazel299deps.zip
echo "0665dd961840dcc4e89b2c816ae4cfe39511e3cddf11eb13c03ac63829743dee  bazel299deps.zip" | sha256sum -c -
~~~

# 两个固定版本的 Rustc 依赖实测

[已验证] 对照私仓树 a1d2eb92e5bf3c27d5fc936ae40a6d84cb323ec6 和 2a16934a1858beaec3a866a0193c14d663d655be，分别对应 ae5a0712d85bf8083d50e0dcfcf1ea4d383d9db9 和 8b55e4b7b6cce47fc5825d29f8b66f8d045d5183。两者沿用公仓提交 878b8f9bbdd03b642ff9745283126232fa83210e。实测由 ROG 执行，单核低优先级。各命令的输入清单、工具、命令摘要、退出状态及原始 dep-info 在相应 H 回执中。

[已验证] 取严格 Bazel aquery 中 Rustc 命令，保持特性及输入不变，在独立目录把输出位置和链接输出改为 dep-info。每版分别执行 10 条普通命令，另对新版的 Fleet 和 Neuron 执行 2 条单元测试配置的元数据命令。共 22 条，执行单测 0 项。逐个校验源码 Git 标识、包装程序与编译器、声明依赖和实际报告。

| 模块 | 旧→新声明源码 | 旧→新普通依赖报告 | 变动且普通编译报告 | 变动但未报告 |
| --- | ---: | ---: | ---: | ---: |
| Agentd | 141→141 | 75→75 | 0 | 0 |
| Bellman Operator | 23→25 | 13→14 | 2 | 1 |
| Fleet | 22→22 | 16→16 | 0 | 0 |
| Neuron | 122→131 | 55→56 | 5 | 9 |
| Infer Worker Host | 61→62 | 31→31 | 3 | 1 |
| 其余五库 | 见 verified.json | 见 verified.json | 0 | 0 |

[已验证] 21 个受版本差异影响的声明输入中，10 个进入普通编译的依赖报告，另 11 个未在普通依赖中出现。Neuron 的后 9 个均出现在测试配置中，其中含通过其他模块路径引用的 cell_local_document.rs 和 cell_local_recovery.rs。Fleet 测试报告 22 项，Neuron 测试报告 127 项。剩余的 moment_ndu_tests.rs 与 model_worker_cell_tests.rs 由其他目标声明，本包不对其执行作判定。

[未解决 / 纯概念] 普通 dep-info 未报告的路径仍可能影响 Bazel 动作缓存键。上述数据不能证明更换版本后仅重建几条动作，也不证明链接完成、任何单测通过或服务成功。主构建与运行结果另行记录。

## 离线复核

解压后运行 `python3 -IBO validate.py`。使用 Python 3.11 以上标准库，核对所有摘要和普通、优化两种模式下的结果。归档包括两次独立配置的 Rustc 动作声明和原始依赖文件数据，保留首次作业状态查询的 INVALID_ARGUMENT 记录及重试前两次未生效观察。比较器同时重算 8 个目标的早期结果、补齐两个目标后的结果及两条测试配置对照。
