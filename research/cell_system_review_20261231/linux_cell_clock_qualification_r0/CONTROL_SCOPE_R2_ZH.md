# Clock4 R70 生产父像绑定 R2（仍未派发）

本修订以 R70 提交 `4ef693bc37ca94730c9626cc913f6c5f910d0e20` 的真实完整 Git 树为生产输入。根树为 `08d234ac86c313f14be117a427052af5ea646658`，codex 子树为 `022fe35662772b313c134d01af571769340aa054`。R1 四项控制修订、原四个 Rust 候选、原两父像、所有资源和七测试合同保持。

## 已完成的独立绑定

R70 全仓采用分子树读取，全部路径唯一且无截断；重建每个 Git 目录的二进制对象并复算 Git SHA。此检查验证目录元数据闭合，不冒称已下载全部源码正文。实际运行前仍必须完整 checkout、逐文件/符号链接对象核验与原 namespace 检查。

原 225 份 Cargo 清单、20 份 build.rs、Cargo.lock、AGENTS、justfile、原脚本/工具链配置及共享 HIA 构建 helper 的 Git 对象均与已审原件相同。两个 host 父文件又作完整正文读回；两个新增路径在 R70 树中仍不存在。因此原静态依赖上界可以继续作为原件输入，执行前仍以两种实际 Cargo 图和全部选中 dependency 源件决定准入，不把这次元数据核验当实际 Cargo 解析或编译。

全仓仅保留原 `codex-rs/vendor/bubblewrap/LICENSE` 的 `120000` 对象；核 link 自身的七字节文本，不读其目标。原 2 GiB 初始 tracked 内容上限与 16 MiB ls-tree 上限都经完整元数据求和检查，没有放宽。

## 唯一运行源码变化

17 个运行 Python 文件中，16 个逐字相同。另一个 `source_guard.py` 仅将 `SOURCE_REVISION` 常量从原 dcf 提交改为 R70；逆向替换后全文相等，全部函数正文相同。实际入口、held-original/pidfd/cgroup、成功/失败清理、日志/源码保全、流式 ELF、读者、额度均不变。

`CONTROL_SCOPE_R1_ZH.md` 和 `CURRENT_PRODUCTION_BINDING_R1.json` 作为旧快照保留；其中 R70 待对账的描述是当时状态。本文件及 R2 reconciliation 是当前绑定结论。没有覆盖 R0/R1 或重做原 36 案机械回归。

## 尚未发生的步骤

当前 `execution_enabled=false`，workflow 的 job 条件仍为 false，trigger parent、operation key 和整次变更路径仍未绑定。生产父像绑定并不授权 source author 自行触发 CI；根审完整差异后，由最终 publication 的准确父提交/全部变更路径生成唯一激活版本。编译、fmt/fix、Bazel、实际 Linux 测试、服务/cgroup、owner 均为零。

正式执行中，fix/fmt/Bazel 若改变任一声明源码或锁，先保存完整实际字节和差分并停在 default lib/list/tests 前，交新身份审阅。不得以在任务内改完又通过作为原冻结源码资格。两项真实 proc/time namespace 测试必须执行，缺支持算失败，不 skip。

本轮仅静态作者、AST、Git 元数据及全字节比较。成功的元数据绑定不继承任何旧 Rust、HIA、B3、模型、worker 或采用成绩。

