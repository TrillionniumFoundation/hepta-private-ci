# Desktop V5 独立执行交接

本包仅完成源码/AST与原件身份检查，尚未运行 installer、builder、classifier、F、R 或 H。科学入口冻结为 `science/SOURCE_MANIFEST.json` 的 08d556f631d689cfe848875113219d45bd98290c4d4d29dea8ea05c7f3c4607a；53 payload、54 ZIP成员、25 Python。外层两个控制 Python 独立 AST-only。

## 原件与新版本

V4 两失败 F 的完整正常请求、start、终态、两流和 RESULT/RECEIPT 在 provenance/V4_F02、V4_F03，错误/日志没有改写。新 V5 输出 root 为 `/home/qian-qi/HeptaRuntimeTasks/ndu-desktop-projection-29c21622-v5`，新 installer/CONTROL/F/R keys 均含 v5。两个 F 的科学失败不能由 stderr 分类恢复为 success。

唯一复用的执行资源是 V4 已成功 preparation job `1a2bcb607c7-49c7-8869`，其实际 binding 为 1787 B / 384ca5b2517d9a290f1840133ded59aa521ad4e66d7a74761f046cb2cb922bbb。所有当前源码、环境、Python、模型、库存及原正常/归档依旧逐字核查。V5 自身没有准备 action，没有网络或 pip 入口；不会复制原模型。

## Root 的合法顺序

1. 全文审新六控制文件、六差分和独立同行报告。核 complete SOURCE ZIP 与 manifest。
2. 只派一次 `metadata/NORMAL_INSTALL_REQUEST.json`。该请求使用正式 `stdin` 字段，脚本完整嵌入 args，原 ZIP完整base64位于stdin；300秒 normal、180+60内部、CPU120/150、AS1GiB、0候选。
3. 将实际 installer 的 request/start/status/logs 全保留，核 exit0、54成员、25 AST和源码前后同字。未知 START 对账，不换 key。
4. 在本地只运行 `controls/BUILD_FORWARD_METADATA.py` 一次，参数由 `metadata/ROOT_EXECUTION_SEQUENCE.json` 明确给出。它仅读取实际 prep binding、原packet身份、所有冻结源码并 create-only 写两行 intent/CONTROL请求；它不声称独立验收 prep，也不执行模型。该科学门仍由 DESKTOP_ENTRY 每次完整检查。
5. 原字发送两份 intent 到新 V5 root，逐个执行新 CONTROL 并保全其全正常原件；只使用实际生成的 binding 和 NORMAL_REQUEST。然后由 root 分别执行新02/03 F一次。各行一个逻辑核心，所有模型数学/精度/原输入与预算固定。
6. F 成功后，保存其全 normal、原stdout/stderr、完整receipt/RESULT/typed/ZIP和SOURCE前后。新 admission 只把满足限定完整 Loading weights 语法的 stderr 标作诊断；任何异常/额外行、失败normal、typed失败仍拒绝。禁止擦除或改名为旧空 stderr 通过。
7. 原58b6 samepoint的19源码 pins仍逐字满足。新版本外部 point/ten-R metadata必须明确选择V5 wholeMF、V5两真实F和旧V4环境来源，所有root-review/ACK/ticket来自真实原件。每列 R 独立 normal/cwd/key；未经原同点返回及新normal不填success。此包中的 R 模板保持空实际槽，不代表已准入。

## 确切资源与成本

每个F/R为1200秒work+180秒closing，CPU1260/1320，AS16GiB，96MiB归档，单线程/单核，H normal1440秒、memory16GiB、cpu_quota100、nice15。新两F各12边界调用/42capture/44frame；随后十R各9边界调用/29capture/29frame。R不得重放foundation；4Linear+4pool+1共享W VJP，五列两行分别保全。旧失败两F的实际已发生计算独立留存，不计作新F返回、不抹除成本。

所有绝对截止与create-only门继承；截止来不及封口时仅认已经同步的原件，不伪造成功receipt。installer与CONTROL的异常分支同时清success状态，最终success合取无error，避免已设置ok后抛异常仍返回0。
