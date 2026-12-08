# 历史 stage 前后读：严格原件 join，原生测试待执行

此阶段在原 `73fd003` parser 上新增独有子模块 `policy_tool_stage_read_evidence_v2.rs` 和7个边界测试。只接受三条原 public body（read→stage→read）与三份完整原 ATTEMPT、各自 SHA 及已知原 PLAN SHA。来源校验在 owner 侧进行：完整 attempt 字段/canonical字节、原 private request SHA、去除私有 schema/commitment 后的完整公开 operation/arguments、原 public_ids 和原 read_intent 都要逐项一致；三 index 必须连续、private world commitment相同。PID只是保留的原审计字段，不充当身份或权限。

条件关系证明：前读给出干净暂存、输入x、durable version v和stage_revision r；stage请求必须同时要求(v,r)，原ACK必须是(v,r+1)。后读必须仍有同x/v、exact r+1，以及Some(y)、staged_base=v；对象、context/revision、world、episode必须相同，三source/request identities不同，resolution均为历史new。假定这些是同一个真实、无回滚、按声明原子规则运行owner的完整观察，任何其他成功stage/discard/commit都会推进r，不能同时满足后读的r+1，因此可把已观察到的y归给该stage。相同数值的ABA也会推进r并被拒绝。这里的new仅描述原事件；它不证明今日fresh/current。真实custody、原intent确在dispatch前、当前权限和无回滚保证仍必须由native owner另外提供。

输出分离：`fact()`与`original_public_bytes()`只给公开x/token/y、scope/counters和三份完整公开来源及其SHA；private原ATTEMPT通过明确owner-audit方法留存。类型没有Serialize、native/current/fresh布尔授权、goal error、概率或adoption转换。不能把owner审计原件送进policy/training child。observed y不按goal或旧belief过滤；即使它违反八函数假说，也应保留真实观察并由后续reducer进入矛盾/UNKNOWN，不能删掉反例。

实际14调用仅两窗具备这套原件：5→6→7为k2(13)=26，(v,r)=(0,0)→(0,1)；10→11→12为k0(26)=27，(1,2)→(1,3)。两条是新输入上的已观察函数关系，但这两个token已经被原4probe识别，兼容mapping仍为24，识别量不增加。不是六个或十四个goal标签，也没有新增工具调用、独立科学N或神经forward。

旧23调用的1/2/3虽有相容数值，但全部23份原ATTEMPT没有public_ids/read_intent，不能补写今日字段后声称原fresh绑定，窄入口全部拒绝。旧seq6/9的stage_revision=2/3和seq19历史replay只用作明确标记的格式/计数反例；将这些原观察字段注入测试向量并不创建新的历史来源。lost-ACK17保留原client UNKNOWN，不能从journal的durable结果倒造收到过的ACK。

新只读容器 `historical-stage-window-originals.json` 为35116 B，SHA `95c26bb0e64e9482cb2a8ae36965043c058c50a2db27df1def781aa8e4fbb98a`，完整保存原14中的6个attempt、旧23全部23个attempt、旧6/9/19的3个response，共32份既存原文件字节；原public14 capsule保持SHA `3441e4771820f3eb1174d2ae0e3c1631840f28d870566f64783a08996e084e88`。这是新的只读归档容器，不是新环境执行或native历史签名。

本地仍无rustc/cargo/rustfmt。7个Rust测试已准备，尚未运行；包括原2窗/32原件完整字节保持、旧23缺intent拒绝、真实竞争/ABA/replay计数、重哈希后的意图/来源/窗口/private world污染、两CAS与input/scope、Some(0)/pending stage/ACK不足、目标不筛选观察和UNKNOWN拒绝。主线须把这个新源码epoch纳入实际`just test`，随后`just fmt`，保存失败和真实输出。当前状态为PRETEST。
