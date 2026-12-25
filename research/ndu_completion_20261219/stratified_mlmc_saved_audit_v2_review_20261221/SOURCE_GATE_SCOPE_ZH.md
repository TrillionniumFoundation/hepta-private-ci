# V2 来源门逐条件范围复审

这是源码与既有执行元数据的只读复审，不是 V2 审计执行。未 import 新候选、调用 provenance.verify、解压 DP 状态或折叠 moments。原 28 组 require 的精确 AST 条件保存在 ORIGINAL_REQUIRE_INVENTORY.json。V1 在第 9 组停下，不能把后面的条件写成 V1 已通过。

唯一已确定的范围错误是第 9 组把 outer 的固定身份和动态加载观测一起比较。原 outer 源本来只要求 frozen 相等；V2 恢复这一原合同，并另加仅针对这份已保存历史的精确 loaded_runtime 范围检查。其余 27 组没有发现同类把动态观测误当固定身份的问题，保留代码，不在此提前宣称新进程已通过它们。

| # | 原条件 | 正确范围与复审意见 |
|---|---|---|
| 1 | Regular saved member | 当前固定文件是否普通文件、字节数和 SHA；不是运行时观测。保留。 |
| 2 | Closed saved directory | 输入目录类型；保留。 |
| 3 | No linked or special input files | 整个已声明输入目录的文件类型；保留。 |
| 4 | Complete expected files and byte identities | 51 既有输入的精确文件集合与 SHA；保留。 |
| 5 | Closed original output | 原成功产物的清单 completion 字段；不用于本次失败包。保留。 |
| 6 | Every top-level manifest member | 清单与每根实际文件集合相等；保留。 |
| 7 | Closed nested output | 原成功嵌套目录 completion；保留。 |
| 8 | Complete nested manifest | 嵌套清单自身以外的全部原文件；保留。V1 已实际走过这些目录检查才进入第 9 组。 |
| 9 | Original owned outer closure | 原 schema/pass/真实 child exit/无超时/日志错误/cleanup 与 frozen 前后相同。只修正 whole identity → frozen；新增 loaded_history 单独检验观测。 |
| 10 | Saved real Popen.wait and kernel observation | 原 CHILD_WAIT 与 RESULT 的真实退出和 ECHILD 记录；保留。 |
| 11 | Saved scientific source/input closure and scope | 原 inner 的 119 个字节身份是纯固定映射，没有 loaded_runtime 子对象；仍应整体相同。 |
| 12 | Original fixed publication and freezes | 原三份记录的 publication/两个 freeze；保留。 |
| 13 | Complete actual ownership sequence | 本次固定原历史的九事件与序号，不推广为所有合法 Owner 执行都必须九事件；保留。 |
| 14 | Actual unreaped normal child exit | 原保存的 SIGCHLD flags、WNOWAIT、PID 和 normal exit 0；仅核本历史，不把 flags=0 当所有系统的普遍合法条件。 |
| 15 | Owned cleanup before final closure | 原 PGID/session/未 reap、一次 SIGKILL、实存 syscall_success、Popen.wait/ECHILD 及末事件；只核保存事实。 |
| 16 | Independent actual tool terminal | 原 actual 工具初始 session 和终态 chunk，poll 最末项，真实 exit 0；保留，不用 intended exit 替代。 |
| 17 | Actual execution receipt member binding | 原 receipt 指向的各文件完整 SHA；保留。 |
| 18 | Actual original launch arguments | 原实际请求在原 REQUEST 的同名字段投影相等、publication/retry；保留。 |
| 19 | Complete independent receipt and source equality | 原 receipt 的 identities_before_after_equal 描述其 frozen 固定身份门，不再据此推导动态加载集合相同；其余实际退出、stream、清单绑定保留。 |
| 20 | Complete saved stderr streams | 两份指定原 stderr 实际为空；这是原件事实，不是一般程序成功必须无 stderr。 |
| 21 | Saved stdout/result binding | 原 stdout 与 RESULT 的计数、退出声明自洽；75/76035/7325130 在此只是原保存声明，不代替后续数值审计。 |
| 22 | Actual old source publication | 原发布真实读回、ls-remote 与固定 head；保留。 |
| 23 | Original owned source identity group | 原 science/execution 四件各自身份与对应发布回执；保留。 |
| 24 | Original content/Git blob readback | 原每件 content/blob 回读为真；保留。 |
| 25 | Saved group scopes, not seven files | 原 frozen 七身份组中 38 inputs、819 runtime、4 science、4 execution 的范围；保留，不误写为七文件。 |
| 26 | Fixed saved-audit inputs | INPUT_BINDINGS schema 保持兼容，新增一个历史观测绑定子对象；原 roots/plan/runtime 值不变。 |
| 27 | Upstream bytes exactly original inputs | 原 prior_run/cost_run 的每个字节身份与 inner 中原 prefix 对应；不是质量或模型选择。保留。 |
| 28 | Owned validation bound every artifact | 原 outer 验证记录确实绑定 science 目录所有保存产物含清单；保留。 |

## 新增历史观测检查

原前后 frozen 完全相同，原 module/mapping 观测则允许且仅允许这份已保存 AFTER 中的增量：12 模块、4 映射。不存在删除或共有 module origin 改变。新增三项目路径分别为原 run_once.py、outer_common.py 和固定 Owner，身份与原 frozen.execution/owner 对照；所有其他 module/mapping 必须在原 frozen.runtime 的已绑定集合中，解释器单独对照原 frozen.python 与固定解释器路径。

这些条件使用的全是已保存记录和固定输入 binding，不导入旧 Owner 或旧 solver，也不重新读取 819 个旧运行时文件。它们是新的历史复核范围，不冒充原 outer 的通用允许名单。对应的真实文件仍属于原 51 输入，没有添加新样本或新目标。

audit_saved.py、saved_moments.py、saved_bellman.py 与 V1 逐字节相同。实际门执行、76,035 状态的全部合法候选比较和 75 行成本复核仍待新 publication/receipt 和明确授权。V1 失败完整保留，V2 不覆盖或复用其实际输出目录。
