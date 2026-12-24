# revision_03：所有派生 Fraction 的原位长上限

原 revision_02 原件保留；本目录只有两份数学源、差异与身份文件，没有新 qualification/runner/LP 执行。
仍为64维/四行共同余量，原16384-bit Fraction上限、20000 pivot上限与700000000登记标量上限不增。
数学问题、Bland选择、零行处理、strict JSON类型判等和五个实际端点门均不变。

## producer

margin_simplex.Arithmetic.checked 增加实际 checked_values 观察数；不把它冒充全部CPU或重复加入标量次数。
归一、pivot及终端 point差、raw λ求和/归一均由其原 mul/sub/div 计数器覆盖。
每个返回Fraction立即核位长；符号/绝对值变化也显式检查。
终端超限不保留为零最优；异常仍向owner抛出并写 state.status=unresolved_incomplete、complete=false。
新 proof_fraction_checks_upper=20000 在初始化reservation中单列；不同于原 registered_scalar_upper=20000。
Caller 的新 registry 必须明确登记这个单位，不能忽略未知字段后继续旧runner。

## 独立证明检查

margin_certificate.ProofArithmetic 是每次证明/独立复核的新实例。
输入、L1范数、归一化、dot每次乘/加、dual combined、L1 bound和direction÷16均逐返回Fraction核16384位。
其 checked_attempted/checked_returned/maximum_fraction_bits 与原700m计数独立；checked_value_cap=20000。
超过检查次数或位长直接拒绝；不会放宽阈值，也不会从资源未完推出κ=0。
限制的是返回的规范Fraction大小；Python内部整数乘法/GCD临时数及CPU并非这个位长计数，需要既有进程内存/时间门。
producer 的 state.certificate_fraction_checks 保存证明检查费用；不把它与后继独立验证重复工作混为一次。

verify_saved(g0,g1,g2,cost,proof,observation) 的第六参数必须是空dict。
返回仍是status字符串；observation保存complete、status、fraction_checks、wall_ns、cpu_ns。
任何失败都留 complete=false/status=unresolved_incomplete/failure，然后继续抛出；缺失完整父闭包仍不能接受。
成功时完整证书按递归精确类型和值判等，True/1、False/0不能互换。
parse_record先核原整数位长/正分母，再生成并核规范Fraction；有理数字段不作容差化。
原尺度真实候选products如由后继slot driver新生成，也必须在该driver逐步封同样的位长门；这里没有生成新F64候选。

## 后继资格与驱动

旧28项资格源码留在revision_02，尚未执行；它的5参数verify_saved调用不能直接用于本版。
ndu_theory_v2负责独立新资格/三seed+slot source-only driver，本目录不双写runner。
资格入口必须明确拒绝-O，不能让assert消失后报告手算预案通过。
新增派生位长边界包括：合法输入分母的加法产生超限范数；终端sum/div；证明dot/combined/direction超限。
每个失败应保存实际先前工作与错误位置，并验证没有complete/零最优/科学接受。
本轮仅源码编写、AST解析、完整字节回读；没有import数学模块，没有运行资格或新LP/cost/model。
