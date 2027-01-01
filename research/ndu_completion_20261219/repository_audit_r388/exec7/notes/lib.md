# lib.rs：完整 1–2155 行复核

1. 实际公共入口为 run_main，私有会话入口为 run_exec_session。[246、660] run_main 解构 CLI、加载配置/登录限制/遥测与 EnvironmentManager，组装 InProcessClientStartArgs 后直接返回 run_exec_session(...).instrument(...).await。[246–582] build_exec_config 的 AutoReview 回退保留原 headless_error；配置/规则失败另有已有 exit 路径。[585–658、459–478] 本文件末尾只有外置 lib_tests.rs 声明，不包含内嵌测试函数。[2153–2155]
2. run_exec_session 选择 human/JSON processor，构造 Review/UserTurn/ForkOnly，LocalImage 与 Text 实际进入 UserInput，再转入 TurnStartParams.input。[681–799、954–1029] ForkOnly 的无 prompt 路径拒绝 images/output options/ephemeral。[748–777] 这些是真实 app-server 输入接线，尚不能证明 NDU/HCSN 初态消费了媒体。
3. 正常循环处理 Ctrl-C、server request、notification 和 Lagged；error_seen 在匹配主线程/turn 的不可重试 Error、Failed/Interrupted TurnCompleted，或 server-request 处理返回错误时置位。[1033–1130、1795–1936] 正常结尾仅警告 client.shutdown 失败，调用返回 unit 的 print_final_output；error_seen 为真则 exit(1)，否则 Ok(())。[1133–1141] 因而成功 turn 后 -o 文件写错误被吞的 P1 调用链成立；未执行此反例。ForkOnly 另有 963 的最终调用，但其先前禁止输出选项，不能当本反例。
4. should_process_notification 对 Error、Item、Model、Usage、Turn 等按主 thread/turn 精确过滤；ConfigWarning/DeprecationNotice 无条件通过，Warning 可无 thread_id，Hook 的 turn_id 可为空。[1406–1464] 所以旧“只处理 primary thread+turn”过宽，必须保留这些例外。另一线程的 TurnCompleted 不会触发本循环的 processor/shutdown。[1083–1123、1450–1452]
5. maybe_backfill_turn_completed_items 只对非 ephemeral 且 TurnCompleted.items_view != Full 发 ThreadRead(include_turns=true)，成功找到相同 turn 才替换 items，失败仅 warn。[1466–1531] 1472–1475 的“保证 turn/completed”是该函数注释表达的上游合同，本轮没有复核其全部队列实现，不能把注释升级成独立证明。现存 completion_backfill_tests.rs 定义了 child 先完成、主 turn 后回填的真实 binary/mock 测试；本轮只读定义，未执行。Lagged 不自动证明最终消息已丢，也不自动证明回填必成功。
6. next_event()==None 在 1066–1068 直接结束循环；其是否为异常结束须另读 InProcessAppServerClient 的关闭/错误合同，保留义务而不新增未证 P1。latest_thread_cwd 经 parse_latest_turn_context_cwd 对 rollout 全文 read_to_string 后反向找 TurnContext。[1548–1572] 本批只记录这一分配形状，不引入任意 cap。
7. load_output_schema 读取 JSON，错误以原 exit(1) 处理。[1938–1962] stdin 路径显式 read_to_end；decode_prompt_bytes 去 UTF-8 BOM、拒 UTF-32 BOM、按 UTF-16 BOM 解码，否则严格 UTF-8；非空及 OptionalAppend 行为由后续函数处理。[1964–2121] 这是输入处理逻辑，未运行编码测试。
8. 本轮完整复读 1–2155；四消费文件的 0468 current 同一性仍引用原 CURRENT_IDENTITY.json。原 audit7 三份外置 support 测试均只读、0 新 canonical 信用/0 执行；本次复读不增加七文件之外的计数。token usage 通知在此是输入给 processor 的观测，没有物理费用标定消费点。

更正：撤回“内嵌测试”、无例外主线程过滤与已独立证明 backpressure 保留完成通知的表述；保留 P1 的精确正常返回链和未运行边界。
