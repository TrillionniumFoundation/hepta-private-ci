# qiqian 现有 Colab runtime：正式查询与绑定边界

## 当前事实与来源

Root 新正常作业 1a2bba8b0f6-49c7-56a6 成功退出，完整 737/0 两流；root 提供的结果为账号已认证、CPU eligible、1 个 active assignment、profile binding ready、allocation blockers 为空，唯一 ready blocker 是 EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING。本报告不沿用旧 AUTH_KEYRING_LOCKED，也不把 eligibility 或 assignment_count 当空闲或本任务所有权。

本次从 hepta-runtime 固定 commit ea03612e3814a02c0121e68dab66cd26e2eca0d1 取得5份源码/说明全文原字，Git blob SHA 独立核同。调用点范围如下：router Launcher/probe/execute/parser；manage inventory、select_resource、create、reconcile、observe_kernel、bind/parser；account_launcher 全文；adapter Ledger.submit、CLI/parser；README 相关管理/作用域/保管合同。没有导入或执行这些文件。源树的基础 router 与本机保存的 bootstrap_fixed.py 扩展 help 不是同一已验源码身份：下列提供合法来源合同，实际部署版本仍要由正式 help/源码 identity 确认。

## 可立即交 root 的只读请求

已保存 NORMAL_MANAGE_HELP_REQUEST.json 和 NORMAL_INVENTORY_REQUEST.json。稳定账号 launcher 为 /home/qian-qi/.local/bin/hepta-colab-account；前者参数 qiqian manage --help，后者 qiqian manage inventory。均 root 唯一发出，本片未调用 H。

inventory 返回 verified account、subscription、eligibility、consumption，以及 assignments.runtimes 的 endpoint/variant/accelerator/shape。它不执行 allocation，不创建 kernel，不读取媒体/模型/目标。它也不返回每个 notebook 的占用结论；active_runtime_count=1 不能推出空闲。

manage select --kind cpu --accelerator NONE --shape standard 是同一正式接口的只读选择。它会重新 inventory，所以获得 inventory 后若没有必要不重复调用。默认选择既有匹配 spec 中按 accelerator rank、endpoint 排序的第一个；接口没有传入指定 endpoint 的选项，不能凭猜测造 --endpoint。

## 已有 key 的查询和绑定

1. manage reconcile --key 原 provision key 只做云端观察并更新本地管理记录；它不重发 allocation/kernel POST。返回应保存 endpoint、spec、owned_runtime、owned_kernel、kernel_id、profile_hash 与提交计数。它会写观察记录，因此不是“完全不改本地状态”的文件读取。
2. 当原 bound profile 与 key 已获真实证明，账号 scoped run inspect-key --key 原 job key 查询原 ledger；它区分账本不存在与存在但无记录，不创建缺失历史。run status --job-id 原 job --local 查询原本地任务状态。不得用未知 key 伪造全局 absence 或绕过 ACTIVE。
3. --provision-key 必须在 manage/run action 前。launcher 从同账号 provisioning record 派生不可覆盖 profile；不能自行传 profile/state-dir/email/jobs-dir。
4. manage bind 是 mutation。没有 kernel 时，它先保全 baseline kernel IDs，创建本 key 的专属新 Jupyter session，验证不是已有用户 kernel，再落不可覆盖 profile。因此不能拿 bind 当只读占用探针；也不能将“不会重启已有 kernel”扩大成“不会增加共享 runtime 资源使用”。

## 现有 runtime 的关键限制

manage create 在 inventory 有符合要求的 assignment 时会保留该 endpoint，runtime_submit_attempts=0、owned_runtime=false；没有匹配 assignment 时才走一次新 allocation。故不能在“只允许用既有空闲 runtime”的准入下盲发 create：查询与执行间 inventory 变化可能使它分配新 runtime。必须先由 root 审真实资源、归属与影响，明确许可范围。

router 的 require_colab_ownership 合同要求原 provisioner 的 owned_runtime=true 且 runtime_submit_attempts=1。把管理层已有 assignment 的 record 接到该自动 router 并不能自然获得此所有权。原 plan/execute 也没有公开任意 endpoint/kernel override。不能改这些门或构造假 owned_runtime 来绕过；如采用手动 scoped profile，须明确其独立新执行/私有输入合同。

所读正式 manage CLI 没有“枚举所有 kernel 占用并返回安全可用”子命令。bind 内部会 GET kernels/sessions，但它随后可创建 kernel，不是安全的替代只读接口。原 key 的 reconcile 只核专属 session 来源，不证明任意其他 notebook 不忙。当前真实缺口是归属/原 key/当前占用，不能由 inventory 四字段补造。

## H2 与资源路线

冻结 H2 R2 是明确 ROG 的 saved-data consumer，不能因 Colab eligible 就把 host 静默换成 Colab。完整私有证据、profile 输入容量、真实 Python/NumPy、跨作业 retained custody、原 normal→新 proof join 均须单独闭合。此处只交正式查询与绑定合同，不请求下载私有数据、不创建 runtime/kernel、不运行 reader/模型。

## 未执行与保全

0 H、0 provider allocation、0 bind、0 science、0 candidate imports。SOURCE_SCOPE.json 明列未满足项；5份源及原 GitHub fetch 返回在 source_originals/ 与 tools/。一次 search query 422 是源码查询语法错误，不是 Colab provider 失败，原工具记录单独保全。
