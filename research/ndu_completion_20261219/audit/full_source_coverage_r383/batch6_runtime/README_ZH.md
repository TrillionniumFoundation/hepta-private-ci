# 固定85f执行输出与生命周期审计：6件增量

## 范围与结果

固定语义审计提交为 85f378d4738b655294ff3b31647a2817ba87232c。本批逐字全文审阅6个原先remaining内的第一方文件，共99,376 B；完整原文、逐件notes和path/OID/size/SHA256均在包内。父包02395103065110f05e417263a7c0f6f7e7d7b4ce已经Root在bb8059def91f1c7bcf7481461c741c99144c98cf接纳，父统计1662/3898、remaining2236。本包只提出6条delta，暂不自行更新全局接受数。候选remaining2230的精确序列身份见MEMBERSHIP_DELTA.json，不重复塞入整份父/后清单。

实际新读：core exec_env.rs、spawn.rs、exec.rs、sandboxing/mod.rs、user_shell_command.rs，以及app-server command_exec.rs。支持源不计新增：unified_exec.rs和unix_escalation.rs全文、tasks/user_shell.rs全文；exec_tests.rs与shell-escalation/escalate_server.rs只按SUPPORT_READ_SCOPE中指定范围审核，虽保留完整原件，也不冒称其全文已审。其它外置测试未读/未运行。

## 当前适用性

本轮只读main ref固定到d9510860b5238cfa7aab6b9f272104bfba8c4d4d。exec.rs、spawn.rs、command_exec.rs、unix_escalation.rs、tasks/user_shell.rs均与本批85f原件同字；CURRENT_APPLICABILITY同时保存research71c08两核心源身份。此接合只涵盖列出的路径，不扩大固定85f的分母，也不声称current-main整仓已审。

## 可实施修补点

1. core consume_output在2秒I/O排空到期后abort reader并返回空vec，已读前缀丢失。真实生产入口已经从UserShellCommandTask接合到ShellTool捕获、完成事件与上下文保存；旧测试包含printf hello/后代持管道，但只验及时返回，没有前缀断言。最小后继应保持原timeout/cap/exit语义，令reader在排空取消时返回已保留字节；发送delta等待也须受同排空停止控制。该交错是source反例，0运行，不是已观测数据事故。
2. spawn_child_async在TRACE启用时记录全部允许env值。未读任何现场秘密，也没有声称实际泄露；小修方向是只记录允许的非敏感元数据/数量，并用哨兵环境值对真实tracing路径做回归，child环境保持原义。

CALLER_CORRECTION_ZH.md保留一次简报的更正：zsh-fork安装trait实现不等于run在当前入口被调用；最终可达性依据是tasks/user_shell。普通app-server Unix pipe有独立watch排空并返回已缓存字节，未将其混入core缺口。

## 成本与权限边界

这些源记录或传递物理duration、stdout/stderr和会话事件，没有把物理时钟变成经过标定的NDU费用law。FullBuffer明确是可信内部无字节帽/无执行到期profile，不能被误写为全路径统一有界。没有改变沙箱、审批、进程树权限或model接口。

## 验证与保全

本批只有Git读取、全文语义审阅、字符串身份和集合接合；Rust/AST/H/模型/测试/普通ref写入均0。所有回归仅为后继设计，正常crate门仍UNRUN。完整包以immutable Git blob保全并whole-fetch逐成员回读。Library落盘在本地执行环境恢复后续接，当前不虚构Library成功。原H未知/离线回执与448/c43冻结门不变，本包不派发任何请求。

## 根接纳

根已核46项完整内容/集合/当前身份接合，接受新增6件；固定85f范围为1668/3898，remaining2230。此数字不是current main整仓完成度。源码审计与正常Rust运行资格分开，后者本批仍未运行。见 ROOT_REVIEW.json。
