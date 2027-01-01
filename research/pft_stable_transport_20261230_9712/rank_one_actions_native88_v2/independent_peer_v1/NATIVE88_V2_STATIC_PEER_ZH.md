# Native88 Actions V2 独立静态审阅

## 结论

对固定 V2 的完整 owner、owned-child helper、workflow、两份完整差分、协议及现存六项文件系统控制原件，未发现新的必须修正项。Root 可在完成独立 admission 与父提交绑定后推进唯一一次正常 Actions。本报告不运行控制、模型、H 或 CI，不更新 ref。

固定准备树：38196cc7c3592ab0c9d7285bc44c8e0272f8b878，仓库 TrillionniumFoundation/hepta-private-ci。owner 40,000 B，SHA256 db7572ba71bb61c0ae45d1c6bec3ad4db91862ed73d757eb6d9f0401f0d6191e；workflow 10,007 B，SHA256 0fff22c1ce12b7f1fca942ed0e2d60461332617353e63c85325d2327be6d131c。完整逐文件身份见 SOURCE_IDENTITIES_V1.json。

本次读取的准备态 admission=false，fresh-parent 尚由 Root 更新。这是有意的执行门，不是运行 bug。后续准入字节与 ref 需保留独立身份，不能冒称本次已全文读取。

## 阅读覆盖

完整读取 actions_once.py、actions_owned_children.py、workflow、V1_TO_V2_OWNER.diff、V1_TO_V2_WORKFLOW.diff、ACTIONS_PROTOCOL_V2_ZH.md、UNCHANGED_SOURCE_PROOF_V2.json、admission、控制源码、CONTROLS_V2.json 及 ROOT_CONTROL_TERMINAL_V2.json。纯字节检查确认 V2 freeze 24/24 项相符，23/23 旧 source（其中16科学 source）与旧 pin 原样，roster 相同。

本轮没有重新全文审阅其余23件 source 的每一行；本轮证明它们未变。原科学全文审阅及资格沿用原身份，不能迁移成新执行。本轮应用 import、AST、控制、模型/forward、H、CI、ref 更新全部为0。

## 原失败与固定路径修复

原 V1 的首个受计数 read 是 /etc/os-release，O_NOFOLLOW 返回 errno40。read_open_attempted=1，无 read_open_returned；ownership 已记录，runner_image 尚缺。后续解释器叶节点读取已使用 resolve，不能把此次失败误归于 Python leaf。实际 V1 link target 未观察，不能声称当时就是 ../usr/lib/os-release。

V2 的例外只在固定 read_os_release(/etc/os-release, /usr/lib/os-release) 调用。它核绝对规范路径及入口 lstat；普通文件仍由 generic reader 处理；link 仅接受指定 vendor 的精确相对或绝对形式、长度≤256，strict resolve 必须等于 vendor。目标须为普通文件且≤64KiB，并继续用未修改的 NOFOLLOW reader。fd 前后身份、长度、SHA 后，入口/目标 dev、ino、mode、size、mtime、ctime 及 link 文本/resolve 都再次比较。普通 source/资产 read 没有放宽 symlink。

该方法面向可信稳定的 runner 系统 namespace，不宣称抗同UID/特权攻击者的 openat2 或 ABA 完整防御。

## 完整 owner 与 workflow

七阶段仍为 A 获取、B 核验、create-only venv、离线固定 wheel 安装、pip check、metadata、唯一科学 outer。52对象335617260B、十二资产、软件字典和16科学 source 未变。venv --copies 与最终解释器 resolve 避免在输出树计量中放入解释器 symlink。

各阶段 wall/CPU/AS/log 门、终态后截止复核、subreaper/pidfd、父进程+starttime 身份、wait4 与有柄清理接线无新阻塞。无柄异常保持 UNKNOWN，不因暂时看不到子进程推断零执行；不自动重试。raw wait4 与内层科学成本分列，不盲加为整树CPU。

科学600s包络、原8GiB/24MiB门和全部阈值保持。科学负面可以正常完成并全量保留，但不等于 gates 成功。完整原件、日志、source前后身份和失败partial保留；磁盘或服务失败不保证最终receipt可写。下载partial有独立容量合同，未降低正常科学artifact门。

workflow仅研究分支新V2 admission路径触发，run_attempt=1、contents:read、persist-credentials:false，sparse指定目录，无整仓复制。checkout/setup-python/upload均固定SHA。Python仍准确3.13.18及原mirror；没有stable或其它版本替代。setup action自身行为与owner无重试分开记录，不能预先称供应成功。

## 已有六控制原件

只读核对现存记录：helper_attempted=6、returned=3、expected_rejections=3、generic ELOOP=1、fd4→4、source前后不变、completed=true；Root外层exit0、CPU0.247697s、RSS29964KiB。没有重跑。

六控制证明有限 helper 路径与失败行为，不能证明远端 Actions 环境、准确依赖或原生模型已经成功。正式执行仍需实际环境门、阶段原日志、完整科学raw、终态和artifact收取。新正式admission由Root独立审阅执行，本报告结论仅限固定字节的静态可运行性。
