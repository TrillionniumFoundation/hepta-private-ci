# 下一批 Ubuntu 原生资格的最小编排调整

代码 commit：`19daa99cbe19e4da66cc630c47f0b3283fbeea39`，parent `21994dc8ca56569a2ed1e15ebbd20df5fa57ac86`。

## 调整范围

原七阶段不变。第六阶段保留同源 CLI 环境变量及三个原目标，追加 `--test native_q24_encoder`，minimum_tests 从 3 提高为 15：

```sh
env HEPTA_COGNITIVE_TEST_CODEX_EXE=<本次同源构建的绝对路径> \
  just test --locked -p codex-hepta-agentd \
  --test cell_head_native_trajectory --test native_turn_replay \
  --test native_replay_cell_head --test native_q24_encoder --test-threads=1
```

15 的计划依据是原三个 Native 用例、下一统一源的一项 dual-Q24 回归，以及 selected encoder 在 Linux 的十一项用例。minimum 只是漏跑下界；最终固定源仍须核对真实 test roster/日志，不能用总数替代具体用例。当前编排分支不单独宣称包含待合并 dual 回归。

workflow YAML 原字节不变，blob `43b7603d343ed950afc475d18a4b8b490411e127`。仓库/分支/push 限制、原 actions/toolchain pins、110 分钟共享预算、失败后继续独立阶段、同源 CLI 摘要、锁漂移检查及全部成功后 scoped fix→fmt 均保持。没有 schedule、rerun、自动发布或自动 commit。Neuron 全 crate 阶段保留。

request marker 仅描述下一统一 fixed-event-head 的资格请求；只能由根代理审查合入原指定研究分支后触发。此次独立分支没有触发该受限 Rust 工作流，未知 Mac 作业没有重新派发。

## 实际 Python 控件验证

原 11 项编排控件保留，新增一项实际收据准入回归：第六阶段仅 0/3/14 个通过用例、缺失 encoder 目标、或沿用旧 minimum 3 均不能通过当前资格门。

```sh
python3 -m unittest discover -s scripts -p test_hepta_cell_ubuntu_qualification.py -v
```

2026-12-31 00:18:59 UTC，真实运行 **12 tests，0 failures，exit 0**；unittest 计时 0.084 秒，进程墙钟 0.488270299 秒。解释器 Python 3.12.16，Linux x86_64。四个精确 Git API 文件快照在执行前后摘要一致，包括原未修改的 `hepta_ci_exec.py`。

这些控件故意 mock native dispatch 和 postprocess；stdout 中 fixture Rust 命令不代表任何 Rust 执行。该验证只覆盖 Python 编排，不是 Rust、真正物理 encoder、dual gate 或模型质量验证。原始 stdout、stderr、命令/退出码/解释器/文件身份均随此目录保存。没有把窄快照冒充完整 Cargo workspace。

## 原失败保留

原 `8c0964a9...` 作业 1,043 Rust 用例通过，但最终 fix 仍失败；fmt 后未重测。三个被误发现为独立 target 的子模块布局另由 `2f4eee7...` 修复。原 56 路径格式化补丁只保留证据，不在本编排调整中覆盖较新的 strict/encoder 代码。新统一源的 Rust/fix/fmt 结果仍待实际执行。
