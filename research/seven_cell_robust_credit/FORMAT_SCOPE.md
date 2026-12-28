# 研究分支的格式门复核

[修改和回归测试](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5e07b4333dc2ec8c6e9fa2be87a526b67afa9469) · [受检源码快照](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/ebac92f80c08a8d32c814d806ecdb7eac5050da1) · [文件清单和回执](format_scope_check.json)

主干 [a09f6a41 的格式步骤](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52182534416/job/161384077238)把 HCSN 资格实验的 BUILD.json 送入 Starlark 格式器。它是一份 JSON 构建记录。原来的全仓、增量逻辑各自匹配以 BUILD. 开头的文件，包括这份记录。已将两个入口放进同一判断函数，识别 BUILD.json，保留其他原有匹配规则。未重写原始实验摘要、关闭检查或调整时限。

## 实际验证

- 从 GitHub 获取 25431 个树条目，接口报告未截断。22961 个文件路径在原逻辑中选出 244 项。新逻辑选出 243 项。差集仅有 tools/hcsn/reflected_normalized_bp_20261222/qualification/BUILD.json。全量与增量两条路径在该集合上一致。快照之后的启动测量文件均为普通研究文件。
- 把文件长度和 Git 对象编号逐项核对后才执行。ROG 取得文件且首轮下载 Buildifier 超时。Pocket4 对齐全部 244 份文件，使用仓库 tools/buildifier 指定的 8.5.1 Linux x86-64 文件，字节长度和 SHA-256 均匹配。按 -mode=check -lint=off 执行。旧分类退出 4，仅上述文件要求重排。新分类退出 0，没有输出。
- 在 ROG 运行新的回归测试。旧脚本失败，新脚本的 33 项范围测试和 5 项真实 rustfmt、Cargo 测试全部通过。Pocket4 执行 scripts/uv.lock 所列 Ruff 0.15.13，两个修改文件均通过 check 与 format --check。
- [主干另一项 Clippy 失败](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52182534380/job/161363255196)源于 native_terminal_capture_driver.rs 的三处 expect。研究分支原有代码已经改为返回错误。该项仍需结合实际构建核对。[主干原生检查](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/52182534416/job/161384077122)的日志以 124 结束。本次只判定上述格式分类与对应测试，不宣称其余作业通过。本次工程排障与前一项的预测评价相互分开。

## 复核

在修改提交的全量检出根目录，用仓库固定的工具进行复核。构建记录的 JSON 仍由其所属实验校验。

~~~bash
set -eo pipefail
python3 -B -m unittest discover -s scripts -p 'test_hepta_format_scope.py'
python3 -B -m unittest discover -s scripts -p 'test_format_rustfmt.py'
uv run --project scripts --frozen ruff check scripts/format.py scripts/test_hepta_format_scope.py
uv run --project scripts --frozen ruff format --check scripts/format.py scripts/test_hepta_format_scope.py
python3 -B - <<'PY'
from scripts.format import buildifier_formatter_group
import subprocess
group = buildifier_formatter_group(check=True)
for cmd in group.commands:
    subprocess.run(cmd.args, cwd=cmd.cwd, check=True)
PY
~~~
