# 五份现有工作流的格式修复

本变更处理 run 53258592775、attempt 1、job 164935116783 实际报告的五份 Prettier 格式差异。原失败源为 `0fcb844d1ecc84c1e65a1cbf356f7e2a772c7171`。源码阶段为 `41f4684fec49e822216429351de5070a5a734d4e`，只改五份 workflow，共 +60 / -60 行。此目录保存实际格式化回执、独立语义核验及首次失败原件。

## 实际改动

- `.github/workflows/hcsn-continuous-enclosure.yml`
- `.github/workflows/hcsn-quadratic-readout.yml`
- `.github/workflows/hcsn-refined-bounded.yml`
- `.github/workflows/hcsn-terminal-projection.yml`
- `.github/workflows/hepta-neuron-cell-ndu-focused.yml`

前四份合计 56 行只由单引号改成双引号；最后一份只删除四个空行各 10 个缩进空格。没有修改任何命令、参数、目标源、工作流权限或触发条件，也没有修改 formatter 配置和原有冻结输入检查。

## 已执行的检查

仓库根 importer 在 `pnpm-lock.yaml` 中锁定 Prettier 3.5.3，不能用 SDK importer 的另一个版本替代。实际用 `npm pack prettier@3.5.3 --ignore-scripts --json` 获取该包，包完整性与锁定值一致，随后确认 CLI 版本，并只对上述五份文件执行一次 `--write`。

该次本地格式化退出码为 0，耗时 1.3287271270091878 秒；stdout 完整 260 字节，stderr 为空。未手动重跑此前通过的科学面板、编译测试或原六项格式保护测试。原失败日志内的六项格式保护测试与 16 份冻结输入检查结果属于此前那次 CI，未转称本次新执行。

独立语义核验在 ROG 进程 `1a2d5294800-2493-3f7` 中实际退出 0。使用 Python 3.14.4、PyYAML 6.0.3，保留 YAML 节点类型、值与次序比较；所有五份树相等。24 段解码后的 `run` 文本逐字相等；其中 7 段嵌入 Python 的无位置属性 AST 相等。核验器没有执行这些脚本。原始语义核验 stdout 为 56,513 字节，stderr 为空；归档内保留了完整输入、核验源码、输出及进程状态。

首次请求用相对可执行名，被工具在启动前拒绝；随后改用绝对路径启动上述唯一实际核验进程。前置拒绝回执也保留，未隐藏失败。

## 原件与身份

`workflow_format_attempt1.tar.gz` 为 29 成员的完整交付包，含五份前像、五份后像、两份原配置、实际格式化回执与完整 stdout/stderr、完整语义核验材料、统一差分和逐文件 MANIFEST。归档仅用于保全现有数据，未执行格式器或工作流。已实际解压核对每个成员，五份前后像的 Git blob 和 SHA256 均与执行记录一致。

- 交付包：115,349 字节。
- 交付包 SHA256：`d2a641d7ab189ab34544e693f1d163f89fc64036eec1dff0ba630d03453c93c2`。
- 交付包 Git blob：`3cdab7eb6d62bbd62269e0780d3ec166b4e94e55`。
- 首次失败完整原文：142,374 字节、1,831 文本行。
- 原文 SHA256：`436a4867e933c07570068f5b8123e5d905e4cf14cedd5aabd8eb71a9552991f6`。
- 原文 Git blob：`64bbdb7a14f2ccc5c26022d28b925270c478fa76`。
- 独立保存的原日志压缩包 `original_job_164935116783.log.gz`：25,384 字节。
- 原日志压缩包 SHA256：`055045e60201aed573e785ee66b7c3f56d7e7aa978217f8f6036ba9fa2d1ca1d`。
- 原日志压缩包 Git blob：`1212930d7210de1b13562843087f8d4bcbbc0ffc`。

原环境在格式化完成后离线并清空临时目录。五份后像从保留的前像和局部格式变换恢复，分别与实际执行后记录的 Git blob 完全一致；随后独立核验也重算了 SHA256。格式化 stdout 由已返回的完整工具输出恢复，并与实际回执的 Git blob 相等。没有再次运行格式器。

本地原 `INPUTS.json` 与包获取阶段的原 stdout/stderr 未能从被清空的目录取回。归档明确保留这一限制：包获取成功回执及两条原日志的长度和 SHA256 仍在，`COMMAND_RECORD.json` 是根据已提交命令和完成回执建立的记录，不冒称遗失的原文件。格式化本身与独立语义核验的输出完整保留。

## 采用边界

未移动任何 Git ref，未手动触发或重新运行 GitHub 工作流。五份现有工作流都保留了 main 分支推送及自身路径触发条件；合入 main 后可能按原规则产生新的自动运行，应独立记录其 run、head 和结果。此次源码等价检查不赋予这些未来运行已通过的结论，也不说明整仓 CI 已通过。

NDU 构建配方与 consumer 来源闭包修复属于另行审阅的候选；本五文件差分不覆盖或替代它们。
