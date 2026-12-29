# 修复 BUILD.json 被误识别为 Starlark 的格式检查

## 结论与改动范围

固定基线 `42631e502f14914c168ea9a65a7c648100cc93d4` 的 `scripts/format.py` 同时在全量和增量路径选择中使用 `name.startswith(("BUILD.", "WORKSPACE."))`。这使两份已经冻结的 JSON 构建收据进入 buildifier，产生 CI 中实际出现的 `BUILD.json # reformat`。这两份文件均是合法 JSON 对象。

补丁增加共享的 `is_starlark_path`：文件名以明确的 `.json` 后缀结束时，沿用仓库既有普通 JSON 处理方式；其他名字继续使用原有 Starlark 选择条件。全量与增量入口共同调用该函数。补丁不新增目录排除项，不修改 formatter 的运行、失败传播或 CI gate，也不重排任何冻结证据。

当前格式驱动没有通用 JSON formatter。因此这里的“正确处理”是两份 JSON 不再送入 Starlark formatter，原字节保留；这不是新设 JSON 真实性或完整性认证。实际资格验证额外解析了两份特定输入，以确认其 JSON 语法。

两个新增回归覆盖全量/增量与 check/fix 选择一致性，保留 BUILD、BUILD.bazel、BUILD.custom、WORKSPACE 及其变体、MODULE.bazel、.bzl、.sky、.bzl.oss、.sky.oss、组件 BUILD/MODULE.bazel，以及 BUILD.json.bzl 等原有名字。明确后缀为 .json 的数据名字不再因前面的 BUILD/WORKSPACE/.bzl/.sky 字样误分类。

## 实际执行证据

执行主机为 ROG，资格验证 job 为 `1a2c3e3c15a-49c7-1a99c`，退出码 0；`EXECUTION_STATUS.json` 记录 durable output 和终止发布已完成。资格脚本的实际墙钟时间为 374,624,873 ns，包含真实 buildifier 调用与 34 项格式范围测试。

使用仓库原有 `tools/buildifier` DotSlash manifest，Linux x86_64 二进制大小 7,757,842 字节，SHA256 为 `887377fc64d23a850f4d18a077b5db05b19913f4b99b270d193f3c7334b5a9a7`。实际版本字符串为 `8.5.1-3-g0951e28`；工具并非模拟实现。

| 实际案例 | 返回码 | 观察 |
|---|---:|---|
| 原始全量选择器、两份原 JSON 与合法 BUILD | 4 | 两份 JSON 均报 `# reformat`，重现原缺陷 |
| 修后全量选择器 | 0 | 只检查合法 Starlark |
| 修后增量选择器 | 0 | 与全量选择相同，实际运行 buildifier |
| 未格式化 Starlark `value=1` | 4 | 仍然拒绝，check 不改文件 |
| 对该 Starlark 执行 fix | 0 | 仅改为 `value = 1`，JSON 不变 |
| 修正后再次检查 | 0 | 通过 |
| 缺失右括号的 defs.bzl | 1 | 语法错误仍然拒绝，check 不改文件 |

`RESULT.json` 保留每次真实命令、返回码、完整输出、源码身份和前后 JSON 哈希。34 项现有及新增 scope 测试全部通过；其中旧有测试会使用 mock 来观察其他语言工具的调用范围，不能把这 34 项都描述为真实 buildifier 调用。上表中的专门 buildifier 案例全部实际执行。单元日志中的 `fatal: Needed a single revision` 来自预期拒绝未知 Git 基线的负例；对应测试通过。

两份冻结输入在全部 check/fix 之后保持：

- `research/hcsn_continuation_20261228/editing/native_bridge/build_2/BUILD.json`：3,058 字节，SHA256 `91328e859e00e6a4c0001a64a16c7c656d171713ac7e15e16bf0f990a55933d6`。
- `tools/hcsn/reflected_normalized_bp_20261222/qualification/BUILD.json`：300 字节，SHA256 `454cd71fdbca08f121b89989a23ab101830eba0bbbaa8d8188c4ed23dd589086`。

另外，按基线 `scripts/uv.lock` 锁定的 Ruff 0.15.13 对最终两份 Python 源码实际执行 format check，报告 `2 files already formatted`。首次工具准备因误判 wheel 内的二进制成员路径而在 formatter 启动前失败；原始失败日志保留为 `RUFF_SETUP_FAILURE.log`。随后从同一 SHA256 校验过的 wheel 中提取唯一的 ruff 二进制，成功回执在 `RUFF_RESULT.json`。这不是科学实验重选或改写失败结果。

## 复现入口

`qualify.py` 是本轮实际执行的原字节脚本。用一个独立目录作为 `--root`，准备如下文件；所有基线对象身份见 `SOURCE_IMPORT.json`：

| 独立目录中的路径 | 内容 |
|---|---|
| base/scripts/format.py | 从上述固定基线读取的原文件 |
| source/scripts/format.py | 本补丁最终文件 |
| source/scripts/test_hepta_format_scope.py | 本补丁最终测试 |
| source/tools/buildifier | 固定基线中的原 DotSlash manifest |
| source/两份原 BUILD.json 路径 | 从固定基线逐字节读取 |
| qualify.py | 本目录原脚本 |

然后运行：

```sh
python3 qualify.py --root /absolute/isolated-directory --output /absolute/new-output-directory
```

需要 Python、Git 和真实 DotSlash；DotSlash 将按原 manifest 获取或使用相同摘要的 buildifier。脚本在临时 Git 库中调用原始及修后的两个选择器，输出目录必须不存在。它不会修改原仓库或远端引用。最终交付清单记录原文件模式、基线 blob 和全部新文件的摘要。

## 边界

本轮闭合的是明确的 JSON/Starlark 语言识别缺陷。它不等于全仓库 `fmt-check` 或所有 CI gate 已通过。本轮没有重跑整库格式检查，没有修改 Codespell 字典/扫描范围，也没有修改 Architecture 的 event-base/live-base 固定提交核对。其他独立 CI 失败须按其原有约束分别处理。
