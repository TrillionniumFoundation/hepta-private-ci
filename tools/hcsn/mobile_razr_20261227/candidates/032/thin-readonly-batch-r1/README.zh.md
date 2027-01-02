# 032 只读 App 薄批量调度器

## 当前交付状态

源码与针对性 HOST 验证已完成。本次 controller invocation、subprocess 和 phone operation 都为 0，真实 App 批量测试尚未执行。当前 Calculator032 原任务仍须由根协调器完成原 owner 清理；不能用这份 HOST 资格结果绕过该阻塞。

运行源 readonly_batch032.py：21704 B / SHA256 29d11b70e067959c0690e87616fa6866fe92874df300844cdab1d2f12a305155。

qualification-r1/RESULT.json：4584 B / SHA256 ad844170b9a094da902785e08d99fba2430c51bd653ebf5ddeddf90b7fff0a44。
实际 HOST job 1a2d465362c-5600-3c8a，22 checks / 10 expected refusals 通过。测试包含当前真实 Calculator terminal 失败，其他选择器反例明确标为 HOST synthetic，不代表手机通过。

先查过现有 032 目录，没有可复用的批 runner；控制器作者也确认先前 14 包计划被真实失败中断。本方案直接复用冻结原控制器，不复制其设备操作实现。

## 固定原入口

- controller：/home/qq/hepta-razr-d1b5e200-controller032-readonly-r1/source-r2/readonly_controller032.py
- controller pin：48547 B / ca580fd76e7dbb996833292fb8793bb24a8ce35febc64ea08e7371dda612e61f
- 同目录 APP-LAUNCH-POLICY.json：53449 B / 1a5b597df66e7523604ecda75137931d3b0efbce7f35fdd0a715228bf67cd4e0
- 原 BASE：438214 B / 7b3c3492db0511e944f1040745c71e294a091797abb6877905fdd485ee5b7f51

调度器唯一子进程入口是 /usr/bin/python3 -B 加上述固定 controller。所有 create、capture、tap、scroll-apps、release 都保留原 lock、无线 hardware/boot、当前 APK、120 秒 inspection、最终 AX 1.5 秒、原 900 秒 helper 和 90 秒 inner lease、禁止 display 0/1、原 once、busy census 与原资源释放逻辑。

程序没有 ADB transport，没有目标 App 输入，没有模型 Start，没有权限授权或策略扩大。每次 controller 调用前检查全局 NPU UNKNOWN-CLEANUP 路径缺席；任何对象或检查错误均不得放行。

## 调度行为

每个包创建新的独立 controller session。选择器流程为：

1. 在 HOST 调用原 capture，读取该次实际 INSPECTION、PNG hash、完整 AX 和 STATE-AFTER。
2. 从原 focused Hepta window 唯一匹配“选择其他工作资料应用”。
3. 在原对话框中唯一匹配实际标签加“ · 工作资料 10\n当前 policy package”。包名必须已经属于冻结 policy。
4. 必要时用原 scroll-apps 的真实 ListView bounds 和 title 浏览；每次滚动后重新 capture。最多 24 次，并检测当前页面重复；无匹配、歧义或未知状态即停止。
5. 在新的实际 inspection 中唯一匹配“查看所选应用后台首页”，只通过原 tap 派发一次 Open。
6. 仅观察原任务。只有在原 initial-view 文件已出现、原 journal 仍在可 Stop 状态且尚无 terminal 时，才可能通过实际唯一“停止”按钮执行一次原 Stop。
7. 原 inner terminal 和 current_absence 严格成功后，才调用原 release；其双波 outer display/task/process absence 也必须实际通过。

capture、匹配和随后的 controller tap 都在同一个 HOST 作业内串行执行，不把 AX 搬到远端对话后再等待点击。真实 frameSHA、节点 bounds、节点 id（若存在）逐次传给原入口；原入口仍会执行自己的最终新鲜性复核。

默认使用原 policy 的全部 14 包；--package 可重复传入以选择其中一个不重复子集。没有参数可输入任意 UI 文案、坐标、ADB 命令或非 policy 包。

## 当前真实失败的处理

已使用下面三个不可变原件做 consumer 验证：

- STATE-AFTER.json：34263 B / ec3440f26973b95af93bebc7b364c4e3e34518b511ff3805f87047bad264d1d5
- OBSERVATION.json：5300 B / 1078784387f356848ef6b37dbb3d4f560e4768fab8ccbae07c4aeae80ad10d11
- 原 terminal RESULT.json：732 B / 836185a75618d65b986059b8806beef6e6827f8b661a8b6385649b5428acae8f

这一原件中 phase 仍是 AWAITING_ORIGINAL_TERMINAL，final-journal 尚不存在，但原 terminal 已明确 cleanup_known=false。调度器先检查该 terminal，立即停止整批；不会等待其他文件来覆盖原失败，也不会因为 capture passed 就宣称首页或清理通过。

任何派发未知、原 evidence 拒绝、cleanup_unknown、原 caller 异常或包间外部 STATE 变化都停止整批。未开始的后续包记录 NOT_EXECUTED_BATCH_HALTED。若 create 在原 pre-helper busy/lock/其他 admission 处拒绝，则 reason=NOT_EXECUTED_PRECREATE_REFUSAL，表示目标未执行；HALTED 是批次状态，不把该包算作 App 测试失败或成功。不会强停已有他人任务。

批次没有 resume 或重放功能。Open、Stop 继续由原 once 限制；不自动发 recovery。需要恢复时由根协调器单独使用原 session、原 controller 的一次普通恢复入口，原失败继续保留，不把恢复改写为业务成功。

## 冻结 scroll-main 的实际限制

当前 controller parser 没有 --end-x / --end-y，并把这两个值固定为 None；原 scroll_main 又要求四个整数。因此冻结 CLI 的 scroll-main 当前不能完成手势。

调度器没有绕过这一问题或修改冻结 controller。若 Main 的选择/Open 按钮不在可见视口内，会明确暂停。scroll-apps 仍使用原能执行的 ListView 手势接口。若今后修复该 CLI，需要新源 pin 和最小复核，不能给当前版本强填通过。

## 根协调器运行格式

源码位于：

    /home/qq/hepta-razr-d1b5e200-readonly032-batch-r1/source-r1/readonly_batch032.py

--dex 必须填写当前手动先导使用的原已资格 probe.dex 路径；程序将检查原 111940 B 和冻结 BASE 中的 DEX_SHA。以下 ORIGINAL_DEX_PATH 是占位项，不能原样执行：

    /usr/bin/python3 -B /home/qq/hepta-razr-d1b5e200-readonly032-batch-r1/source-r1/readonly_batch032.py --source-sha256 29d11b70e067959c0690e87616fa6866fe92874df300844cdab1d2f12a305155 --name host-plan-r1 --dex ORIGINAL_DEX_PATH --check-host

--check-host 只读取固定源码、policy 和 DEX，生成 HOST 计划，controller/phone invocation 为 0。

真实批次只有根完成当前 owner 清理、确认可继续后才能以新的 --name 和 --execute-once 启动。调度器自身不添加 controller 超时、kill 或 lease 续期；原调用仍在运行时，后续包不会被派发。根不应以会杀掉原 controller 的短外层 supervisor timeout 包装它。

## 输出与结论范围

每次调用在 step-NNNN-command 下保留完整 INTENT、CHILD、原 stdout/stderr 和 CALL.json；原 controller session 下全部日志保持。外层 stdout 仅输出小型调用摘要和最终 RESULT 引用。最终 RESULT 逐包引用原 inner observation、原 terminal、原 release；business_goal_verified 始终 false。

全部 readonly initial-view 检查通过仅代表原受限首页观察及释放完成，不能称为购物、航班或备忘录业务完成，更不能称为新模型/NPU 资格。
