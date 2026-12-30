# hard-codec 有限算术与 owned Colab 载体独立同行审阅

## 1. 结论与身份

**ADMIT_CONDITIONAL_SOURCE_ONLY：在声明的26个合成定义案例、有限保存算术和冻结协议范围内，未发现确定必须修改的数值、接口或生命周期阻断。** 全文静读12个活跃模块与外部安装器；没有导入或调用作者数学核、fixture、producer、reader、原项目、模型、native或HIA，没有H、云、Git调用。它不是实际PASS、根签批准、全输入RN64证明或真实媒体实验。

被审源为 `ndu_theory/hard_codec_finite_arithmetic_v1/source_package`。

| 原件 | bytes | SHA256 |
|---|---:|---|
| SOURCE_MANIFEST.json | 8841 | a38cfbed428329c6efbf574d46e72150d91357060128c3a6c6516b4171a7eeaa |
| SOURCE_ORIGINALS.zip | 316152 | 41f3e0a7cc1a596ccd281b8eb28d1bbc1d77fdd2bee069f45f9f4bbb3ac55792 |
| DELIVERY_ORIGINALS.zip | 1024813 | 37b716735c8a6b421ef9bd0acc5d600ab7e0a1fb96049586ad574d5bb0d8fb15 |
| COLAB_ENTRY.py | 25059 | 7ad0a9e7e72d9a5fda4167b486016f5375a5bc17f4cf274ee3b109e59af18a7b |
| INSTALL_SOURCE.py | 10117 | 5d8cde56aa8028d5e3e9ef7c1084ed11e7f845aa656b2fe2fd49690f2518dfce |
| NORMAL_INSTALL_SOURCE.json | 432656 | d0897b7f148230ab6e63aaf5edbf19c400e8c9e2a23f5d7191d4ba3399e06dd9 |

53 payload / 54源成员，23 Python AST；交付ZIP28成员。12活跃源134615字节，连installer144732字节。最终版与已读draft01的活跃源和文稿全同，只新增MF、FIELD_FILLING_CONTRACT和PRIVATE_MANIFEST模板。

父 `codec_bounds.py` 9402 / `67b84b78d30467e6577fd6b2c67744e15e3d5bcb9384c093930c59a38789505a` 原字不动，完整28成员父包也保存。前次数学peer在 `runtime_hia/hard_codec_prospective_drift_peer_v1/REVIEW_ZH.md`，15379 / `1af8905eb3fb32c35d50a4069108954257f4149b7a4aad8d1e90a55a47812329`。本有限实验不补齐真实W/actor到完整post-head区间的证明。

## 2. 完整审阅范围

| 模块组 | 全文静读文件 |
|---|---|
| 数学与fixture | source/codec_bounds.py、cb_fixture.py、cb_producer.py |
| 独立数学reader | saved/cbr_atoms.py、cbr_main.py |
| 资源与I/O | source/cb_budget.py、cb_io.py |
| 云入口 | COLAB_ENTRY.py |
| 独立进程/实际来源 | saved/READ_COLLECTED.py、cbr_lifecycle.py |
| metadata | controls/MAKE_PRIVATE.py、MAKE_SAVED_INPUT.py |
| installer | delivery/INSTALL_SOURCE.py |

全部数学/资源文稿、CASE_SPEC、合同和正式normal/输入模板也已全文读。公开 `colab_private_cpu600.py`、`resource_profiles.py` 全文读；hepta_compute_base完整保存并读本任务相关intent、plan、execute、collect、release分支，未声称审完所有其他provider功能。父前像全字保留；I/O逐字、budget仅schema、installer完整差分已核。

独立标准库元数据脚本通过545项字节/AST/ZIP/模板关系，覆盖54源、28交付、28父成员和24AST（含installer）。计数不代替数学审阅。脚本首次把父MF files list当dict导致TypeError，修正自身schema读取后重核；SELF_CHECK_DEVELOPMENT.json保留，作者源未动。

## 3. 合成输入与算术

### 3.1 完整形状和案例

本包定义公开合成post-head，没有真实模型/native/隐藏target调用。两行 `a_c_→abcd`、`é_é_→é☃éX`，后一observed6字节、target8字节，各有两个missing underscore byte。生成位置按observed字符损坏规则；评分按UTF-8 byte tuple。

每行head形状 `(16448,3072,16000,12288)`，47808个F64词 / 382464字节；两行95616词 / 764928字节。基准missing ASCII33 logit为0，其余93列−1；其他完整词0；numeric全零head得到128/0/128。完整baseline、target、mask、head都保留。

每行13案：baseline、text三案、I/A/V各三案。text改第一missing位置94完整词，numeric改第一missing词；其余词全carry。reader独立核每个原word、全部visible位置、补丁顺序/范围和无额外坐标。正常每路径MSE为26×31360=815360项，byte-DP为13×(4×4+6×8)=832内部格。负例另计：15个case负例最多各增加31360项，另1个algebra负例，不能把正常计数当全部工作。

### 3.2 RN64和整数格

producer保存24个quantizer点（6 baseline+18 numeric候选）的输入、I/V首加、乘积原word和整数，比较冻结有理参考；另10个Fraction→F64点覆盖zero、半最小subnormal、负数、正常半格/binade进位。它们不是任意输入machine proof。

独立 `cbr_atoms.py:36–90` 不调用浮点舍入/参考核，从原word分解sign/exponent/significand成精确有理值，使用左右邻词中点和尾位奇偶判断RNE格。负数邻词方向反转，zero格用±2^-1074；整数用偶k闭格、奇k开格。I/V先核x+1返回，再以该实际词乘255/2；A仅32767x。正常50次中点关系来自16个I/V点×2+8个A点+10辅助点；24不是单独RN调用数。

**FA-Q01：signed zero仅数值等价。** `rounding:59`及父word解码将±0视作同一有理值；原word保留，但没有单独证明underflow零的sign bit。后续整数/评分不区分两种零，本结论成立；不得升级成含signed-zero符号的完整逐bit IEEE conformance。

**FA-Q02：8192bit是中间数条件。** 父核限制输入及缩放结果，`(2^8192−1)/(2^8192−3)`可在初始域内却被RN缩放安全拒绝。作者已补文稿。固定fixture最大dyadic指数1075且MSE整数小，不触及此例；不声称全部初始8192bit输入可完成。

### 3.3 First-max和target-free界

四个完整94坐标盒和六个text点用对更早索引严格大于、对更晚大于等于的first-max门，保存93比较。earlier tie/overlap拒绝，later tie/interval成立。I/V的0±2^-50、A的1/2±2^-50以及text并列/tiny保留硬切换；point-stable不表示参数邻域稳定。

producer在合法target端点算平方差最大值；reader以 `(k'−k)(k'+k−2t)` 独立因式分解核。对t仿射的绝对值最大在a,b，除完整N(b−a)^2得到模态界。A target包含−32768，span仍65535。text最多一个byte替换给1/n，原分母max(1,n,nt)≥n；joint界sum(eps)/8+max(eps)/2不假定最差模态不换。

每案仍完整算同target的signed质量和joint差并核界。producer两行DP，reader完整二维DP；reader逐整数求全MSE。row1 baseline byte距离4、字符距离2，负例保留此差别。`target_reads=0`只描述前瞻界没有外部target查询，不表示评分不读公开target。

父式(11)一般区间四角证明在数学peer已核；此包numeric界为退化point interval，没有穷举一般非退化区间，也没有运行G+/reset。15/32、3/8仅固定父证明常数，不是实际NDU收益。

### 3.4 与原媒体和模型的边界

T/I/A/V次序、94 first-max、两阶段/单阶段RN64、half-even、全MSE/byte-DP数学定义对应已审codec。这里不调用PNG/WAV/AVI emitter/parser、numpy argmax、真实target release或paid-J native。合成head不伪装模型输出；父稿真实26-packet assay和572次真实codec/score仍是另一个合同。

## 4. 独立reader与负控制

`cbr_atoms/cbr_main`仅依赖标准库和彼此，静态import中没有producer、fixture、codec_bounds或媒体codec。seven-originals精确角色集、最终换行、26条和连续ordinal均强制。machine词接回CASE_SPEC；完整head、baseline、target、patch、row/mode、drift、scope flags全部核验。

16负例保存完整mutated record和同一正常判定器的拒绝原因，覆盖first tie、假stable、94缺项、NaN、首加/乘积、odd integer tie、audio score、平方和、byte-DP、joint、visible、模态、零漂移、参数半径、earlier box。部分先被exact input/schema拒绝，不能称每例都触达最深数值分支或所有坏输入已穷尽。

云入口先durable保存producer七件，再运行独立reader；二者共享进程，不共享实现。收回后的READ_COLLECTED在新进程重跑同一个独立reader，规范JSON比较全部SAVED_CHECKS/NEGATIVE_CHECKS；这不是第三种算法。source-before/after和完整原件另核。

## 5. 私有输入和真实生命周期

十件固定private总215904字节，加根审原文≤128KiB，总≤346976字节/11件；入口25059字节。符合冻结协议16件、每件4MiB、总8MiB、code256KiB，无模型/旧venv/native的隐式依赖。

MAKE_PRIVATE先核完整MF和每个源文件，只允许根填写passed、四个exact flags、完整本版MF。entry在导入算术前接actual attestation的task、intent/account、endpoint/kernel/session、全部private字节与平台资源。入口不自行allocate/release，正式plan/execute/collect走现有注册协议。

cbr_lifecycle要求三组normal/start/status/全部read_pages。只有第一次plan前账号可由根选择；失败或未知效果后不得改同key参数。页内bytes_hex、text、offset、size、EOF全接，并与terminal seen/stored、synced、untruncated、no error相等。若本地保存另有request/response封套，须保留封套并原字提取约定content text，不能重序列化u64或放松parser猜层级。

独立reader完整接同TASK/digest/provider_request_id/provision_key/account/intent、source/private、单次owned runtime/kernel提交、bound/release、resource contract、成功停止child、collect五产物和两日志。stdout必须逐字等于RECEIPT、stderr空。孤立inner passed、REMOTE_TERMINAL、只有文件都不能替代owned release。

公共协议pin `1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9`、资源contract pin `5262a4deef15c0351b85daf87ff8afea07fc8582ce7f865f4adcae45cf7bf625`均有完整源。它们是保存的公开协议依据，不是当前账号可分配证明；根仍须核现役源/profile和本任务owned plan，不继承旧implicit runtime。

## 6. 资源与保全

| 阶段 | work/close/absolute秒 | CPU soft/hard秒 | AS | 主要帽 |
|---|---|---|---|---|
| source安装 | 90/30/120 | 90/120 | 256MiB | stdin≤1MiB、单文件4MiB、展开16MiB；normal150秒/512MiB |
| 两metadata | work60/无独立关闭状态机/absolute75 | 60/75 | 256MiB | 根输入128KiB、normal90秒/512MiB、完整源前后 |
| 云内两算术路径 | 120/60/180 | 90/120 | 256MiB | producer7件≤2MiB、math9件≤2.5MiB、ZIP<3MiB、单文件4MiB |
| 新进程saved | 120/60/180 | 90/120 | 256MiB | 输入cache32MiB/384件、自有ZIP36MiB、RESULT4MiB、normal210秒/1GiB |

官方600秒、CPU550/560、AS16GiB为平台父边界，entry进一步下调。work120从入口起含bootstrap、producer、reader和负例，非两个各120秒。closing只锁一次，第二次到期直接_exit124；CPUsoft90可先触发关闭，hard120/外部终止可能早于60秒closing完成。未实际验证运行耗时/内存，硬帽不是性能保证。

成功归档32成员：平台/entry/lowered4、private11、run16、FILE_INDEX1。ORIGINALS.part00是单个普通ZIP_STORED，从offset0到whole EOF，没有其他片。entry核body总量、namespace和CRC/EOF，再create-only写/fsync/readback；ARTIFACT_INDEX与receipt另存，平台自动两产物，所以显式3件、取回5件。

reservation写前非退款，partial不删不重试。每case流append后fsync；finish补父目录同步和全回读。捕获错误保存phase、返回状态、完整可读前缀及errors，关闭归档受同一deadline。硬终止/磁盘错误不保证32件全档或未finish stream目录持久；只有已完成相应fsync的前缀可作保全事实。source-after、archive、receipt任一失败不提升整体成功；saved仅接受COMPLETE且无preservation_errors。

installer先全ZIP/MF/AST，再创建唯一新root；文件0400、目录0700，ROOT.parent与内部目录均有fsync。inline源码和421895字节stdin全字等于delivery，host/key/cwd/resources逐项核同。失败不原位续装，不借旧actual。

**FA-Q03：非通用finite-JSON证明。** 外层parse_constant拒显式NaN/Infinity，但未统一parse_float拒1e999溢出；数学originals的cbr_atoms.parse拒全部float，有理格式严格。当前固定数学schema不依赖通用float放行，未发现因此必错链；不能把外层命名当通用finite-JSON资格。另版generic修订不应原位改本源。

**FA-Q04：metadata成功不保证reader容量。** MAKE_SAVED_INPUT有40MiB/96文件帽，reader全源+inputs cache32MiB/384件，各日志/ZIP更紧；未来异常冗长封套可能被reader安全拒绝。根须填完整原text/分页并检查实际尺寸，不能截断凑帽。

两个metadata helper没有科学入口那样的catch/finally归档状态机：60秒check抛错，75秒hard signal终止，已有create-only文件保持，错误由完整正常请求/服务stdout-stderr/状态保全。不声称metadata必产失败ZIP或独立15秒关闭阶段；这不改变科学child与独立saved的120+60合同。

## 7. 准入条件与未证明事项

冻结source、INPUT、ACTUAL与resource内root flags均false或null，本peer未填。根仍需审当前正式source/profile、源安装和metadata原件、实际账号及task-owned plan；资源不可用、unknown effect、身份/预算不符保持拒绝，不借用未知runtime。根告知的安装成功及账号readiness失败是外部新实际，不在本peer中改写成科学执行或继承成功。

未来实际准入必须收齐：三阶段normal/start/status/全页；五产物与两日志；entry/private/source before-after；32成员全档和FILE_INDEX；26案例/完整head/50 midpoint与16负例；单次child及owned release；新saved进程全结果/保存档/终态。孤立内部PASS不够。

有限PASS仅覆盖26个合成定义案例和它们的保存来源，不证明真实媒体assay、W/α统一区间、全域机器舍入、参数球、hard梯度、encoder语义、ordinary paid-J改善、NDU训练接受或旧HOLD改判。原hard端点门保持独立。

## 8. 完整交付

本目录保存draft01、最终54源原字、完整29文件delivery目录（其中含28成员原ZIP）、readset、545项独立元数据结果、脚本及本报告。完整文件manifest和peerZIP另封，所有原件可在本地复核，无Git写入。结论仅绑定a38cfbed；根签和未来actual另存，本peer的actual与root_admission保持null。
