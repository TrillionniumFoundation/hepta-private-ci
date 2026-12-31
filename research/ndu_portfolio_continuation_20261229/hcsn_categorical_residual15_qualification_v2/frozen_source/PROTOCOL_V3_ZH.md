# Residual15 cohort2：同调用归档与返回

## 首次 cohort 的真实状态

第一次唯一科学已以工具终态 c55a0a / exit0 完成，15=4正+11拒绝、science 0.110944773s、outer terminal 0.892923998s、ECHILD成立。实际科学113件173120B；ROOT独立检查126个pre-manifest原件。随后actual/source/host三根在环境重置后消失，未取得完整ZIP。后置collector错误地允许空rglob，输出2成员空归档的passed不代表科学原件已保留，原错误和首次成功观察均保留。

完整来源：旧source26包8719c4d83ecd46029bf076f79d7593572c1313ff；首读/缺口5c79e2b3de1354dfe303beb27837d82dbedc36ee；ROOT观察dbe051566756a48d5945e7512345b18bd965829a；首次审查01cec14f5ac12fba22cda407427a8f007aea02c4。history/cohort1_source保留旧26文件原字节，旧max1不追改。丢失NPY/JSON原件不能由摘要或重算冒充恢复。

ROOT已明确授权准备新的cohort2以关闭交付缺口。新request=ndu-residual15-local-cohort2-ca8ebade3ce1-v1，prior observed science=1，所有路线科学总上限=2，当前cohort至多1次。新actual和host路径独立。实际执行仍需要本轮具体授权；无自动重试，不重放旧UNKNOWN，不运行自然训练。

## 未改变的科学

原final9packet419213b63e439cf95ffee4486fddf711d5de6447全部原字节保留，5活动源不改。15输入、lambda/阈值/128更新/8回溯、14fit/5prob、2个Decimal80/128步数值参考与60秒科学clock不变。原4正例/11拒绝的动态writer闭合沿用已审result_checks；299是上界而非成功件数。NPY仅保留字节，不由运输反序列。

原acb21fda completion_supervisor和6385e03d actions_io逐字复用。CPU0、每进程硬AS2GiB、硬FSIZE2MiB、6线程环境变量=1；aggregate cgroup=false/null。原child70秒、inner alarm84秒、inner90秒继续。新增CAPTURE外层以自身起点检查完整90秒，包含归档/传输flush；不会因内层重设alarm放宽整体最终时限。完整边界仅AS-only，不冒充全树2GiB。

## 同调用取回

CAPTURE_AND_RETURN先创建本任务fresh host根，重定向自己的stdout/stderr到create-only原始文件；在同一OS进程调用已审LAUNCH_ONCE.main。科学child仍由原subreaper监督，只有一次原qualification入口。

main返回或抛错后，完整flush/fsync、恢复原FD、关闭所有日志FD，再由waitpid/ECHILD确认无后代。每项清理都尝试，完整操作在Failure保护下；首错及tb不被诊断/关闭错误替换。失败也尽力保留实际已存在的原件，但成功必须有非空actual和四个原success gate；不能再次把不存在目录的空枚举当成功。

archive_wire读取静止后的全部actual与闭合host原件，核原字节/容量，生成ZIP，完整CRC和逐成员字节回读，然后重新检查原件未变。所有原始科学NPY、events、RESULT、Q及资源/源前后/监督/失败文件均按实际存在完整收取。输出完整ZIP；不重生成任何结果。

静态源码、四BUILD输出及全部cohort1历史在执行前作为完整Git packet保全。AUTH必须绑定complete_source_packet_blob，该字段在科学入口前检查。ZIP保留完整静态identity表、原freeze，以及actual内RUN/AUTH原文；不重复装入已持久的全部静态正文。当前AUTH本身在actual/EXECUTION_AUTHORIZATION.json，属于完整原件；它不在产生它之前的静态packet内。

ZIP以RESIDUAL15_BEGIN / DATA序号 / END的ASCII framing进入工具原始返回。每DATA最多4096个base64字符，BEGIN/END含长度和SHA256；receipt的完整原始字节也以base64发送。最终工具exit0、完整END和逐帧独立解码校验共同构成成功。即使随后/tmp消失，orchestration store中的完整ZIP仍可写入immutable Git和Library。

## 互不混淆的容量

科学及inner包装输出仍单件2MiB、原件16MiB/1024，原inner为两host流保留4MiB。静态源码≤1MiB。新增inline ZIP≤128KiB，ASCII wire≤192KiB；两者是独立运输帽，不能叫原件quota。超过ZIP/wire帽会非零保留失败，不放宽原科学或偷偷重跑。

完整读取的原件+静态+archive+wire采用20MiB保守总运输上界；具体量在收取后分别报告。所有raw文件都有各自长度/SHA，ZIP自体不可能包含自身或其随后产生的wire。ARCHIVE_RECEIPT原文在BEGIN中单独携带；后续工具终态和wire原文也单独保留。

orchestration执行工具时max_output_tokens=600000，先存每次工具原始输出；若返回session，只观察同一session。完整wire一旦可读就立即保存ZIP为immutable Git blob，并逐字读回base64；不得等模型下一轮才尝试从/tmp收取。Library可由已返回ZIP字节恢复，不再需要科学原目录。若carrier被截断，明确失败，绝不造齐缺帧。

## 取回器与边界

RECEIVE_WIRE.py为独立stdlib数据工具：严格LF/帧序号/唯一BEGIN-END/base64长度SHA、ZIP安全路径/CRC/成员SHA和所有原始清单闭合；0NumPy、0候选/参考/数组load。它仅把收到的完整ZIP及其原件原字节保存，不解算任何算法。

最终只能说明固定合成残差头资格。自然数据/HCSN/model/特征梯度/旧训练全为0；严格实数误差、自然校准、质量净收益、完整物理成本仍null/未证。cohort2须另列成本，累计两个科学cohort不可写回为一次。
