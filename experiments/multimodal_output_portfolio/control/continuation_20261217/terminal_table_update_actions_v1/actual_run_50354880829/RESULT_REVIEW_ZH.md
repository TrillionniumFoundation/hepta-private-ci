# Private Terminal-table V1 工程门：实际失败原件验收

本次真实结果是 **原1200秒测试命令在编译阶段预算耗尽**。没有观察到完整编译结束、nextest开始或测试用例结果。
不能把这次结果写成Rust编译通过，也不能沿用前两个旧门的SUN_LEN、缺codex或wiremock失败作为本次已发生原因。

## 原身份与完整收件

- run50354880829 / job155341481176 / attempt1，正常GitAPI completed/failure；不是cancelled或重新触发。
- 工程事件80d660b80430a0820a7f04ac8046baedf67133b7；实际source8c4bc467385f24206fce64d2c05f9e4b4758f16b。
- source tree14ce29df470d5c07352d0cdb875ffe1744d0fd5b；format base2bc2d45fb1d138c76a51160e2e8d8b911242f66b。
- artifact17260824629，original_artifact.zip恰1295958 B，SHA256 619a79adb25cf5416fb32da961cf593f869802119fdcf10c08e6b8a765e3b94b。
- 完整ZIP Git e10c0dd5fd3fe51d8e44c510e52b4587324eaf81，与本地完整原字独算Git一致；没有把已解压清单当ZIP原件。
- 295唯一成员，解包5008359 B，全部逐字读并核CRC/SHA/Git；289个inner manifest记录与精确gate集合相等。
- 外层5件setup/workflow原件独立保留；两个workflow checksum按照固定原文件名核其真实原bytes，原绝对路径字符串不篡改。
- 正常API run原JSON、jobs/artifacts连接器原响应及56483 B完整job log另存；后两响应不是冒称未裁剪GitHub底层HTTP全文。

第一遍纯文件接收exit0，随后独立141行只读数据核对器首次exit0，1215项全部通过；没有候选导入/AST/编译/模型/测试重跑。
完整报告71bae7d12f09538122677e800e606294d4a2c50d，158039 B/SHA95b11ecfe4f47876bd131bea9729d42bb04f7dd99abbd8869afab32842b3f58d。
其tool wall0.049719623秒只计本地收件核对调用，不是CI资源时间。
ZIP转存Git时第一次base64 stdout遇工具1MiB显示上限，被判不完整且未用于上传；改为3个有限只读片段后长度1727944全闭合。
这只是本地运输读取修正，不是CI/候选重跑；最终Git SHA与原ZIP独算值一致。

## 真实命令、失败及源范围

原29条监督命令逐件JSON及双流都与receipt/manifest相符；每条最终group_absent=true。
仅第23条just_test为timed_out，timeout1200秒，实际elapsed1200.516010761261秒，exit143。
实际argv为just test --locked -p codex-hepta-bellman-operator -p codex-hepta-agentd --success-output immediate。
完整stderr122881 B，Git ca96c7be6ad3467cf2b8e9cee6fbe2d311485b3d，SHA775b8d14a3a09430fc1932c2b543d85f0aa99b90325dac46e6f20d0e9e7ad6f9；stdout为空。
保留日志最后为Agentd lib-test dead-code/private-interface warnings，没有明确Rust error诊断；warnings不等于编译完成。
没有Finished、Starting、Summary行，也没有任何原JUnit XML；实际用例计数未知，不能填0 tests passed或新增测试通过。
just_fix与just_fmt都是not_started/null；没有后处理patch可采用。
64个source pin共1067611 B的source/before_test/final三份原bytes逐一相等；完整工程helper/WF两针也相符。
两个snapshot原JSON、空source.patch/空status.nul独立核等；最终source clean且全部fixed bytes未改。
这些只证明原件身份与源未改变，不证明编译成功、测试语义正确或生产权限获批。

## 资源限制与后续边界

原helper pre-publication elapsed为1202.21015693秒；原1200命令、2040命令窗口、45分钟job的合同没有被追溯改写。
self/reaped-child的CPU/RSS只代表原字段观察范围，不能当完整被杀编译进程树CPU、独占fit内存或全进程物理上界。
postprocessed_content_tested=false、production_authority=false、scientific_trial=false均原样保留。
新private V2独立门的短/tmp、同source codex构建及90分钟有限预算是另一个已审合同；本次失败不能作为其执行结果。
本轮没有H、取消/重发、branch/ref操作；全部根因结论来自上述原件，ROOT负责统一发表。
