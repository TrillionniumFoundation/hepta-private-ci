# PR #8033 两个代表性 CI 失败的独立诊断

检查的是 blocking run `47468533824` 的原失败记录，没有重跑任务。
实际 checkout 是 PR merge `92ffbb69136766717fc8559ec459793a72e570f1`，日志明确
记为将研究 head `aaaa66cbb35afaa666edff13fceed79886b5f4a2` 合入
baseline `494689d10dde0883f9140b9ed6c42f1c97833fac`。

**两个 job 的第一个实际致命错误相同：远程执行器在准备文件系统时，拉取冻结的
Docker 构建镜像收到 HTTP 401 Unauthorized。** 这发生在构建动作执行之前，
不是本轮 reset-mixture Python 的断言失败，也不是 SDK 单测或 Clippy 源码诊断。
这些 job 仍为失败；不能因此把整条 CI 称为通过。

| Job | 失败步骤 | 第一个失败动作 | 根因时间（UTC） |
|---|---|---|---|
| [SDK 145511306754](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/47468533824/job/145511306754) | Build codex and code-mode host with Bazel | `external/rules_rs++crate+crates__foldhash-0.2.0/BUILD.bazel:5:11` 的 Rust 工具依赖编译动作，Exit 34 | 2026-12-05 02:39:51 |
| [Linux Clippy 145511307052](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/47468533824/job/145511307052) | bazel build --config=clippy lint targets | `codex-rs/bwrap/BUILD.bazel:4:17` 的 bwrap 编译动作，Exit 34 | 2026-12-05 02:39:01 |

两份日志一致的错误链为：`Remote Execution Failure` → `prepare runner filesystem`
→ `Error pulling container` → `Unauthenticated` → registry `HEAD` 请求 401。
对象是 `docker.io/mbolin491/codex-bazel`，固定 digest
`sha256:0a8e56bfaa3b2e5279db0d3bb2d62b44ba5e5d63a37d97eb8790f49da570af70`。
镜像来源在主线和研究提交中均为 `rbe.bzl` 的既有 `container-image` 配置。

SDK 的原 steps 元数据表明：后续 warmup、安装依赖、构建 SDK、lint SDK 和测试
SDK 全部 skipped。两个 job 的 clean-worktree 检查均 success。日志中的
`echo "::error::..."` 是展示待运行脚本，不是 clean-worktree 实际失败；也不能把
pnpm/Bazel 缓存 miss 误认作阻塞的第一错误。

## 与本研究修改的关系

对两个完整树显式执行 `git diff baseline head`，只发现研究资格目录新增的七个
文件。`rbe.bzl`、`.bazelrc`、Bazel/blocking workflow、Bazel setup action 和
`codex-rs/bwrap/BUILD.bazel` 的字节在 baseline 与研究 head 完全一致，摘要保留在
[BASELINE_COMPARISON.json](BASELINE_COMPARISON.json)。

这定位到**现有 RBE 镜像访问路径上的基础设施阻塞**。它不证明历史 baseline CI
已经失败，也没有证明所有其他 job 的失败必定相同；本次只读取两个代表 job。
容器未启动意味着后续真正的源码检查仍需成功执行，不能从这个失败倒推出代码
已经无错误。

## 可修复范围

本研究 Python/报告内没有能修复该 401 的局部改动。下一步需要确认该固定镜像
及 digest 的可读性、远程执行器的 registry 认证与权限；随后才能判断是凭据、
registry 访问设置、镜像发布状态还是服务瞬时问题。现有日志不足以进一步断言
哪一项是最终原因。未经这项确认，不改镜像、不禁用远程执行、不跳过质量门，
也不盲目重跑。实际修复之后应在同一源码身份上重新执行受阻检查。

完整日志已移除 ANSI 颜色并对常见 token、Authorization、敏感环境值、签名查询
参数和 URL 内嵌凭据进行脱敏，原 GitHub 自带掩码保留。可归档压缩文件为
`job_145511306754.redacted.log.gz` 和 `job_145511307052.redacted.log.gz`；
它们是脱敏副本，SHA 不冒充原始未加工日志的 SHA。
[LOG_MANIFEST.json](LOG_MANIFEST.json) 保留字节数、脱敏内容与压缩文件 SHA、
job URL；两份 steps JSON 保留失败与 skipped 的原状态。
