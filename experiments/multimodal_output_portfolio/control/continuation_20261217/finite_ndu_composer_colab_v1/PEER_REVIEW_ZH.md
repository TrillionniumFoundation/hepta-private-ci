# 有限树组合器及 Colab 包装独立静审

结论：PASS_STATIC_WITH_ACTUAL_RUN_PENDING。原 desktop b0c6 与 Colab f01f 的本范围没有静态阻断。normal plan 曾 BUSY 是 ROOT/作者报告的控制面状态，本次未独立查询，也未 execute。

## 固定来源与完整阅读

- desktop DELIVERY c5e9e1f59551833883b6afb2e015a96ec0cd0ee6；Colab DELIVERY 1b758d9374ce68d923896409233bf05c6bd2ebd3。
- 最终源码 f01f3dca59b31fbb6bd1986b5964dacf289e067e，332 行 / 17,855 B / SHA256 740bf6455b38bd4c0554eb45d9082e95fa1671f1b404c347c7d3981e05bdd3c3。
- 新源码全文、原 source/prepare 不同段、原合同76行和Colab合同全文、两CREATE、原PLAN/PROCESS和新PLAN/EXECUTE/INSPECT/COLLECT均实际读。
- 15项载荷各独立核 bytes/SHA/Git；六文本替换正逆精确恢复 b0c6f86768fcf54ba68b7035663de4dd96038672。19个其余顶层函数逐字不变，不以函数名相同代替函数正文核对。
- 数学依据 ede6eb63 的式(8)/(9)此前独审已封 ab7dd983；本次只核实现对该有限递推的实际对应，未重审其它连续/HIA源码。

## 数学、域与身份

compose 从终端 β 开始逆序执行 E⁺=r⁺+κ+ΛE⁺next 与 E⁻=r⁻+κ+η+ΛE⁻next；同类界取两者之和，全类另加 Δclass。κ 两侧各一次，η 只在所选策略侧一次，终端乘全层 Λ，没有丢掉边界或类差距。

手推两层常量：末层为3/4和7/5，根为37/24和99/40，同类241/60，全类253/60 ≤17/4。其余9例分别正确区分终端、双侧模型误差、单侧选取误差、类差、三种null、未证明拼接和零层。没有运行这些例或重写第二个递推来制造通过结果。

输入只有源内固定例；compose 的精确schema/10项完整binding、每层/终端/class-gap相等、真整数连续index、0..16层、非负canonical整数串/正分母/256bit均有实际检查。12个拒绝例各对正确的 DomainError 前缀；bool/float/Infinity/缺字段不作null或零。

null 穿过 add/multiply，包括0×unknown；这是保守规则，并非最紧数学化简。假设false/null阻止 conditional_tolerance_met；arithmetic_tolerance_met 单独允许数值比较。两者均不认证声明、模型、critic或owner，所有global/authority字段false。

## 有限执行与原件范围

固定函数无网络/模型/RNG/子进程。源码资源门仍20秒alarm/checkpoint、4096候选计数、输入256bit/保留1024bit、CPU10/12、AS256MiB、FSIZE1MiB，且只缩原继承额度。递推内Limit给null及已完成trace；解析/外围错误由main记录失败，不被宣称完整结果。

输出实际15件：源码、cases、10结果、rejections、manifest、report；最多16，每件128KiB、业务总1MiB。普通写入留64KiB末尾余量，实际fd写失败前缀记账；每例先写原输入/结果再断言，拒绝例的已观察前缀保留。manifest故意不含自身/report，ROOT收件必须另核两者。

pre-final CPU/wall/RSS没有被称为全终态成本。publication失败返回2和stdout passed=false，即使内存REPORT.passed已true也不得验收；hard kill/磁盘失败可能没有完整report，不补零、不自动重启。collect1MiB连额外日志的实际fit仍需真实返回，不能按业务cap自动保证收件成功。

## Colab 仅包装变化

新ROOT=正常cwd下独占子目录、report schema、source预期SHA首次可缺省/实际SHA回报及真实环境门，是完整六替换。19个算术/域/例/输出/main函数逐字同。旧shebang仍3.12文字，实际按普通router明确解释器执行，环境门只接受3.13.18和/usr/bin/python3；没有隐式版本伪装。

原成功Colab接收索引 f1a6a7cb 和实际 report 3b2fac26支持所用环境观察，但不证明新plan、child或额度已获准。第一次自算source SHA只观测内容，正常router intent和ROOT完整回读承担外部绑定；源完成后还按首次SHA/版本再读。未消费argv仅记数量，不取值作为科学输入。

计划远端30秒、15显式artifact；四CLI同request-id，管理通信90/600/90/300秒不作为额外科学时间。必须是普通独立code-file子进程，不能把本脚本在持久kernel内直接import执行限额。旧desktop保持未运行，不继承原连续solver结果为误差输入。

## 独立核验

59项纯文本/JSON/hash检查全部为真，记录 28efc248ee9e2cd9439052a31d5f5140b1a1735e；不与作者34/20检查混计。0 AST/import/候选/科学执行/H/ref，未生成任何新实验通过事实。只有ROOT可按正常plan与来源/资源实况决定一次执行及完整收件。
