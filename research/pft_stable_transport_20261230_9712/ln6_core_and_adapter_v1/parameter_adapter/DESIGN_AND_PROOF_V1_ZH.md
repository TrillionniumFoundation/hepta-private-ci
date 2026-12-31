# 新 KL 候选的 LayerNorm 参数取得：来源与精确转换

## 1. 本次交付范围与当前状态

本包只准备参数取得函数和静态合同。三个 Python 模块只经文本阅读与 `ast.parse`；没有导入、运行、资格测试、真实参数读取、模型构造、checkpoint 获取或包络计算。选定候选是新 `KL_PATCH.npz`，没有 V3 回退路径。实际新 KL manifest、patch、rows 的三个独立 pin 尚待原科学完成后封存，本包不填猜测值。

取得函数返回四份 little-endian F32 字节：parent rows 1536 B、new KL rows 1536 B、gamma 512 B、beta 512 B，共 4096 B。这个长度是数学核的输入边界，**不是文件读取成本**。它也不能单独证明 body、全部 50301 个 outside rows 或 head bias 不变。因此返回 `core_binding_created=false`、`invariance_independently_verified=false`，不自行调用整数包络核。

## 2. 已冻结科学源究竟保留了什么

`run_kl_comparison.py` 的源 SHA 为 `4a2cf750e27d5e936a5546cb90099619afcdb437be4f5f5a549292641794e46d`。其中 120–139 行把新候选保存为 `KL_PATCH.npz`，只有 `row_ids/rows/original_rows` 三项，并写 `KL_PATCH_MANIFEST.json`。manifest 保存新 patch 的完整 bytes/SHA、每项 payload identity、parent head、checkpoint、capsule、source freeze、construction 文件身份，以及 `new32_outputs_seen_at_freeze=0`。

`kl_native.py` 的 `parameter_state`（25–28 行）只记录各参数的 shape、dtype、bytes、SHA。它没有导出 gamma/beta 的参数值。原 capsule 同样只在参数记录中提供两者的 promoted F32 identity。不能从这些 hash 反造参数，也不能把身份记录当作已经读取到值。

最终 C2 outer 源 `public_kl_bundle.py.in`，SHA `2499ada027a57522770cbc067c9e281b491a3f623a874148763db0bdf9858bc4`，把原 checkpoint 放在本任务 `cache/model.safetensors`；结果包显式 `checkpoint_in_result_archive=false`，白名单也不包含 checkpoint 或两份 LN tensor。源码未主动删除该缓存，不等于 cloud stop/release 后缓存仍能读取。**本轮尚无一个已核验、可用的 checkpoint 本地绝对路径。** 后续只能由 root 提供已有、授权、可读取的同 SHA 原件；本模块既不查找路径，也不下载、恢复云会话或修改结果白名单。

## 3. 已知来源身份

| 对象 | 已记录边界 |
|---|---|
| checkpoint | `EleutherAI/pythia-14m`，revision `f1545025bb394553a7f4e547db0874886f05ef9c`；28143920 B；SHA `116a02532db461f91386a5b20f942ff2c8d4de7341e21b55caafc3d7b25f49a1` |
| gamma | `gpt_neox.final_layer_norm.weight`，shape `[128]`，promoted F32 512 B；SHA `049faa6b518c132c49aec911d2f29101873e93cb04de6fb990d38779a022bea3` |
| beta | `gpt_neox.final_layer_norm.bias`，shape `[128]`，promoted F32 512 B；SHA `844534aaf486536ab1b4c8f8ad8e8d5006520e48c9d4e1d2147632dbd03f410b` |
| parent selected rows | `[0,2502,4797]`，shape `[3,128]`，F32 1536 B；SHA `c0fcabdea987c63fa53b1dff8e15dce557ce64e607e2990ab5b46c26324f30ab` |
| capsule metadata | 92818 B；SHA `6b6521724f1cad28789ba4e4a43894345287fd4e627b006f8db697b69054d923` |
| new science freeze | SHA `641a4ae2712e0d3ee15cebd33ea4c63a2ee7dfa8c9a97a741444b8ae5203cbf1` |

两份 LN 的记录是 strict model load 后连续 F32 字节身份。它们没有证明 safetensors 中的存储 dtype 必为 F16。实现只允许从真实 header 读到 F16 或 F32；其他 dtype 拒绝。固定原实验有 76 个模型 tensor，helper 对 checkpoint 的 header 也要求恰好 76 个 tensor；这是本固定 checkpoint 的格式范围，不是通用 safetensors reader。

## 4. 一次完整 checkpoint 哈希与两个 tensor 的同流提取

`checkpoint_layernorm.extract_layernorm(path, trace)` 只接受一个明确绝对路径。打开采用只读、禁止末级符号链接、close-on-exec；fd 和路径必须指向同一普通文件且长度精确为 28143920 B。

先读 8 B little-endian header 长度，再读至多 65536 B header。JSON 必须是对象，重复 key、浮点数、非有限常量、超过 20 位十进制整数、未知 tensor 字段、超大名称/shape/metadata 都拒绝。每个 tensor 只接受 F16/F32、至多 8 维、正整维、合法 `[start,end)`，并验证元素数乘字节宽度等于区间长。排序后所有 76 区间必须无重叠、无空洞，恰好覆盖文件 data payload；target 两项必须 shape `[128]`。这是格式校验，不读取其他 tensor 的数值。

然后沿同一个 fd 顺序读完整剩余 payload，每次最多 65536 B。所有返回的文件字节只进入同一个完整 SHA 流；只有与两个已核 target 区间相交的 256/512 B 被额外保留。不会把其余参数全部物化为数组，也不会第二次从磁盘读取 target。文件末尾再做一次 1 B EOF 检查；正常返回 0 B。完整 SHA 必须等于固定 checkpoint SHA，fd/path 的 dev、ino、size、mode、mtime、ctime 前后也必须相同。

完整 SHA 验证后才逐值解码这两个 tensor，各 128 项。保留值与哈希使用同一读取流，避免“先校完整文件、再另开文件读取未经绑定的新值”的差异。只有一次完整 SHA pass；前后 metadata 相等不是第二次完整 hash，也不是对任意恶意 Python 调用者的隔离边界。

## 5. F16 到 F32 的精确位转换

设 half word 的符号、指数、尾数为 `s,E,m`。E=31 的任何输入拒绝；不对 NaN payload 作规范化。

对 normal（1≤E≤30），F32 编码为 `s<<31 | (E+112)<<23 | m<<13`。二者实数值同为 `(-1)^s (1+m/2^10) 2^(E-15)`；F32 的 23 位尾数足够精确容纳这 10 位。

对 subnormal m>0，令 k=floor(log2(m))，由整数 `bit_length()-1` 取得，0≤k≤9。原值为 `(-1)^s m 2^-24`。F32 指数为 k+103，尾数为 `(m-2^k) << (23-k)`；故重建值精确等于原值，无舍入。m=0 时直接保留符号位，+0/−0 不合并。

若源是 F32，逐 word 检查 exponent≠255，原 32 位直接保留。最终两份输出各 512 B，必须分别匹配上述 promoted SHA。只有这些 target 的数值有限性在本函数核验；其余 74 项只有 dtype、shape、offset 和完整文件身份校验，不宣称全参数逐值有限性重新验证。

## 6. 新 KL 小补丁读取

`new_kl_parameter_patch.read_new_kl_patch` 要求 root 在实际派发前给出三个独立外部 pin：manifest bytes/SHA、patch bytes/SHA、new candidate rows 的 1536 B/SHA。先验证 manifest ≤16384 B，再验证整个 patch ≤3802 B。所有源字段保持 exact，新 KL source freeze、capsule、parent head、checkpoint、row IDs 和 original rows 身份必须一致；未知字段拒绝，不能通过把旧 V3 archive 改名来接入。

仅实现已冻结 `kl_io.save_npz(kind='patch')` 的格式：三个 ZIP_STORED 成员按 `row_ids.npy/rows.npy/original_rows.npy` 顺序排列，local/central/EOCD 互相绑定、无额外字段/注释/数据描述符/压缩/重复成员/重叠/前后缀空隙。各成员 CRC 与完整 archive SHA 均核验。NPY 必须是原 writer 产生的规范 v1 little-endian header，shape/dtype/顺序/长度严格匹配；不执行 pickle，不导入 NumPy，不使用通用解压器，不向文件系统提取路径。

ZIP 外部权限属性不是参数语义，也不用于实际文件提取，因此不要求 S_IFREG 位。原科学 writer 的 ZipInfo 没有设置该位；要求它反而会拒绝合法原件。实际 member 名称、偏移、大小和 bytes 已被完整固定。

两份 head payload 逐 word 拒绝非有限 F32，保留全部原始位，包括 signed zero。parent rows SHA 必须等于 capsule 记录。整个模块只会解码这一份新 3802 B 以下的补丁，不会重读旧 V3、原 target/protect/stage NPZ 或 capsule binary。

## 7. 核接口与尚待完成的来源闭合

`acquire_new_kl_parameters` 先读新 patch，再读 checkpoint，返回四 buffer 与来源记录。核心 API 为 `bound_three_row_head(parent_rows_f32,candidate_rows_f32,gamma_f32,beta_f32,binding,trace)`。核心要求六键 binding，来源包含 parent、candidate、gamma/beta source、invariance evidence 四个 hash。

取得函数尚不制造这份 binding。实际前必须核同一 new KL science 完成记录与独立 audit，至少确认：parent 76 项身份；安装时只改变这三行；50301 个 outside rows、body、bias 不变；LN 轴/方差除数/正 epsilon 与 frozen model 源一致。四 buffer 本身不可能证明这些外部条件。未来 `invariance_evidence_sha256` 应指向经过逐字段核验的具体证据文件，而不是任意非空字符串。

核心的结论仍限理想实数 LayerNorm 与 exact softmax、温度 1。取得真实参数不会自动给出 native 全前缀舍入误差 eta，也不会把理想包络升级为已验证的 native population KL 上界。
