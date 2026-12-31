# 新 KL 单文件数组审计器：独立静态接口审阅

## 结论

**在固定原件、固定源码及主线程补充的完整进程终态观察条件下，未发现阻止本次唯一只读审计的具体接口或数学错误。** 这是静态接受，不是数组审计已通过，也不授权由本peer执行。

审阅对象为未引用tree `7dc9951ff3ffccf70923da1a2d5b660c6e709683`：
`audit_collected_kl_v1.py` 48246 B，SHA256 `594f0957cc8b2e4769f95df80bf48ba3005b83248161576e48e50866d55d30c3`；
`PROTOCOL_V1_ZH.md` 8012 B，SHA256 `b06eef2d3b7a8f21ae8ec9d01cd12520b3188d20f1d06aaf794881374c683f80`。
完整读655行源码及协议、312 B dispatch；仅静态解析两段Python字符串，核其原文字节分别等于原f32_exact.py和npz_reader.py。另全文读取冻结producer的kl_io.py、kl_metrics.py，核对已有固定RESULTS/OPERATOR的JSON字段。0 Python import/执行、0 NPY/NPZ解码、0模型/原生/科学/资格、0 H操作。

## 逐项接受

1. **NPY与ZIP接线。** producer kl_io.py 133–174行使用v1 NPY、descr/fortran_order/shape顺序、16字节补齐与LF；审计149–167行按同一表达式重建header并逐字比较，且旧npy()先验证dtype/shape/payload长度和原数组SHA。stage成员顺序call_ids/hidden/logits，patch为row_ids/rows/original_rows，均与writer一致。新manual ZIP同时核local/central、stored、长度/CRC/成员SHA及连续覆盖，8容器47成员；不调用旧npz()/outer_zip()，也不重开ZIP。creator/internal/external属性不是逐项规范化对象；固定整文件SHA已绑定这些实际字节，不宜把布局核验扩大成所有ZIP metadata均唯一的定理。

2. **元数据与记录关联。** 22/21项outer/science来源表互相对应；OUTPUT_MANIFEST的文件名单与每个bytes/SHA精确一致。7份NPZ绑定RESULTS的路径、完整归档身份、数组身份；6stage的顺序与call ID分别为1–32、33–64、65–76、77–108、109–120、121–152。与已缓存的固定RESULTS字段一致。152行及1140 positions、S=230、32新前缀与旧44去重均有门。旧parent teacher/protect数组未取得，代码和报告正确限制为新outside SHA/current argmax及旧摘要内部一致性，没有冒称重算历史parent差分。

3. **精确F32、argmax与负零。** 原helper的有限word→2^-149整数映射正确；排序键负数为负magnitude，±0同键，以严格大于更新最大者，保持first-index tie语义，与producer np.argmax合同一致。差分先解码两个F32位值再做整数相减。±0位不同仍登记bit change，数值差为0；outside要求逐位无变化，因此不会用数值零掩盖未编辑行的位变化。全词表扫描/配对不只抽3编辑行。KL界方向是parent→candidate的精确stored-logit softmax点态振幅平方/8；不复算或使用近似KL作为门。

4. **范数与isqrt。** 384坐标差得到q=N/2^298，代码核q·2^298为整数，再核r²≤N<(r+1)²。qrecord默认分母为2^149，故输出[r/2^149,(r+1_{r²≠N})/2^149]正是外向范数区间；N=0时退化为[0,0]。这里没有把float32减法或浮点sqrt当精确值。

5. **目标、EOS和负结果。** teacher/free每一步都核输入前缀、实际argmax与unit margin，并要求相同输入的hidden/logits逐字相同；四条生成链均固定三步、最后EOS，前两步无EOS且无其他停止条件。64个新32配对重新算阈值、argmax与精确界；阈值失败保持失败，未设为候选准入门，也不借平均KL改善覆盖负结果。

6. **guard与导出。** 普通stdlib、zipfile/cp437以及两个已哈希的嵌入helper均在安装guard前加载；后续使用的ast/struct/hashlib/base64/Fraction已在相同进程预载，未发现必需的懒import接线缺口。guard之后仅两个固定输入各一次只读打开；完整文件SHA、读取前后fd身份和关闭计数保留。该“两文件”账本不包含Python启动与stdlib导入的文件活动，也不是恶意代码沙箱。6段42008 B导出只复用已有解码view，base64固定56012 B；PARENT_NEW32被明确标为已曝光开发/校准数据。

## 终态、资源与完整成本条件

主线程新增的 `/usr/bin/time` 包裹同一Python3.14 `-I -B -c SOURCE`，stdin保持原312 B，不改变审计源码或输入。这可补足Python从启动、imports到最终flush和退出的wait4范围CPU/wall/RSS；H服务与time观察器自身成本仍未知，不应填0或声称包含。time的格式化精度也不能冒充纳秒测量。

接受实际结果必须同时得到：

- 外部同身份终态成功/exit0，完整stdout与stderr；若外层被杀或time回执缺失，保留UNKNOWN或不完整成本；
- time记录确实属于此Python child，且Python退出码为0；不能仅因stdout曾出现status=passed就接受；
- 唯一最终passed JSON、dispatch源摘要与固定SOURCE实际字节相符，以及全部最终数量门；
- CPU/AS/affinity等实际安装记录符合限额。代码只收紧已有RLIMIT，不扩大父限额；最终59秒阶段门和60秒alarm仍可能导致明确失败，不能预先保证预算必过。

main最终write/flush异常会令返回码1，且最后一次输出异常不重试。较早checkpoint输出失败会进入failed记录流程；不得把这种后续失败记录当原checkpoint写成功。内部wall从imports后START开始、CPU/RSS截至最终序列化前，只作内部区间；完整Python寿命以外层观察补足。无新增suite或真实参数读取。

## 对执行者的最小交接

可按原冻结source+dispatch进行主线程唯一准入；本peer不修改任何已冻结文件，不发起执行。若实际失败，保留原partial账本/终态，不自动换key或重跑。后续公开结论仍需等待真实数组审计终态；当前只登记“静态接口接受”。
