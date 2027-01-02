# HIA MM 最后严格比较：独立源码审阅

结论：接受 9ae612373072db6efe58c7a0d2e306ebc4c9951d 为新的有界验证候选；未发现确定阻断。仅 SOURCE_ONLY，未运行 emitter、compiler、Z3、native、H 或 CI，也未改任何普通 refs。

完整候选 35,901 B / 8b8f6d268c28c8b4da0330e38cd0c51944a377d05f24fc001a439011544b38eb。新 Core 2,563 B / ef33119f890c0e8f8d28df09780fcb72eda4546bc945996854cf2039b9047e3c。精确原文替换只把末项 compare.gt(old_total,new_with_deduction) 改为 compare.lt(new_with_deduction,old_total)。其它 17 项 checked addition、5 u64 签名、名称、effect、输出和 term 全字不变。owner 严格只换这一个输入 SHA；WORKLOAD 原字 1,429 B / 77f48d05dfe5877f6d4a6bedfcc711ef5191ef851104605b199b120781d475ce，仍 8 返回、4 trap。

## 语义

对任意五个 u64 输入，若前缀溢出，新旧在同一运算终止；否则得到完全相同的总量 A、B。无符号 A>B 当且仅当 B<A，包含相等、零和最大字边界，故返回 bool/溢出行为完全相同，不限于工作表案例。

## 固定源码接合

本次完整取回固定 Hepta 5685e385 的四件原源码并重读相关调用、编码、解码和状态转移；完整源码及针脚在本包中。

- hia_program_native.py 的 compare typ 来自 args[0]，此例是 u64；gt 选 a，lt 选 b。先装载两个参数，cmp(rax,rcx)，再 setcc。
- hia_machine_x64.py 映射 a=7、b=2；cmp(left,right) 是减法比较。setcc 先 MOV 零到目的寄存器（保 flags），再写条件低字节，使 bool 高位为零。默认编码 owner 的替代需显式环境/context；原 CI 禁止预置 HEPTA_*，本改写未动此选择。
- 独立 hia_safe_core_x64.py 从真实 SETcc opcode 解条件号。cmp 的 cf=ULT(left,right)、zf=(left−right==0)；code2 只取 cf，code7 取 not cf 且 not zf。
- 独立 hia_safe_core.py 的 compare.lt(a,b) 直接是 ULT(a,b)。交换参数后的机器 CMP(B,A)+SETB 与 Core 的 ULT(B,A) 因而直接对齐。

新末比较的返回谓词不再依赖旧 SETA 的 ZF 等式组合。alu 仍会构造 zf 表达式，但 SETB 不消费它；未改 verifier 或删除义务。这不证明整个查询无其它等式/模运算，更不保证第五义务一定在 45 秒内完成。

## 范围

原 run 53252498090 的前四义务通过、第五 timeout、0 native entry 是根已保存 actual 的状态；本次不重跑或修改其历史，也未独立重新审核那个 actual 全包。新候选仍须原五义务、原 45 秒总 solver 预算、原 owner 生命周期、同一 12 案例和完整真实结果，不能以静态等价取代新 ELF 的证明。

原失败 ELF 与四 x230 UNKNOWN 不升级。新结果也不能追记成旧 ELF 第五义务已证明。候选的 original_core_blob=null 只是缺省说明字段，本报告补出旧原字 Git blob 607d8111ba54e60745e7bb6dfb60b6192b66d9df；实际 old/new byte join 并不缺失。
