# faa504 / d801 测试后继独立审查

## 状态

固定对象是 faa504510eb7c1b10a70f70bfb92b8cb2eca9bfc（父116abe9，tree96d7f9b32d1dc1586af35aa49fbc98b36d1a74b8）和d8019117100aa75996f1ffd7ba9e94ac510b6537（父3c3f6e5，tree1e8e70583d266d2cb0f0d48b1c3770e6a7ae2457）。五份改动Rust源码已全文读取并实际重算Git blob/SHA256，全部匹配。固定URL与逐文件身份见同目录回执。

未发现这些测试差量的确定新增放行缺陷。这是静态审查：0 Rust、0 CLI构建、0模型/MCP、0新CI、0格式化。独立403队列已报告的Document序列化编译问题仍须另外修复；本审查不把共同生产树写成可编译或运行通过。

## faa504：真实错误来源owner

原DriverHost在启动Agentd前已经注册并打开31号独立store；轨迹owner为32。新增helper沿原Fleet/layout打开31号原store，核owner等于consumer并不同于轨迹store。CognitiveStore::open核数据库owner，owner_agent_id是公开API。没有改HOME、复制Memory或伪造Replay。

采纳前只替换source owner，原publication、mutation owners、selection/successor都正确；要求Source/无adopted receipt，比较state、bundle、bundle head、ACK和实际CURRENT manifest，正确来源之后仍有效。实际adopt_published先复验来源才调用owner.adopt，故是提交前拒绝；AfterAdoption保留已提交回执的语义未动。

采纳后分别传(other,correct)、(correct,other)，各要求Source/attempt None，然后(correct,correct)完成原数值和身份正例。生产按next、training分别复验后才调用head owner，两个参数未相互遮挡。每次拒绝后复验current，再复验两份正确来源。attempt None仅表示未进入这一次head-owner API，不能抹除之前teacher/MCP、捕获和物理encoder成本。总体MCP/模型请求仍2/4，顶层仍4。

关键位置：tests/external_mcp_cell_adoption.rs69–106；support/external_mcp_adoption_controls.rs75起；原DriverHost166–176；Memory cognitive_store.rs321–372；Worker external_mcp_cell_adoption.rs93–116与prediction.rs94–137。Replay read_observation显式核owner，原revalidate_shared_experience再核owner及最新政策。

两来源前后读不是联合原子撤回事务；postcommit竞争、返回瞬间撤回一致性、跨运营商成功部署和跨进程恢复仍未验证。

## d801：原模型专用合同

固定core/tools/spec_plan.rs116–125仍给hepta-infer-worker空registry/空tools，身份只减少权限。三份改动是测试，没有改client name、生产权限、依赖或turn/start authority。四场景分别保留独立真实Native/home：single、empty、multiple、negative service arguments。实际HTTP请求逐个要求tools=[]，逐原call ID读取function_call_output，核精确unsupported文字且success不为true。实际MCP handler与原projection calls/failed/events均0。Failed现在准确表示负服务参数提案，不能称真实失败工具调用；teacher末态文字不作成功证据。

原responses.rs334–399先按type/call ID查找，缺项立即失败；content_and_success对字符串/数组不伪造success，对object读取实际字段。success!=Some(true)还有精确unsupported文字共同约束，空字段不能假通过。

四个encoder负例仍经过原capture/Memory/Replay、选定两矩阵和FinalUse准备，原parser以CallCount拒绝空投影。保留解析成本、encoder attempt None、backend entries/projection invocations=0、execution receipt None以及原WAL sequence0。准备和解析不被算成0成本。

## 第三个HTTP请求不会被旧mock吞掉

原mount_sse_sequence同时设up_to_n_times(2)/expect(2)，测试完成原turn并核requests.len()==2。原ID幂等重放还检查模型请求数不增，之后才安装新的max1 once-handler。

Cargo.lock精确锁wiremock0.6.5。该版本官方MountedMock::matches在达到max_n_matches时先返回false，不调用任何matcher。旧sequence因此不能记录或响应第三请求，ResponseMock matcher的记录副作用也不会发生。这与同优先级排序无关。

新once-handler真实HTTP记录出现后才取消原token；10秒屏障超时也取消后失败。30秒响应延迟只保持HTTP未完成，不充当发送证据。最终仍要求真实Cancelled、无capture、once恰好1次、tools空、MCP0。静态检查不证明调度/取消时延/关闭行为或原60秒规则下运行成功。

原responses helper blob2cf6d04c060377dbc466b4aa77983d29b99a29d0：ResponseMock704–715；once1055–1061；base1081–1087；sequence1546–1585。lock blob4f6811961617b3aae4add73e3d1ac53d844937e7；wiremock checksum08db1edfb05d9b3c1542e521aea074442088292f00b5f28e435c714a98f85031。

官方固定源码：https://docs.rs/wiremock/0.6.5/src/wiremock/mounted_mock.rs.html#43-53 。本次只读取该库源码，不运行外部代码或新增依赖。

## 原失败和覆盖边界

native_q24_encoder仍18顶层（含4个model-only MCP拒绝），native_public_mcp_projection仍1顶层。五个名称按真实合同改名，没有删/skip场景。普通成功MCP由external_mcp_cell实际effect-owner路径承担，本审查不把它写成通过。旧用例想覆盖的真实MCP完成乱序、真实副作用发生后取消，仍需普通外部owner回归，不能用模型HTTP取消替代。

原CI11 source1526946ea08eeb388925e570ac286d2c4ae7acb2、run52884739967/job163721927327的5失败与无fix/fmt保持在9259b8174b97ac7763dcfdcb09c4646fb40ccb25。42ca/3a的4+3实际通过和原编排失败、403的编译失败都保留各自source/run身份。此次不改原结果或宣称未来31项资格已完成。
