# LR / pathwise V1R1 独立增量同行审阅

## 结论

**ADMIT_SOURCE_ONLY_FOR_FIXED_EXACT_ALGEBRA_QUALIFICATION。** 原 V1 的 LR-B01 已由本次最小修订闭合。此结论允许 root 在核对实际解释器、原请求、唯一新输出和完整源身份后启动原定九组纯代数资格；它不表示资格已执行，不批准任何模型、采样器、native、目标、区间或梯度科学调用。

本审对象为 MF `10039692398fd8083ccab461c9b6b3ea8b0ca2d2849b01322b2bd84939940201`（5054 B）和源 ZIP `8eec458b1ce7e745a4b1831f98269f38f301b950995b5a48e5144ef11e844315`（250017 B，33 成员）。原 V1 MF `23d591608b152944cfc2ce35b641307ad279ddcb48d7dd387209fe22ccdaa62e`、其 ZIP、完整 HOLD peer 均逐字保留，不追认原 V1 已通过。

## 完整差分与截止条件

唯一运行模块变化为 `source/run_qualification.py`：删除原末尾撤销 ITIMER 的调用，改为原 `d.check()`、`print(..., flush=True)`、第二次 `d.check()`、`os._exit(0 if passed else 1)`。原 absolute closing timer 在序列化、stdout 写入和 flush 期间保持武装，正常退出不再进入未受该 timer 保护的解释器清理。原 work handler 和 closing handler、40 s work / 10 s close / 50 s total、CPU 25/30 s、AS 256 MiB、所有原件和 ZIP 上限均未改变。

实际只改五个既有文件：上述运行模块、request namespace、README、PROTOCOL 和 static metadata；16 个旧成员原字相同。三个数学/资格模块、理论、接口、十份 provenance 原字相同。11 个新增成员仅为修订说明、精确差分与原 V1/HOLD 来源。metadata 的重新生成及 namespace 变化不增加科学调用。

硬 wall/CPU/storage 终止仍只保证已有 durable prefix；不能保证 receipt、ZIP 或 stdout 完整。未来成功必须同时具备原正常退出、完整两流、receipt 成功及完整原件准入，不能仅凭较早写下的 RESULT 或 receipt 推断完成。

## 数学与资格范围保持原 peer 的限定

固定矩阵仍为 9 组、42 requests、34 returns、8 预设拒绝、84 frames、32 assertions。纯代数源通过给定同点 primal 检查 CE 的 payoff / log-law / eta 链、两原子 increment 和 probability 的两条链以及有限固定支持 score 恒等式。Q04 只覆盖真实 z=0 的超越函数特例；Q07 是归一 entropic CE 的同 eta 展开，不包含一般 C0，因此不是完整递归 NDU 的 tower 定理。

实际 sampler、非零 transcendental primal、真实 native 隐式根、硬 codec 导数、完整 actor/value 共参图和未来模型训练均没有由本资格认证。law contract 的 synthetic identities 也不构成实际来源准入。归一/raw 偏移只能按原定义和费用位置处理，不能从点值恒等式推整域 IEEE 或通用梯度正确性。

## 实际本地核验

标准库独立 metadata inspector 完成 **183 项**身份/ZIP/EOF/CRC/差分/AST 检查：32 payload + MF、完整 source packet、33 ZIP 成员、14 Python AST/compile-only、16 原字成员及五项精确差分、完整旧源 ZIP 与旧 HOLD ZIP 核同。未导入候选模块，未运行任何候选函数、deadline fixture、数学资格、模型、H 或 Git ref 操作。

第一次本审 metadata inspector 对 ZIP 文件类型的假设过强：把合法普通条目的“仅权限位、类型位为零”误判为非 regular。其失败记录和原 inspector 保留；修订 inspector 仅接受类型位零或 S_IFREG，并仍核无加密/目录、精确 namespace 和全部原字。第二次只重做 metadata 检查通过，没有修改作者源，也不是资格重跑。

读取清单、逐成员 SHA、完整精确差分及本审 inspector 均随包；V1 全文数学审阅由原 HOLD peer 保持，本版在完整身份关系下继承该范围。唯一 LR-B01 关闭，无要求修改当前冻结 R1 源。
