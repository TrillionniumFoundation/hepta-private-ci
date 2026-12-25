# 实际 robust word 来源的端点准入

## 1. 本包范围
本包只读取已经实际完成的固定字值阶段，不重新形成、验证字值，不运行模型、AD、LP、exp 或 log。它替换旧 mixed64+sparse32 的来源准入；物理搜索、两角色恢复、原五门分别由已冻结 core/state 实现。最终装配尚未完成，不能独立派发本模块。

## 2. 固定来源
`ROBUST_WORD_INPUTS.json` 声明全部 70 件：实际 word 阶段全部 63 件，3 件原 STEP600 双 bias 字值，3 件 E96 全 21 role 身份绑定和 E96 原 manifest。word 原 RESULT 为 934735 B / aaf45e84c00e8287333b959f067754fff0688ca18357af2474a089db15e6714d；实际 H、双 EOF 和真实 source manifest 独立绑定。H 投影来自 Root 已读原终态，不从本地 passed 布尔推导。此稿实际读取完整 RESULT/manifest 和三件 k0 check；其余业务文件的每个字节必须在真正准入时读回并核固定 SHA。

## 3. 完整门
准入核 16 原输入首末 pin、全部 54 API 保存身份和完整 observation、6 份矩阵准备、24 form/check 配对、原 512 ID 次序、全部 2048 行已在实际存储步独立重核的声明与真实固定程序/H。它保留每个 form 内全部 1536 hard/512 root 包含界；不把 root/quality/pixel/MAC 的参考导数当离散 q+ 导数。全部字段与已执行程序及完整原件相绑，不能只传独立 check 的成功布尔或摘要。
每个 slot 可以是 qualified、rejected 或 bounds_unresolved。当前 Root 已读实际结果为 24 qualified；代码仍逐项消费原分类，不将这个事实写成未来任意输入的默认。未完成/来源错直接 incomplete；不伪造成拒绝槽或用旧候选代替。

## 4. 字值与物理语义
原 64+32 字值和全 21 role 身份均来自同 STEP600；原 checkpoint pin 与 E96 role 文档相等。模型加载时继续实际核完整 21 role、两组原字，实际写两组新字。半径 1/16、八个 t=2^-k、∞盒、ε=1/512、η=5、k-major/seed 升序不变。保存 p 与 p/4 已由原 word 阶段精确计算；物理 child/parent 使用已冻结 core 的相同 checked 解析，接受仍需原五门全部成立。污染集合的真实 robust 诊断独立保留，不能拿参考合格替代实际 robust 改善。

## 5. 读取与失败
只复用原 Book 的 canonical/nonlink/regular、固定大小、全 SHA、fd 首末稳定和 close 主错保留。70 文档完整首末两遍，加两个源码计划首末为 144 次；本次 14,510,200 B 数据每遍，完整读预算见 RESOURCE_PLAN。保留原 32 MiB 读帽，调用帽 256；无需扩大。准入最多允许每遍 15 MiB，连计划最大 128 KiB 和原固定 9654 B 也仍在 32 MiB 内。两份 gzip 只读压缩原字节，不解压、不冒充事件重演。每个 child/parent 分别保存实际读、close 和时间，费用不合并或抹除。
任何首错锁存；首末重读/close/截止失败追加 cleanup 并保留原首错。最后对全部候选 packet 实际编码检查原 16 MiB 单 JSON 帽；不裁剪每行包含界以迁就输出。超限是 incomplete，非不可行。

## 6. 最终装配约束
70 件原结果保留在已固定只读绝对路径，不复制进冻结源码树；仅物化此模块与两个来源计划。因此旧装配的 104 件旧 mixed 输入不得继续混入本新运行。最终 source/metadata 精确文件数、source 字节与装配读写预算需由下一最小差分实算；本包不授权未来 H，也没有产生新的物理 trial。
