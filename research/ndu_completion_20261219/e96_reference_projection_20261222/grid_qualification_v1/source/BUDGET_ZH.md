# 一次有限资格的固定预算

## 实际运行边界

仅Root可派唯一REQUESTS请求。H外层120秒、512MiB、CPU100%；原薄入口工作80秒，最终返回110秒。没有Shell子进程、模型、AD、LP、SMT、Native、exp/log、NPZ或原科学数据解码。
原Python3.14.4使用-I -S -B和独占cache前缀；158件原标准库/解释器映射首末全读，新增源码只经完整SHA核验后加载。原IO实现逐字复用，不新增通用owner。
成功库存固定20案例+2 runtime+RESULT+MANIFEST=24件；最终32件/16MiB总门，单JSON2MiB。所有保存均fsync、关闭、全文回读；RESULT之后还核库存/截止，最后stdout flush后再核截止，实际H0和完整双EOF不可省略。

## 三种算术单位分列

每个intersect仍用原CAPS：Fraction16、整数operation100000、显式integer check160000，位帽16384，输入分子/分母4096。18次调用不放宽任何原帽。
两个直接Work边界调用各F8/int32/check128。预约为每API每单位cap+1，覆盖发生一次超限尝试的失败保存。因此总预约为F324、整数operation1800084、integer check2880276。
这不是预计实际消耗，也不是机器指令总数。每API报告attempted/returned和checked最大位长；原拒绝值不能计返回。Python比较、hash、codec、Fraction内部gcd及临时整数不归这些登记计数，另由wall/CPU/RSS限制。
独立oracle单独Work，固定F400000/int100000/check2000000/16384位。它包含fixture构造、保存分数解析、2049行Fraction重算、目标值和空域代数依据；不与被测API合并成一个无法区分的数字。

## 保守调用上界的依据

非空9案例，每例至多4个完整2049行probe，每行3次Fraction；加每probe的alpha、目标/解析/fixture和常数空域检查，小于222500次Fraction，低于400000。实际probe数按每例的真实边界记录，不虚写36次均发生。
fixture只为两项4096位边界及一个非法4097位输入产生有限移位；oracle的直接16384位返回核使用单个16383移位。没有枚举2^20个alpha，也没有求任何LP。
原grid每合法行最多16个integer operations，2049行；18API合计保守590112，不包括预约未消耗部分。额外独立Fraction/输入检查明确保留在oracle账。
合法core输入的已证明返回整数位界<12311；边界拒绝的4097是输入检查的不同作用域。独立oracle实际fixture运算不制造更大消元分母，仍由原16384位硬门阻止未知增长。

## 完整IO预算

全流程只读最多512文件尝试/返回、134217728字节。两个/proc/self/maps最多各1MiB，加各自单字节EOF预约并分列实际返回；不与源/runtime文件读偷偷混账。
来源包含本包全部manifest业务文件、10件显式旧依赖和Root实际AUTH。原158 runtime字节总30395828；首末两遍60791656。假定本包业务源总不超过256KiB且AUTH不超过256KiB，业务首末保守不超过2×(256KiB+100641+256KiB)。
输出写16MiB帽；每个输出创建后和最终库存各完整回读一遍，最多32MiB。以上与maps合计小于98MiB，低于128MiB；实际源总量随manifest/readback另记，不用保守额代替实际费用。
本包manifest最多24个成员加自身，连10旧依赖/AUTH最多36个源文件：首末72+runtime316+输出48=436个读尝试上界，低于512；startup36+158=194，低于继承startup256/64MiB限制。
NPZ读取/解压计数帽明确0，虽然旧bounded_npz模块为原IO依赖按字节加载；本资格没有调用其解码接口。资格缺件、保存失败或超时不调整帽、不自动重跑。
