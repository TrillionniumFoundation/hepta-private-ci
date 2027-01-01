# Bank 唯一失败的模块连续性诊断与最小补丁 V1

状态：SOURCE_ONLY。未执行新 Python、AST、导入、模型、owner、provider、测试或 Git ref 写入。
本包保留原失败，新增源码只补同一 guard 拒绝时的证据；不改变接纳条件，不授权重跑。

## 1. 实际发生的前缀

observation 为 c756a497247e7b5101daff67f2f73b5590c89003。
同次 ZIP 的 actual/retained/R0077.bin 为 47eca0046efb4afbff876c65172f06ae5cb4d695，
1,032,679 B，SHA256 773fc69f87025eac5410c3fd9e9fdc2ab7ab97c20a7b2260cf1fdddf98ba983a。
本审只读这些已保存原字。

- compose_attempts=1，compose_returned=false，第一错误为 UNDECLARED_NEW_OR_REMOVED_MODULE。
- Work 已支出/尝试 20,470,936，limit=100,000,000；不得重置、退还或记为零。
- producer phase=PREPARE_MODELS，owner_state=NOT_CREATED；外层实际 owner 对象已创建。
- 四条 model_load 均 returned=true，每条预充 2,000,000，共 8,000,000。
- 两次完整参数观察计 5,788,928；decoder-bias edit returned=true，预充 65,536。
- model_attempts/model_returns=0 是原 forward 计数，不表示加载、构造、参数观察或编辑没有发生。
- Registry 构造已返回；随后 controller 的 create_run/register/initialize/readout 尚未进入。
- producer 原件 9 件、1,524,800 B，source_passes 只有初始一遍。
- 唯一 loaded_names 记录有 1,196 个名称，是 object_id=109 的初始 snapshot。
- 第三条 source_manifest 预充 65,536 后未返回，正是 middle_sources 的 check。

原空目标值、货币费和物理联合律字段仍为空。
该失败不是“无副作用”“无模型成本”或“NDU 收益为零”的证据。

## 2. 原件能否恢复差集

不能从已完整读回的 projection 恢复精确 current−previous 或 previous−current。
continuity.py 把 current 留在局部变量，原 need 拒绝前未写入 trace。
初始集合经 _source_snapshot 保存；中间 seal 未发生，不能把初始集合改称故障时集合。

实际 exporter 70842c7b9b5ba42ff862d0890a6676bedd414ca2 的异常仅用 format_exception，
TracebackType 明确转为 traceback_without_locals。
views e081a69e6957f455247107ca1526a6f921bc3ba9 只表示原图、数值和原件，
没有 sys.modules、frame locals 或第二份模块目录的采集路径。
bank_once ee0f1c4b09e0b6c9ba7d7520c85db11051405551 也没有捕获 sys.modules。
R0077 已确认只有一份 loaded_names；所见原异常/observation 只保留栈和错误。
后续补丁不能被描述为对旧进程故障局部变量的恢复。

## 3. 来源与候选路径

原 guard 同时要求 previous⊆current，且 allow_new=True 的新增名称只限于：
natural_text_frozen_hcsn、natural_text_frozen_hcsn.config、natural_text_frozen_hcsn.model。
它拒绝旧模块移除和其他新增；原错误没有区分二者。

sources 57d16cda6e7c165ff2e2a6b91a82bfb0eac0863a 先完成初始集合和源读取。
controller d87239277aa46dec4170e4f24f0285b8530bcf89 随后构造 Registry，再做 middle_sources。
registry c4c8706e7a1c1c2894a46cb902c8289eefde8e7f 的间隔含：
PrivateInputs 的 Tensor 构造/字身份、真实三模块载入、四次模型构造及 weights_only torch.load，
Tensor→NumPy 参数观察、CPU F32 bias 编辑和原模块/参数 witness。
text_models.hcsn_types 的显式项目模块插入恰为原允许的三个名称。

Torch RNG/nn 构造、torch.load、Tensor→NumPy 是需核原安装源码的延迟导入候选。
初始集合没有 torch.utils.serialization、其 config 或 torch._dynamo；
“初始不存在”不证明后来已经加载。不能把任一名称写成本次已确认原因。
numpy._core._dtype_ctypes、_codecs、encodings.utf_8 初始已存在，
这也不能排除相同调用路径的其他变化。
本包不新增 torch.* 白名单，不以预加载整包绕过 guard。

## 4. 两文件增量与原首错

只新增 candidate 下 continuity.py、sources.py 的完整文本；before 保留原16份 own 源。
两个 unified patch 可重建新文本。OWN_FILES、NEW_MODULES、原 predicate、
后续文件/对象/符号检查、owner、模型、费用和配额保持。

middle_sources 唯一调用增加 meter=m。
assert_continuity 仍先取得同一次 current 和原 previous 冻结集合。
原 need 的表达式和错误码不变；它拒绝后，在原异常离开这个 frame 前留证。
差集严格从判定前这两个冻结对象计算，不重读 sys.modules 补造“当时差集”。
这样先保留原 ValueError，再收费做诊断，避免诊断失败抢占原首错。

原 predicate 接受时无新增诊断计费、stat 或原件。
只有原 ValueError 且 args 恰为原错误码进入诊断。
其他 source/符号/线程/名称门不改；本版只将 middle_sources 接到该可选参数。

## 5. 有限诊断与未知

trace.module_continuity_diagnostic 保存 document、retention_attempted/returned、
调用前 Work units 和诊断失败对象。
document 保存前后/added/removed 数量、allow_new、逐项名称和完整性。
allowed_added 只陈述原规则，不能修改原拒绝。

差异≤64时保存全部差异名称；超过64只保留精确计数，
status=difference_row_cap_exceeded、names_complete=false。不存在据不完整记录放行的分支。
added metadata 从精确 ModuleType 的 __dict__ 读取 __file__；
只对有界绝对路径做 nofollow stat，不导入、不执行、不读源码内容、不解析 loader。
记录 path/五项 stat 版本，明确不是哈希认证；无 file、非标准值、非绝对路径、stat 失败各有状态。
metadata 晚于名字集合判定采样，不是抵抗恶意同 UID 写者的原子快照。

removed 的旧 path/version 只取原 snapshot.files 中已保存的 pinned 源。
未记录的环境模块标 prior_path_and_version_not_recorded；
不从当前磁盘、推测目录或名字拼接重建“旧版本”。
模块路径属于私有诊断原件，不授予新能力或源码信任。

## 6. Work、容量与失败

同一 Meter/Work 上的失败增量：inspection65,536，encode4,194,304，
原 record hash按实际字节且≤4,194,304，总≤8,454,144，最多三个既有 stage。
每行原 work.check；100M/300秒、MAX_STEPS1024、producer64件/16MiB不变。
预算/截止/留存失败保原 primary/traceback 与 secondary/partial，不退款、不建新时钟。

原前后集合各≤8192、名称≤512字符；只有总差异≤64才构造完整行。
path≤4096字符，版本5整数各≤128bit，其余字符串为固定状态。
每行保守≤60,000 ASCII编码字节，头部≤65,536，
64×60,000+65,536=3,905,536 < 4,194,304硬门。
不能从8192名称门推出任意差集都能装进16MiB。
这是逻辑收费和有限形状界，不是CPU指令、内存RSS或墙钟完成保证。

最多追加一个producer原件，原正常29件对应最多30件。
原16MiB仍可拒绝；pending_document/pending_encoded/pending_original保留已生成前缀。
m.encode完整返回才置retention_returned=true；已追加后末检查失败不伪装成功。
外层原exporter和运输门仍适用；本包不声称数据收取必成功。

## 7. 身份与后续门

原Bank own generation=767d0cd8a8e142b0b2ed513adb32d1bd5415d3905e50ee4fd858df57446a9012；
原composition source generation=8515d6fa8e619aa6311119b6ea452d37d46e9faaaae9ff69cbd8094b8cbc5054。
两者不同。新Bank own generation见 SOURCE_GENERATION_V1.json。
16源从100,800变为106,200 B，仍≤原OWN_TOTAL_CAP131,072。
原两遍source纸面帽仍覆盖该长度变化，实际字节仍按原read_file收费。
完整wrapper generation、新request、运输和实际准入均未在本包生成。
旧425源、唯一失败、费用和原owner文件不迁移为“未发生”的新历史。

这是诊断增量，不是Bank成功修复。
具体根因有证据后，才可另审来源固定、有限枚举、明确计费的preload/闭包；
不得将诊断名称直接加入白名单。

## 8. 待核有限义务（未执行）

1. unchanged/原三项允许新增：原返回，新增诊断调用0。
2. 一项未声明新增：同一原ValueError重抛，完整名称/nofollow metadata。
3. pinned与未pin移除：分别旧版本与明确unknown。
4. 65项差异：精确计数、不完整、原拒绝保持。
5. stat/Work/encode/record/末检查失败：原首错、secondary及pending前缀。
6. 独立文件/符号失败不误归模块差集；不产生模型/owner/provider调用。
以上不是已跑测试，也不授权新的Bank科学尝试。
