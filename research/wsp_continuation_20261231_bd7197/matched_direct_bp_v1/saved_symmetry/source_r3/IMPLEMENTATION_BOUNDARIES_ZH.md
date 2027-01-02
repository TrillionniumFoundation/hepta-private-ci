# 实现边界

原适配器：bounded_io blob3ff91ff6ba301c450583b71d53834bb5e82aeff7；input_adapter blob2ab7d4f72ac93835556c641779ca102585a990f5。两者原字不改。本程序不调用12D domain、filter、consumer、optimizer。

## 标签与计数

adapter的mixed_label_fields_lexically_decoded_not_used只说明它的解码阶段；audit随后真实使用384个原TRAIN标签核镜像和目标误差，单独记录semantic384。不把旧counter名字误述为整个任务不读标签。latent路径仅随mixed JSON解析、不语义使用。

core成功返回计数1286行；owner先attempt，写全并fsync后completed。部分写入可能留下末行前缀，不能把completed下界当attempt上界。字段解码、dot项和控制流计数分开；没有声称穷尽所有Fraction/整数CPU指令。

## 误差界

证明的简化平方界先假设标签互为相反数。实现使用
E_res=|b_M+b_i-y_M-y_i|+B max_j|epsilon_j|/S_j，
因此保存标签不镜像时仍包含真实label defect；score bound单独不含label。

guard直接比较已保存 affine 表达式g_M(z)-g_i(Sz)的常数及24系数，界为|dc|+B max|dcoef_j|/S_j。exact pass还要求role/sign/required/集合闭合，结构不一致不能靠数值接近替代。缺镜像行的bound为null。

预算和正则界在较大的非负L1外域成立；相同F32 word hull的交换保持性另由结构给出。不做rank、全域F64 dot误差或离散最优证明。q为正F64字，实数相等有唯一word；old24含±0，单列bit-negation和real-negation。

每个输出Fraction限16384bits，用hex串避开十进制转换上限。某些乘法先产生临时整数再检查，不能称每条算术指令瞬时都受这一位限。实际CPU/AS和正常外层60秒仍是独立门。时间上限不等于完成时间保证。

## 控制与环境

四个冻结定义模块compile/exec加载计4次，不是模型forward。目标audit只派一次。source/input/runtime前后需一致；runtime清单仅Python和当时已加载标准库文件，不声称完整loader/libc/libm闭包。

成功需after检查、terminal后manifest和最终raw总量门。terminal只给internal_intended_exit，不冒进程已退出；archive/summary及正常provider外部终态另绑定。普通错误尽力保留FAILURE/terminal/manifest/ZIP；SIGALRM或SIGXCPU直接退出，仅已fsync前缀可靠。无子进程，不处理旧PGID。

只有已保证swap(z)可行，才能用convex average把目标近对称转成最优值误差。小预算/guard差异在活跃面仍可能破坏可行性。未知误差不填0。下一训练/新holdout仍需独立冻结和Root实际准入。


## 控制修订 r3

runtime AFTER与明确差异在一致性门之前create-only保存；__main__不属于模块遍历，因此入口以最初绑定的entry_path独立读回，并保存after原字/差异后与entry_raw比较。原四数学模块和全部资源不变。

无ZIP时，当前normal collector只显式声明四张raw表及stdio；不能声称全部actual_once已收回。未另取回的INTENT、runtime、entry、terminal等控制件必须标缺失。普通失败会尝试封完整ZIP，但硬退出不保证ZIP存在；没有用新的收集声明冒充实际保全。以上限定覆盖前文任何泛称“收回原目录”的描述。
