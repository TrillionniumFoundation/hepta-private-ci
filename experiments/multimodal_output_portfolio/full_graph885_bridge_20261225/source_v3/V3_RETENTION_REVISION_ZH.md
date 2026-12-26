# v3：仅修正返回原件的存储表示

## 首次 v2 失败保留

固定 v2 首资格 normal h job 为 1a2b0b5f1b9-d253-2c623。外层实际 exit1，child_status=timeout、child_exit=-9，等待记录90.16000362695195秒；child stdout/stderr均0。完整原档78,653,002字节，SHA256 6cf9c9aa26876861a65b2d5dc83e52fc1fefda892a376c32b96259808dc59c66。原源码 c0717866a4927851fc741f32d57443da53e2be7ef1909dbd9575c26a70c2dfd3、执行器 c2bcb9d7d4c208aa45f8795df4b6d9f45f44a9d2c3fe397ebecdb16208c9f848不覆盖。

唯一只读诊断 job 1a2b0ba4dcb-d253-2c6a0 实际 exit0，2.207653736928478秒，仅检查原manifest、JSON与文件元数据。没有解码NPY、导入模型、写原件或重复科学。完整54,423字节输出在不可变Git blob f1e3624a5414acafecef70c1af670774bee2c34a，SHA256 edfdae1ef2f62c7eb58abef2d6dcb564b4fe86d0d55af51b4274241702742656；reader源blob cbc9d3a5fa46da94cdb187ca0fcdb59bd95caaea。

实际有19/43个完整图、2/3次完整反向、16/36项差分记录，后者覆盖encoder_w、encoder_b、body、adapter的两目标、两步长，最大已保存scaled_error为6.812649792578172e-12。尚未到完整删块见证、资格优化步和6个参数拒绝，不补写未发生结果。597个事件编号连续，122个operator返回已经保全。记录的QVI步为6080、actor399、20段反向合计40、initial_reverse2；encoder/initial各20包含独立静态基线的一次。

最后事件597是call00122_forward的before_call。该返回目录存在，但没有RETURN.json和after_call。冻结源码只在函数返回后创建这个目录，因此可据控制流判断第20次forward已进入保全；其完整返回、trace计数和资格验收没有保存，不能将预期算子数填作观测，也不能将其计为完整通过图。科学RESULT/PROCESS/close/inner manifest均未生成。原失败和所有已付计算继续独立计入成本。

外层manifest共55,330项/345,889,035字节；science部分55,217项/345,017,905字节。其中54,341个NPY共49,748,288字节，261个typed RETURN共294,895,137字节，597个事件共356,529字节。raw cap与单文件64MiB门没有证据显示被触发；实际终止原因是outer child wait。

## 有限的时间证据

文件mtime是墙钟元数据，不是CPU计数，也不是隔离的I/O测量。19个完整forward的before_call至after_call mtime跨度累计72.89548608秒；18个包含新数组的forward从首个新NPY写时点至RETURN写时点累计70.238839998秒，before_call至首数组累计1.961013116秒。所有具备新数组的完成调用该保全尾区间累计79.307985274秒。中间可能包括调度等待，不能据此声称准确CPU或硬件带宽。它足以指出数万次逐文件fsync/readback及重复深层JSON的实际风险。SIGKILL前没有进程rusage尾记录，child用户/系统CPU是未知值，不写为零。

## 最小格式改动

v3保持实际NPY序列化的原字、dtype、shape和标量IEEE字；只改变存放位置。每次capture：

1. 以独立RETURNED.json保留已返回operator的id、实际trace计数及call区间；请求/纯快照的该字段为null。该意图写失败仍尝试保存整个返回值，最后作为失败报告。
2. 重新遍历本次对象图，用capture内token保存别名、不同但等值对象及循环。绝不按跨调用Python id跳过内容读取；同一数组变更后会重新序列化、产生不同内容身份。
3. 每个NPY、typed node和完整图描述用kind+SHA256内容身份索引。已经完整提交的内容可被后续图引用；同次pending记录也合并。只有完成pack和RETURN读回后才进入全局已提交索引。
4. 新记录顺序写入该capture唯一PAYLOAD.pack；64KiB缓冲减少系统写，保留完整短写循环。收尾一次fsync、close，并对实际完整字节作读回相等检查。失败前缀仍保留；不截断或覆盖。
5. 一个compact RETURN.json绑定pack整体SHA/长度/记录数、root图和前一完整RETURN SHA。大数组和对象内容不在RETURN里再次展开。没有完整RETURN的pack不能被当作成功或后续复用来源。

NPY保留的是原NumPy NPY快照字节，不是任意数组底层内存的未使用padding、strides或外部base allocation；这一点与v2相同。dtype/shape、值字、C/Fortran NPY布局都在快照中。Python对象保存为typed结构和类名，reader不导入/实例化类，不执行pickle。读回保留alias/cycle关系，不把记录解释成可再次运行的owner或模型对象。

内容复用依赖正常SHA256身份与create-only、无外部写者的任务目录合同，不是任意恶意篡改的认证证明。reader重新核pack及每record SHA、长度、kind、NPY header/body和前驱链；后续整体原档仍由既有manifest/CRC/SHA验证。

每pack固定小于64MiB，最多250000条新记录；reader在扫描前限制4096 captures、总2GiB、2000000条索引，单NPY header≤65536字节、对象深度≤256。此处限制存储/解析，不声称能阻止调用者在capture前产生大数组或np.save临时分配。原3GiB地址空间门保留。出现类型、写入、长度、配额或读回失败时保留已有前缀并终止，不把这种失败当成低质量模型提案。

## 计数和诊断

fg_engine仅增加完成调用的retention metadata与wall/processCPU采样；物理函数、调用次序、两目标、梯度及验收都不变。RETURNED里的computation_returned、完整RETURN和旧after_call是三个不同边界。硬杀可能只留下前一边界。新RETURN另记capture开始到manifest前的wall/processCPU；它包括序列化、哈希、写入与读回，不宣称测得每个物理primitive或硬件公平成本。

17个资格初值仍由原字fg_inputs.py写COHORT/*.npy及INDEX.json；训练仍通过同源完整资格/归档准入，再读取这17个原文件。新pack不替换或推导这些输入。fg_parameters、fg_step、fg_qualification、fg_scientific_stage、三vendor以及78成员闭包都不改科学字节。

## 固定纯存储门及资源

新增十组必要纯存储夹具：精确NPY/标量字；alias/cycle；跨capture变更；等值内容复用；非连续array；正短写；零写拒绝；部分写失败；截断/摘要拒绝；对象引用/NPY header边界。全部原返回/写入前缀先保存再断言，不读旧数组、不调用模型/QVI/optimizer。它在同一个资格child内、模型闭包加载前运行；没有新的科学图。其成功原RESULT及全部文件由outer manifest封存，训练准入要求同源十组全部通过。

43图、36FD、3reverse、FD阈值2e-7、四删块门、全部885提案、基线Emit3、两开发context、16轮上限/首次不接受即停完全不变。qualification仍85/90 CPU、90秒wait、120秒父计时、normal h150秒、raw/archive各1GiB、单文件64MiB、3GiB AS和4GiB normal h；没有提高预算。训练原550/560 CPU、600秒child及其余门也不改。减少保全时间是可检验预期，尚无v3速度或成功结果。

v3必须完整源码冻结后另获一次执行授权。它是新的固定资格，不是把v2未完prefix认作通过；任何新的计算与旧失败计算均分别保留。首资格成功后仍需root独立核实际终态、所有原件及archive，才可授权训练。没有自动重试或阈值回调。
