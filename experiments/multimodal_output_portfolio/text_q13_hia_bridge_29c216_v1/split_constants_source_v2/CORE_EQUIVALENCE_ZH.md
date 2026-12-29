# Q13 两个小 Core：封闭调用域上的精确等价

## 1. 状态与来源

本稿及两份 JSON 是独立 source-only 新版本。没有运行 Core、解释器、编译器、native、模型、codec 或目标读取。已做的工作限于保存原字、JSON 结构编辑、结构计数及 AST/compile-only。官方注册、Core admission、emit、两份新 Core 对各自真实 ELF 的 lowering proof 和所有实际 case 返回仍待办理。

旧 mixed Core SHA 是8098724e7a7fda28df69e5ea7992a3b114ca04706ada0f0f8b4e63d5c685ebff。旧完整 evidence SHA 是0ba8b3a59b3781f96706455a794cadd07fafe6a9247cacf2a29311a4e009972f。normal完成不等于证明完成：evidence的outcome/status为unknown，最后的core_to_final_image_return_abort_and_caller_bytes在59.519225646秒后timeout，validation共60.036113579秒。前四义务完成，没有反例。旧模型有199条decoded instructions、32 machine paths、1643 symbolic steps；原28个源操作展开33个操作。不能据此断言变量乘法是唯一原因，也不保证拆分后在原时限内完成证明。

## 2. 精确环与 ABI

所有整数运算在 R=Z/(2^64 Z) 内；bit mask与compare/select沿用unsigned/bool语义。六入口参数原位置不变：

`(f0:u64, f1:u64, f2:u64, f3:u64, mask:u64, affine:bool)`。

本稿不重新量化浮点，不改变Q13参数，不用expected输出作为计算常量，不声称该环计算等于原binary64文本头。Q13与原F64的误差/字符门仍属于以前独立源及实录。

令n_j表示mask第j个低位，j=0..3；sign_n(x)=x若n=0，否则-x。原helper q13_signed正是这个全u64环函数。原q13_compose的结果是：

- affine=False：S=sign_n0(f0)+sign_n1(f1)+sign_n2(f2)+sign_n3(f3)。
- affine=True：P=f0*f1+8192*f2。

原SSA虽然先计算两分支再select，这些wrapping操作都是总函数，没有被移除的可观察内存、foreign调用或trap。

## 3. sum Core

q13_sum.core.json完整保留原q13_signed函数对象及入口到total的全部操作/顺序，只删未使用的scale常量与affine后缀，改入口名并直接ret total。

D_sum：前五参数均为确切u64，第六参数必须是真正bool False。**f1在此是feature或中间返回词，允许任意u64；它不是alpha，不受两词集合限制。** mask高位不影响结果，和原式相同。

每次q13_signed调用与原函数逐输入相等，三个add.wrap输入/顺序原样，因此对全部D_sum：

`new_sum(f0,f1,f2,f3,mask,False)=old_compose(f0,f1,f2,f3,mask,False)`。

证明不使用保存expected。

## 4. affine Core

q13_affine.core.json有两个实际可达函数。helper q13_alpha_scale(x,small)计算21203*x、32768*x并按small选择。入口由f1==21203得到small，调用helper，然后加8192*f2。三次乘法的第二因子都是明示常量，没有变量乘变量。

D_affine：前五参数确切u64、第六参数真正bool True、f1恰为21203或32768。其余原位置参数仍原字传入。

- f1=21203时helper返回21203*f0。
- f1=32768时helper返回32768*f0。

所以对全部D_affine，helper等于f0*f1，后面的8192*f2及add.wrap与旧式一致：

`new_affine(f0,f1,f2,f3,mask,True)=old_compose(f0,f1,f2,f3,mask,True)`。

两个常量来自完整752类原保存映射：748类为32768，4类为21203。后四类为row0/slot2/ASCII111、117与row1/slot2/ASCII111、117；class_index=266、272、642、648。附带inventory逐类绑定旧decoded_alpha_q13、step5 argument1和完整返回SHA；没有新读target或根据输出选常量。

## 5. 非法alpha拒绝与机器证明的不同范围

本包采用**封闭调用域准入**，不新造trap opcode，也不声称Core体内为非法alpha trap。source/call_domain.py的admit_case/admit_workload是提交前必经门：错误mode、非u64、bool冒充整数及其它affine alpha均raise；不得产生/提交workload，不得改写输入或使用fallback。sum的f1不受affine限制。

Core作为总函数在D_affine外仍有字面结果，但这不是旧通用乘法的桥接结果，不能绕过准入后声称完成本协议。**调用域限制不缩小官方新Core→新ELF的all-input proof义务**。服务必须对新Core自身总函数的全部ABI-admitted输入证明精化，而不是只验证752个参数点。

必须同时具备：域内source等价、同profile的每份新Core→其确切ELF真正proved、完整官方实际返回。原unknown和本次AST均不能替代后两者。

## 6. 六步骤、五条边与新排列

ci=(row*4+slot)*94+ASCII-33，ci=0..751；原global_case=6*ci+step不变。step0..3的expected来自旧helper返回；step4来自旧唯一total opcode；step5来自旧entry final。每类五边仍是四条step0..3→step4 argument0..3及step4→step5 argument0。

|角色|step|角色序号|新batch/local|数量|
|---|---|---|---|---:|
|sum|0..4|5*ci+step|divmod(角色序号,188)|3760=20×188|
|affine|5|ci|(20+ci//188,ci%188)|752=4×188|

该映射是双射：sum序号完整覆盖0..3759，affine覆盖0..751且batch平移到20..23；两部分不相交、合起来覆盖4512个原逻辑案例。不能用batch*188+local推global_case。

新metadata只复制原参数、expected、class-return pin、expected_from与incoming_edges；改变entry名和角色排列。MAP内u64仍是规范十进制字符串。service沿原JSON整数原字，经Python字节/base64传输，禁止JS Number往返。

未来reader必须收齐24批，按显式MAP建立global_case→**真实native返回**表，核4512个真实词与原expected相等，再逐3760边核真实生产者返回等于实际消费者输入。独立context之间这是执行记录的组成证据，不声称单次native内部串接。预存expected、metadata复制或本地Core值都不能冒充实际返回。

## 7. profile与仍缺的实际门

两Core各2可达函数、1export、每函数1块、empty effects、无foreign/resources、最多6参数。sum源23ops/4calls，结构展开28ops；affine源11ops/1call，展开10ops。compare.eq及其余op都在与evidence SHA相同的hia_safe_core允许集内。这是结构检查，不是官方admission。

沿用hia-validation_scalar_calls-v1（a5e07e3bd9813c1d3672268f82eee911c61f89ea5ddcf743fd909afd4b5c3426）、原backend/target/compiler/lowering、native60秒及原context编排门，不改变solver或budget、不用ctypes替代。24个context各绑定真实新workload，无override。若任一步拒绝/unknown应保存并停止；本源不新增性能、F64、hard评分或全局安全结论。
