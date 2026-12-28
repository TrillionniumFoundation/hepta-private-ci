# 固定三角数学诊断及后继有限端点协议

## A. 已实现的有限工作

对象固定为已观察的J-priority trial（c5553365…）及原baseline58b6。只计算baseline、trial_control_baseline_hard、trial_actual三个角。选择已观察H_I下降的该臂是公开的事后诊断，不是未见数据检验。equal/NDU-only原件仅保留背景，不加入区间矩阵。hybrid只是保存表上的归因量，不宣称可实现策略、生成过的端点或新模型。

每角独立执行source/run_corner_once.py，新namespace按上述顺序固定。完整核新source MF、两个literal input原字和来源review，使用十件原字f3148 kernel。全部数学请求/返回/primitive trace先耐久ACK再继续。除显式terminals替换外不改输入。模型、foundation、projection、native、codec、目标loader、提案、采样调用均0。

每角固定2行/18terminal/8C0/48CE/6context；260exp区间/520point、96log区间/192point、1ln2、8cubic/3104二分步；138完整记录。三角合计780exp区间、288log区间、24cubic、9312二分、414成功记录。每角20,000,000操作门；不追加精度、项数、角数或重试。失败或区间无法分辨时保留前缀。这是新数学评估，不是零科学旧数据读取。

interval_split.analyse随后消费三个完整corner结果和原字J-priority PROJECT/TRIAL RESULT，五列固定有理短链计算A/B/C；不调用exp/log/cubic、不展开393216维梯度。输入各<=256KiB、算术对象<=2048bit dyadic。原exact g·实际F32位移从原件读取，不重算dot或冒称逐乘积独验。

## B. 必须补齐的来源

baseline已按全SHA复制已成功联合82原literal5输入与来源，并在新数学入口固定其12530字节原件；trial必须从独立TRIAL saved reader后同一verified图新映射为literal5。六份小RESULT不足以构造18节点全表。精确字段见REQUIRED_INPUTS_ZH.md；不得改名旧phase/71callback冒充新trial的39callback，不能用另一profile PASS代替。

root填写ORIGIN_REVIEW模板真实pin与完成事实，默认false。入口检查调用方来源声明和输入pin，不自称重新审完上游大图。当前三个actual job/结果均null。

## C. 每角资源与保全

work600秒；超时先武装D=min(entry+720,开始closing+120)再抛异常，closing到期直接_exit(124)，timer保持到stdout flush后_exit。CPU soft480/hard600秒、AS1536MiB、core0。默认SIGXCPU可能先终止，只保证已耐久前缀，不能承诺完整ZIP/receipt。

记录cap320MiB；primitive单请求/返回2MiB，两个输入各4MiB。138成功记录的形状界为2×4+136×2=280MiB，320MiB另限制异常记录，原trace不裁剪。元数据cap4MiB；STORED archive cap328MiB，最多512成员/名1024B；预检800MiB工作空间。ZIP含归档前完整run；最后RECEIPT独立引用ZIP，不制造SHA循环。

三个角顺序分normal；累计record cap960MiB、archive cap984MiB，不假定压缩率。它不满足public Colab32MiB合同。root另选真实host/normal，建议外层至少780秒/2GiB，但本包不预填host资格。关闭120秒包含源/输入后读、INDEX/PROCESS、全ZIP CRC/EOF/字节核验；任一错误禁止PASS，无时间内成功承诺。

## D. 判读

逐列保留A/B/C严格区间和word mismatch，不以中点判主因。只有严格符号/大小分离才可指出某项足以解释下降；交叠即未分辨。B不自动叫曲率，C不是通用IEEE证书，A不是唯一因果归因。原三臂接受/拒绝与external_adoption=false不变。新word-real符号也不回写旧门。

所有输入已曝光，无法证明全局首跑；只登记本源/本key/本次实际调用，不填虚假全局absence。

## E. 后继模型协议，尚非本包已实现outer

若继续原NDU-only目标，可从同W0和原固定gJ方向另立两候选：Delta0取原NDU-only实际F32位移，固定lambda=(1/4,1/16)，W_lambda=RN32(W0+lambda*Delta0)。原gJ词dot实际新位移严格正才进新图。这里是缩放已观察位移的后继研究，不伪称与未舍入方向的1/64、1/256点同字；不按新结果再选lambda。

每候选重算2行缓存projection共8Linear/8Pool并建新ticket；完整新N2、18bundle/72payload全批seal/readback后读原旧export。J严格升才为J-only规则ACCEPT，四H报告取舍。若另加4H规范，须事先声明，不能看结果后选择哪套规则算胜利。两候选全留存，无正增益承诺；F32不变/dot不正/来源资源失败均SKIP/HOLD，不加步换seed。

两候选上界：16Linear/16Pool、0foundation；2新N2、4roots、32paid children、512ticks、36bundles/144payload、16C0/20wire commands、0新VJP；旧export body reads总6、target release总2。离线枚举账与规范路径tariff分开。该后继协议尚无新完整projection/生成/归档outer，不是部署lazy采样器。

先完成A-D保存数据诊断，再决定后继模型实验。不修改或追加现有三臂/FULL94/B源。
