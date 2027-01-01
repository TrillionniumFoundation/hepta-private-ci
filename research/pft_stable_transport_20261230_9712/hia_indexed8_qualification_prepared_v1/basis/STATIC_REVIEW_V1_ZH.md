# 12-Cell indexed Core 独立静态审阅

## 结论

对固定 tree b98b80c7c8e112babaf0dac2209d190ed5ebbb18 的源码及 ABI 说明，未发现必须修正的数学、整数边界或索引接线错误。新入口在规定的 Core 操作语义、有效且稳定的 readbuf/owner 合同下返回第一个命中 Cell 的 1-based 索引；它没有把旧布尔门的成功执行自动迁移为新入口的 VM/native 准入。

本审阅没有执行 derivation、Core、HIA VM、机器码、模型、量化、距离或 query。只进行了 Git 原文读取、JSON 源结构比较和 base64/SHA 元数据核验。

## 完整阅读与身份

完整读了四个函数的全部 21 个块、137 条注册 op、全部 terminator 和 effect 声明；读了 derivation JS 全文、theory/ABI 全文、protocol、source derivation 和 byte binding。对原 parent Core 进行全 JSON 结构比较，没有再次独立逐行复读每个相同块。

新 Core：blob 495c92af20601c5ebf97877857eeb9e5b05f09c6，22550 B，SHA256 9632aed0aac9572b6a2452d37d53c2815a2a3641b81268e542459b546da5fc60。

原 parent：blob f94f1e1f4b7de6e1201bf1a757aea96db80853a6，22277 B，SHA256 66a7f83192865b82df680ba29b99af0e3f1356e008eb1ab938cda8ca279a7291。

读取了 body 的完整 canonical base64 文本并只作字节解码、重新编码相等和 SHA 校验：得到 12384 B，SHA256 ee9ee94de739f55ae7d5c4e31ebe9a549fbf8d1cdc37eaa8f3aa8729701f5afb，与 byte binding 相同。没有另一次下载二进制 Git blob，也没有据这些字节重新求中心、半径或66对几何距离。既有中心/radius 与 factor 输出的1536+12项比较仅沿用作者已保存证据，未称为本次独立重算。

## 1. 源变换和返回码

三 helper 的完整 canonical JSON 子树与 parent 相同。入口除函数名、模块名外，仅六块改变：

- distance_header 的完成分支给 hit 额外传递当前 center。
- hit 在 owner.drop 后对 center 做 checked usize→u32，再加 u32 常量1。
- 两个 invalid_query 块由2改13，invalid_body 由3改14，allocation_failed 由4改15。

其他块及入口 params/effects/returns 未改。hit 从 center_header 的 center<12 真分支进入 start_ball，distance 循环保持同一 center，故 hit_center∈[0,11]。新 checked cast 不会因该值溢出；随后 wrap 加1在此范围恰好是普通整数加法。新增两条注册 op 只在命中出口发生，137是源码 op 数，不是动态工作量或性能测量。

因此0仍是合法未命中，1..12是索引，13是非法 query、14是非法 body、15是分配失败。将1..12映射为旧1、13→2、14→3、15→4，得到同一受支持输入下旧门的返回语义。新状态码不能交给旧的布尔 caller。

derivation JS 的局部形状门不是任意 parent 的完整认证器。本次结论绑定固定 parent 的完整 SHA 和实际派生源码结构；不推广到一个只碰巧具有相同模块名/块名的未知输入。

## 2. 完整验证顺序与闭球语义

入口先核 query 长度512；长度错误直接13。随后 body 长度12384及全部1548个 u64 都验证完成，才分配1024 B内部缓冲并逐词量化128个 query F32。任何后部非法坐标都会先返回13，不能被前面某个球的早期相似性掩盖。

只有量化循环全部结束，才进入12球距离循环。每项平方非负；partial sum严格大于R才拒绝当前球。若等于R，代码继续，并允许全部128项结束时命中，因此保持闭球边界。拒绝后 center+1，再经过 center<12 检查；完整未命中返回0。

body 自身不验证球两两不交。对任意合格但重叠的 body，定义仍是固定顺序 first hit。对这个新的分离支持场，唯一性来自外部固定几何，而非此 Core 的隐藏保证。

## 3. F32/Q16 helper 与 eager 运算范围

主 helper 对 magnitude≤0x43800000 才保留原幅值，否则先选0供 magnitude helper 安全运算，最后返回0x80000000 sentinel。NaN/Inf/超出±256都在非法类；正负零均量化为0。

合法 exponent≤135。right_shift限制在0..25，left_shift在0..1；所有 checked shift 的计数都低于32。右移饱和25时，significand<2^24，故 quotient0且2*remainder<2^25，正好强制量化0，包括被临时加上 hidden bit 的 subnormal 分支。其他分支用 remainder 与半分母及 quotient低位实现 ties-to-even。±256达到幅值2^24；significant运算均不产生u32溢出。

负数以u32二补码表示，但 quant_store 先在u32中 wrap 加2^24，再 checked 拓宽到u64；结果恰位于[0,2^25]。它没有错误地先把负数二补码零扩展到u64。合法量化值也不可能与0x80000000 sentinel冲突。

load_f32_word_le 只由主入口用索引0..127调用。它读取floor(j/2)*8的u64，再按j奇偶右移0或32，wrap转u32提取对应word。最大读偏移504，加8恰为512；little-endian由指定opcode定义，不能将其当成任意宿主的未经声明内存解释。

## 4. u64距离与内存生命周期

body中心范围[0,2^25]，半径范围[0,2^55]；半径cap由2^25左移30产生，在u64内安全。两个biased坐标取高低值再减，差≤2^25，平方≤2^50，128项和≤2^57。相关wrap乘加在已证明范围内等于精确非负整数。

全部偏移界闭合：
- query最大 u64 load 偏移504，长度512。
- 内部Q16缓存最后一次访问1016，长度1024。
- body中心最大offset12280，读取至12288。
- 半径最大offset12376，读取至12384。

每次 borrow.mut/store 和 borrow.read/load 后都立即 loan.end。命中、未命中、已经分配后的非法 query 及 allocation_failed 块各有原 owner.drop；未分配前的长度/body拒绝没有owner，不需要伪造drop。新增hit参数不引入新借用或写入。

这些结论仍以 Core 的 owner/buffer.try_new/readbuf 正式合同为前提。当前没有执行借用 ABI 检查器或证明编译器/机器码完全保持这些语义。外部同时修改 body/query会破坏“先验证后使用”的前提，调用端须维持不可变 generation 与读者生命周期。

## 5. 12 patch接线、追加边界与未闭合项

caller必须校验返回值范围。0/13选择固定父绝对三行；1..12选择对应i*1536起的三条绝对F32行，固定行号[0,2502,4797]。14/15及未知状态拒绝，不得将它们当某个patch。对原shared-W1布尔gate的通过记录不能授权这个新索引入口。

body、12patch payload、parent checkpoint/full head、tokenizer、前处理、quantizer、backend、row/index顺序都属于同一generation。一步仅运行一次body，gate用该步真实hidden；完整50304输出仍走同一个完整head图。索引正确不等于teacher margin、保持、递归EOS或父模型恢复已通过。

R=0在本Core数值上合法，而现factor decoder要求正R且固定12项。追加Cell或零半径需要新的codec/roster合同；本Core也固定12，不是append实现。其2^55半径上界低于一般geometry/codec的2^57，必须单独准入。

仍待正式完成：新模块/函数的Core准入、borrowed ABI/VM/native资格、索引caller及失败分支、真实12patch模型验收、生产owner原子发布。当前审阅不构造这些receipt，也不扩预算或重复旧资格。

## 状态

没有must-fix。上述范围内可进入Root决定的后续独立准入；不得把这份静态peer写成新indexed Core已经执行、已正式adopt或12patch已获得native成功。
