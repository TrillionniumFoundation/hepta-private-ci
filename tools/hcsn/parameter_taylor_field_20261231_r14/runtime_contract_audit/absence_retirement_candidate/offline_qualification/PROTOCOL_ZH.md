# 当前缺席候选的离线资格：事前固定

## 源与状态

候选固定为 6c0a7d80dd9dc7eb2bf63dc2f84fc27ba5525168；其前身 325d 的旧路由缺口和原 UNKNOWN 均保留。当前 0 候选 AST/导入/执行、0 离线资格执行、0 部署、0 新 provider 读取、0 科学重放。

两个阶段使用顺序、独立的进程，各固定一次：source 先进行，只有真实通过并完成原件核验后才启动 model。失败保留全部前缀，不自动重试或修改用例/门。实际主机、CPU、目录、argv、管理身份及外监督另冻结。当前只准备源码，未获准执行这些脚本。

## 输入与源码身份

INPUTS.json 固定 35 份 UTF-8 输入，共776,009 B：完整候选、三个旧 host hook 源、原325d dispatcher、原17b dispatcher/parser和已归档原normal reply。fixture只复制原字节。安装目录、账户凭据、原router.sqlite3与原manager文件均不在实际读取范围。

wrapper 固定两资格脚本、offline_common.py与INPUTS.json的SHA。资格逐件核所有输入长度/SHA，完成前全量回读。旧registry/global-map/observation只作为固定输入比较，不修改或启用。

## source：27门

标准库静态检查，不导入候选：

- 十份候选Python全AST；17个hook变换完整重建三源，七个路由变换完整重建新dispatcher。
- 包清单完整；34文件control、29成员runtime、29/24复用项与policy的精确身份。
- 旧registry、全局原字节、observation、runner/解释器字段相等。
- 两launcher与bootstrap只有声明的目录/入口/hash/required-set差量。
- backend没有mutation调用，只有三个高层资源读取；controller两次observe且首次持久save在前。
- 原normal fixture的真实intent/hash/UNKNOWN身份与未部署状态。
- 全35输入事后字节相等及准确门数。

这不验证实际安装完整性、真实账户授权、进程结束或云资源缺席。

## model：10总门、71用例

导入六份完整候选模块：contract/io/backend/controller/router/dispatcher；另导入原325d和17b dispatcher。真实正常入口parser及路由envelope算法不替换。旧manager的两个方法从固定AST取出执行，重现完整合成新envelope被旧路径改回bound的反例。

35路由用例：

- 1个原325d委托加旧manager方法反例。
- 20个原身份旧动作：create、bind、reconcile、release、close-unstarted、continuation、stage inspect/retire、等号key、manager短选项、前置/等号provision-key、run/cancel/status/local-status/read/fetch/inspect-key/submit。旧入口必须未被调用。
- 5个默认委托：其它key、其它账户、标识后缀、普通inventory、无关opaque argv，参数逐字不变。
- 3个新维护命令精确选中新closure。
- 6个拒绝：账户错、key错、plan缺失、policy/global-map改字节、原runner变更。

23栅栏/证明用例：

- 两次缺席正常终态。
- 9条保留路径：首次或第二次present、第一次或第二次读取异常、类型错误、间隔不足、worker未结束、事后源变化、事前源变化。
- 无正常fence、错误plan、重复pending retire不产生新观察。
- manager已完成但最终收据丢失：normal保持FENCED，只以同fence inspect取得原proof，无额外资源读取。
- manager调用前丢失：同fence inspect补齐本地manager fence，再两次假读取。
- manager fence被改不得推进。
- 7个proof反例：声称pre-science、mutation=1、仅一次观察、第二次present、scope错、worker错、缺fence。

13个真实backend函数/假SDK类型用例：absent、present、其它非原资源、错账户、错notebook、未知类型、同名伪类型、重复endpoint、inventory冲突、布尔consumption、错inventory类型、精确查询异常、consumption异常。各自0/1/2/3次高层假调用和失败前缀固定。

## 明确的假边界

normal/router数据库、文件、锁、CAS、source检查和授权调用用内存假对象；controller/router状态机和contract函数执行原代码。backend使用假SDK类型与假账户。dispatcher配置/closure/ledger读取为合成返回，parser/路由域算法为真实冻结代码。

真实归档normal合同单独检查；随后plan/history/scope/snapshot是合成状态，不是新账户证据。不声称验证实际phase decoder、SDK网络、文件fsync/SQLite原子性、安装完整性、CLI运输或原worker当前状态。正式维护仍必须满足这些实际准入。

进程audit hook拒绝socket、subprocess、exec/fork和SQLite connect，尝试另记且最终必须为零。人工异常仅在假对象中。输出保持真实provider=0、science=0、deployed=false和原科学UNKNOWN/null。

## 停止及证据

意外异常/失败立即停止该阶段，保存已完成checks/cases及attempted/completed计数。source失败不启动model，不以exit0替代accepted和全门。默认硬超时不保证finally，已有检查点和外监督回执必须保存，不能补造终态。

每阶段保存STAGE_RESULTS.json、WRAPPER_STATUS.json及完整stdout/stderr、正式supervisor终态。源码中的零执行为事前状态；后续真实离线导入需如实计数，但其成功不代表R14科学成功或云资源已关闭。
