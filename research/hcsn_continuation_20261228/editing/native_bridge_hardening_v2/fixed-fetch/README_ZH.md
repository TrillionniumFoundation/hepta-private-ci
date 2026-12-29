# Fixed main 获取与部分克隆诊断

本包是 Git 来源获取和只读诊断证据；没有运行模型、编译、测试或资格判定。

一次普通 fetch 已取得 commit 6f9c1d5adba582098378573a56cee66a112c15ec 与 tree a631a7f6830d77f69c54febe7145b5ed51d3e1d8。使用既有严格 Pocket SSH loopback SOCKS、Mac gh helper 与 TLS 验证，无凭据复制、全局配置或远端 ref 改动。22 命令实际 exit 0；fetch wall 17.536501417 秒，成本仅各直接 owned process wait4，不称全后代或远端总成本。

refs、FETCH_HEAD、integration af522 的 HEAD/tree/tracked status 前后相同；5 source pins 不变。SSH 原 leader 已 wait4、59851 监听关闭。没有 push、自动重试或指定已有 ref 写入。旧 lazy probe 1a2bf014afc-49c7-e0b1 的 timed_out/124 和空日志作为原始 API 引用保留，未被新成功覆盖。

获取 commit/tree 不代表 partial clone 全部 blob 已有。本次非原子只读观测 22,563 路径/21,330 唯一 blob，8,737 blob（9,451 路径）缺失。origin.promisor=true、filter=blob:none。修复需要的 native_bridge、三个 crate、AGENTS、root justfile/scripts、MODULE/Bazel 241 实际路径均已具备 blob，不需要为该清单再次 fetch。该清单不证明全构建依赖闭包，也不声称 broad checkout 已成功或已回收。

ZIP 包含冻结源码/计划/绑定、22 命令原 REQUEST/stdout/stderr/FINISH、实际 host request/child/runner、SSH 记录、原工具回复、旧失败引用和只读缺失清单。SOURCE_FILES.jsonl 记录原路径、大小、SHA256 与 ZIP 路径；每个 ZIP 成员和封存后原件均逐字节核对。系统范围 ps 原输出仅私有留存，INDEX 保留其摘要，包内含选定 owned descendants 投影。

原 V5 wrapper failure 与 target 尚未冻结的 V6 准备未修改。0 reward/release authority。归档成本仅封存进程自 imports 后到收据准备；不含收据最后持久化或外层工具成本。
