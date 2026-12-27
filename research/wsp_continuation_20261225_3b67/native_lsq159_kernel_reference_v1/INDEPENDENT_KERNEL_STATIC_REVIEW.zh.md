# LDL159 emitter / HIA 独立静审

审查性质：仅阅读源码及源文本同一性。未调用 builder、菜单、reference、Hepta parser/verify/compiler、RN、Core、native 或模型。原 direct/Adam 研究、TRAIN/TEST 及生产源均未改变。

审查对象：

- BUILD_LDL159.py，18310B，SHA256 ba385115f51cdedd0b3b96d1aeb6a91b0513bf124a17d38435efbe385472b160。
- LDL159.hia，50688B，SHA256 394f5f65e8806ab1f6b3f92bb091af2b4b1bc60d881e021645647f21a781987e。
- 原 NATIVE_KERNEL_CONTRACT.zh.md eb0df9b2…，尤其第5节。
- 仓根 AGENTS.md，22519B，c3f80e8386eb170b00af1e21de40d770c4941e464915687e728e2d14a7e79480；本研究未改 Rust/Codex，新增Python未用 __future__，原外部源码副本逐字保留。

## 结论

未发现所读新算序、scratch布局、索引和正常错误返回路径的阻断。**现有正式 borrowed Core 10M预算仍是运行阻断**；本静审不授权执行或提高预算。新增显式研究预算字段须独立实现/审阅/资格，不能在现有driver暗改限制。

逐块源文本比较 STATIC_HELPER_IDENTITY.json 715be513… 对五个既有 RN64 helper 及 f64_div_word 验证了保留变量重命名后的完整源同一性，前后源字节未变。它是正则文本比较，未调用HIA parser/verify，不代替编译与运行。原加乘两个helper的 mandatory op 下界因此确实适用于这一实际新kernel；13,276,500 > 10M 的阻断不再只是未来设计假设。

## 算序与数据依赖

ldl_schur_word 先 left×diagonal，再 first×right，分别检查非有限，最后以signbit翻转做单次RN相减。对D使用left=right=L_jk；对L_ij使用left=L_ik、right=L_jk。没有把它换成L×L先算，或FMA。

D从RN(G_jj+λ)开始逐k减，L从G_ij逐k减后除已存D_j。forward从b_i逐项减，所有y完成后再逐字除D，保存z；backward的row从52降到0，内部column从row+1递增，只读已保存更高坐标的本块stagedδ。不会提前覆盖z、读取未来y或上一块未覆盖的L。factor当前列开始前，所有需要的较早L列与D均已被本块重写。

## 索引与有限控制

lower_index仅在证明column<row的受控块中求row−1：diagonal_step、lower_step、store_lower、forward_step、back_step均满足row≥1。其最大1377；D/z/staged分别到1430/1483/1642。输入到8586，字节访问都另加0..7。所有乘加地址均远低于usize/u32边界。

有限性扫描8587字；三块、53行/列、每条k/forward/back内部最多52次，back使用remaining>0再减1。没有递归。新load_mut_word64将8个u8提升为u64后分别左移0..56再OR；store_mut_word64右移0..56后明确wrap到u8，按little-endian写8字。这里没有意外符号扩展或移位64。

## 前门、错误与完整scratch

entry先检查三个extent，再读取输入。validate先完整finite扫描，再λ非负（−0合法），再所有三块数值对称（±0配对合法）。这些门前不写workspace或output。

positive_pivot 对已确认finite的字要求0<word<2^63，拒绝±0及所有负数。检查在store_pivot之前。first_zero与overflow因此保持全部初始scratch；late第三块首零pivot保持第二块L/D/z与前106字staged，后53字仍原sentinel。无清零或诊断写。

全部三块成功后另扫159暂存字finite，才进入唯一output复制路径。正常非零u32返回没有output写入；所有已发生workspace写保留。若在复制期间被杀/陷阱，不能把正常返回证明当成进程级原子性，必须保存actual bytes并报UNKNOWN。数值状态4注册显式正确；合法positive-divisor控制不应产生它。

## 待正式资格闭合的门

本文件不确认完整native外部buffer分配器、不确认新Core预算schema、也不证明实际编译器执行。原Runtime的已读Core adapter确实给三个参数建立三份独立external root；native allocator完整块读取仍未完成。旧source快照目前只能绑定已继承package SHA b704385a…及实际文件/片段pin，尚无已核Git commit，可明确保留此来源边界。

12个符号fixture定义与完整三buffer期望已准备；没有生成一条实际packet，也未调用expected。下一步应在新预算合同及完整来源门冻结后，按父代理批准的有限后端覆盖表运行，保留首败，不自动扩预算、替换菜单或将数值结果采纳为模型权重。
