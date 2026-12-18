# 首 12 前向失败与自然 E 加载报告：最小 JSON 修复

## 1. 已发生的结果及证据边界

本稿只修报告编码和普通异常的保全；旧 source、job、失败输出均保留。
实际 job `1a28ad94601-774e-64df` 终态 failed / exit 2，未超时、未取消。
完整 stdout 只有 publication TypeError 和 forwards=1 / gate=false；stderr 只有加载进度。
stderr 的 1376/1376 表示权重加载进度到末尾，不等于 12 前向通过。
原输出仅 11 文件：8 个媒体、media.json、forwards.jsonl 和 vectors.f32le。
唯一 forward 行为 text/base/index 0，hidden shape [1,10,768]，language=1、vision=audio=0。
该行 920 B；对应向量 6144 B，原输出已经逐文件接收。本文没有导入模型或复算向量。
没有 progress.json、result.json、ZIP 或进程内 R 的原始副本；原 primary traceback 未恢复。
CPU/RSS 因最终结果未出版而未知，不从加载进度或 H 时长推造。
完整失败归档 DELIVERY：ea2f894126561df0a17a293e46ceb11214ba3f41。
终态：ceb1caebc59fbc6b0d1da7c64db86912616417a0。
stdout：f13020e5c75a2f9a0bab9c2c1c6239dc532b87eb。
stderr：d095462be1735615713b3b4ca1198c611bacfbea。
原 forward：f50012c64dbeb16673292e9617f617247b86c7d4。
原向量身份：d30dd309914234e13c83842d97824f8fbbc79764 / SHA256 991e7f852819d18b2797041c8a4f743f1e8e36adc5ef3a5bee36f0591f1fcf44。

## 2. 原字定位

原 worker addcc972aa8efa5e0e042fc5db1e13fa235c9ec8 将 loading 原对象存入 R。
第一行向量、forward JSONL 已 fsync，随后 R.forwards=1，再调用 save(progress.json,R)。
save 使用 allow_nan=False 的 json.dumps，未定义 set 转换；最外层最终出版又 save(result.json,R)。
固定官方 Transformers c4c4605f961877852b89b97478536bb3a26b6fd1：
- modeling_utils.py，Git 1de78cec46c43b549e4dba23b14f040acc70a6a1，第 4376–4377 行调用 loading_info.to_dict()。
- utils/loading_report.py，Git 8d7e71944fa9edc98d94a0601783b3390cd39cde，第 176–194 行定义并直接返回 missing_keys、unexpected_keys、mismatched_keys 三个 set 和 error_msgs list。
- 同文件第 289–318 行还保留 error/conversion/mismatch 的上游拒绝；本补丁没有修改上游。
即使三个 set 都为空，json.dumps 仍不支持其类型。
因此原件、语句顺序和固定官方源码支持“首次 progress 序列化失败，最终结果再次被同类序列化失败遮蔽”的定位。
这是源码与实际前缀合并的因果分析，不是声称已取到原 primary 异常栈。
两项官方源码是在固定 commit 下实读，未新增为本次已执行机器文件逐字测量；原 10 个 TF 运行时源针完全不变。

自然 E 原 22249997742a955bb436b7a5866dda7aed898759 也直接保存同一 loading。
其未改的 support 596b95927f701b6469535990a843d64197625f70 第 38–39、161–172 行最终 canonical(report) 也不支持 set。
自然 E 尚未执行：这是已实读调用链中的预先阻断，不虚构一次 64 前向失败。

## 3. 允许的变更

两个新 worker 使用逐字相同的两个小 helper。
loading_info_json 只对 metadata 做严格 JSON 往返；default 只接收 exact built-in set。
集合元素按严格 JSON 字符串排序后保存为数组；官方字符串集合和 mismatch 三元组的全部元素保留。
tuple 经 JSON 表示为数组，字典键和 error_msgs 顺序仍保留；不使用 str/repr 默认降级。
NaN/Infinity 或任何不受支持的对象仍拒绝；不丢键、不清空错误、不切除失败字段。
R/REPORT 只在转换成功后持有 JSON 原生值；原 loading 对象未修改。
随后对原 loading 的 missing/unexpected/mismatched/error 四键完整性检查逐字不变。
非空错误仍在任何新前向前拒绝，并可保存为数组形式的诊断。

primary 异常按旧规则写入 R/REPORT 后，先向 stdout flush 一个严格原生 JSON 摘要，再进入最终出版。
若出版再失败，以独立原生字段输出另一条诊断，避免再次序列化原 R。
摘要保留 error_type/error/traceback 的两端；上限分别 64/256/960 个字符。
middle_omitted 及 original_character_counts 明示截断，不能把摘要当完整 traceback。
first12 的原 R 完整异常字段不改；E 的原 error[:2048]、traceback[-16384:] 上限也不改。
在 E 的 primary 摘要中，计数指上述已入 REPORT 的字段；没有宣称恢复此前被切除的部分。
每条新增摘要的字符上界使 ensure_ascii JSON 小于 16 KiB；不新增输出文件。
这只覆盖能走到普通异常处理、stdout 可写且仍有时间/资源的路径。
SIGKILL、宿主失联、内存耗尽或出版期限中断仍可能没有最后 JSON；原已写文件不被删除。

## 4. 不变的科学及资源合同

first12 的 8 媒体字节构造、4 base + 4 control + 4 reverse-repeat 顺序、全部 processor 参数及 pooling 不变。
12 次真实 forward、1e-5 norm、1e-6 repeat、tower/shape/finite/token/tensor 检查逐字不变。
模型 revision、15 资产前后哈希、V6 lock、原 10 个 TF 源针、CPU F32、thread/seed/确定性设置不变。
内部 science 540 s、publication 30 s、570 s 总检查不变；ROOT 正常 H 外层 600 s / 12 GiB 不扩大。
每 JSON/文件 262144 B、原输出总 1048576 B、ZIP 1572864 B 上限不变。
成功输出 schema、14 个 ZIP 成员、最终 stdout、receipt 字段及全部 false 业务主张不变。
first12 只读接收器另建一个新候选：仅 WORKER 的 bytes/Git/SHA 三元组改绑新 source，全部验收代码不变。
旧接收器与旧失败不覆盖；新接收器也不能接受只有一次 forward 的旧结果。

自然 E 的 16 × 4 = 64 个真实前向、原损坏输入、四媒体算法、所有阈值、初始信息隔离和 8 MiB 输出上限逐字不变。
P、media、support、codec 四个源的原字节不改；五源闭包只更新 E 身份及修订说明。
P 的输出绑定整个 source closure，因此将来 P/E 必须共同使用新闭包，不能把旧 closure 的 P 结果静默接到新 E。
原 output 文件数量与路径不增；没有用 first12 合成行代替自然 bank。
实际自然原件、P/E 父门、模型/环境及正常 H 来源仍须 ROOT 按独立合同准入。

## 5. 静态验收与下一执行边界

EXACT_DELTA.json 保存 first12 四处、E 四处、receiver 一处精确替换。
逐块前向重放及逆替换都与各自固定原字完全相等；不以 AST 或运行代替该证据。
两新 worker 合计 729 行，按独立 source 阶段提交可保留每次 <800 行的合同；文档/机械闭包另账。
当前候选未 AST、import、compile 或执行；没有新增 forward、RNG 或科学样本。
不对这项报告修复另建模型测试或宣称所有后续模态一定通过。
ROOT/peer 审完后，如安排新的正常 first12 job，必须使用全新 task/output 路径和新 source identity，旧 job 原失败保留。
CLI 四参数未改；模型目录、API 原字及 V6 runtime lock 仍沿原成功来源。
正常终态、完整日志及全部实际新原件到齐后，才可运行新只读 receiver。
自然 E 的新 source 只消除此报告阻断，不代表其前置数据或执行准入已完成。
