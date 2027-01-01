# F32 raw sidecar V2：Root 审阅与单次实际编译准入

## 实际 V1 结果

V1 提交30d4d4343b9307c660179ead34f2d846726d432a、run53127722531、job164517030289。exact Rust1.96.0安装及版本检查、原完整Cargo.lock的locked fetch均成功；唯一实际编译报错为原native_dispatch_admission_tests.rs:16所需的HIA original_validator.rs.txt不在sparse checkout。build exit101，0控制执行，0模型/native/H调用。69条Cargo JSON中58 compiler-artifact、9 build-script-executed、1 compiler-message、1 build-finished(false)。标准依赖构建脚本确已执行。

原artifact18396442734为3,679,973B，SHA256 a53fbe67cad4b371fc3d409cc841d318ae15027ec720e82c7c5792b03b7b2503。Root核全部55外ZIP成员CRC、54项seal完整SHA、50个inner ZIP成员及其原件对应。inner ZIP为1,808,668B，SHA256 a3cb3c11c273734b61585ed5021fdbe919b317728ba98b26eb02a9444ecbb39f。全部7个阶段有明确终态、无owned遗留、UNKNOWN=false。

七阶段wait4 CPU合计48.715222秒，其中工具链9.387061、fetch14.176205、build24.761761秒；另owner前缀CPU3.821211052秒、包含阶段wall65.91962846秒。峰值RSS各阶段分别保留，不把峰值相加。整个Actions/checkout/upload成本未知。原最终Cargo.lock完整SHA等于原锁；V1两个preserved=false是未到成功路径的默认值，不能当作已经观测到修改。

原回执文件与stdout除了最终一次回执写入的I/O计数不同，其余相同；写入字节差额恰为原22,966B回执。两个原件都保留。V2改为一次序列化后同一字节写文件/输出，写失败另记失败快照，不覆盖失败原件。

## 修订与独立读取

Root全文阅读最小差异、完整新协议及workflow，核14件freeze输入、五件Rust候选和原cleanup逐字不变。源代码改动为目录补齐、保留字段三态及实际observed/expected记录、回执字节冻结；原Rust控制、toolchain、lock、完整workspace、build/control argv和限额保持。

8个原fixture共13,758B，分布在dispatch/event/observation/reserve四个固定baseline子树。Root从Git完整读回6个不同blob，逐项核SHA/长度/Git身份，覆盖8条路径。作者的114原Rust文本/4Cargo清单编译引用扫描保持原覆盖范围；Root没有把自己的定点读取夸大成再次语义审计全部Rust。原四目录为53blob/98,366B；含cone祖先文件的实际HIA物化增量为1,370blob/31,341,514B。

源作者的说明补丁中，旧workflow两处admission哈希仍为Root首次准入前的值6cd09c…；实际已发布V1为58fd2c…。Root通过实际30d4文件和原发布清单确认后保留旧补丁，并另生成ROOT_ACTUAL_V1_TO_V2.patch。除此两处历史说明锚点，五个diff目标逐hunk纯文本重建均与准备源码相同。没有因此重跑任何控制。

## 本次具体授权

用户已授权实验及自动推送。Root将ADMISSION.json置为authorized=true并绑定新鲜父679bf66f98afc4201b6b7090b564e41a021923b9；workflow两处引用匹配最终ADMISSION完整SHA。原准备协议中的execution_authorized=false描述其未派发快照，本Root准入和ADMISSION明确授权这一次新namespace运行。

只允许exact1.96.0一次安装、一次原锁fetch、一次offline lib --no-run编译及一次durable_control::f32_raw::tests::过滤执行；预期12父控制、1 ignored子入口、4个受拥有SIGKILL子进程。0旧测试执行、0模型/native/H。需要真实exit、12pass、完整原件及前后源/锁检查才可登记成功。旧V1失败与历史UNKNOWN保持，禁止自动重放。固定Linux/CPU实现只能关闭有限日志与sidecar语义，真实resident tensor回滚、lease/adoption及多运营商网络效率继续各自核验。
