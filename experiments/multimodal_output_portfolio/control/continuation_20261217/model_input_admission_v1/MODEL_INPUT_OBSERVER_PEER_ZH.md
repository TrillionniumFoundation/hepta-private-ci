# 固定模型输入观察器：独立静态审阅

结论：PASS_STATIC_WITH_PROVIDER_ADMISSION_STILL_FALSE。
本结论覆盖候选文件观察器及其声明边界，不是部署、挂载授权、权重读取实测或模型运行通过。

## 1. 精确范围

全文静读以下原件，未 AST/import/执行候选：
- verify_fixed_model_input.py：Git a418ce4065416eca769df8ea6f026ba05207c43b，229行、9602 B；
  SHA256 357904cdd49e4184c52c9d80a70ec5062de83bbc9558f4ce43d7d30c7ed89b21。
- 协议：Git292dc70774f8ef3bc067ff8c245306d54072c560，87行。
- ACCEPTANCE_CONTRACT.json：Git028b4c0c443ebfce37583c60948bc4c30577e1f8，98行；15项均为未来测试，actual_tests_run=0。
- 来源范围：Git171c6f56f5fbe688a2fc1327d0621e0d88313154，167行。
- 固定 model_api.original.json：Git666e56891299a6b1e8bda3674c1d46bca97e3237，
  6684 B，SHA256 b3b4a48986789f62fd96c7318e324c26409473c512776d7c19dc0624a2c5378b。

对固定 metadata 只做原字 SHA、JSON字段和整数清单核对；没有读取任何真实模型资产。
其 model=google/embeddinggemma-2、revision=f9972ac22e696a105c482202646979e33e4b5a1e、
public/non-gated/apache-2.0 均与观察器固定值一致。
15项唯一文件、2个必要子目录、总1525810627 B；其中3项LFS、12项普通Git对象。
来源文件记载的 upstream 读取范围属于作者记录，本次不冒领重新审完整router/provider或现场能力。

## 2. 字节与目录边界

metadata先核固定长度及SHA，后解释清单；修改或截断的metadata不能借JSON归一化成为同一原件。
LFS文件核真实内容SHA256，不把pointer的Git blob当内容哈希。
普通12项核 git blob header、原字节和SHA1，并额外记录实际SHA256；不先重序列化文件。
完整 expected 文件/目录集合与 inventory 相等，拒缺件、额外件、特殊类型与链接。
root路径及清单member规范检查、逐级fd-relative O_NOFOLLOW与最终regular-file检查相配；
不搜索home/cache，不推断不存在的provider root。
metadata路径经过PurePosixPath解释；本审不额外声称其原始CLI字符串每种等价拼写都被拒绝。

root、所访子目录、每个实际文件均检查 fstatvfs ST_RDONLY。
chmod0444在可写文件系统上不足以通过；不报告该只读位的实现会保守失败。
单目录和全树各32项上限、有限深度，1MiB流式读取；
预期长度后再读一字节，能拒增长/短读，文件读前后stamp包含dev/inode/size/mtime/ctime。
全部文件后重复inventory、根stamp和deadline检查；所有fd按控制流关闭。
哈希与stamp是此次观察，不独自证明整个推理期的不可变租约，也不排除privileged writable alias。

## 3. 时间、执行及接受字段

verify只在Linux接受，max_seconds必须是真int且在1至120内。
metadata、目录、文件、末尾检查都在同一开始时间建立的期限下；
检查点不能中断阻塞系统调用，协议已经要求真实外层deadline，未宣称这是独立硬实时监督器。
未设置新CPU/RSS/AS限额，不提升任何profile，不把32MiB FSIZE误称模型内存额度。
正常CLI只能选 declaration-only 或明确 model-root；声明输出使用独立schema且
declaration_is_actual_weight_read=false，不可当作完整资产已读取。

成功只建立 asset_bytes_verified/observed_read_only_filesystem；
provider_authorization_verified、lifetime_immutability_proven、model_input_admitted、
model_loaded、encoder_accepted全部仍false。调用者字段没有将它们打开的入口。
无网络、下载、模型导入、权重复制、mount/chmod/setrlimit或新任务调用。
失败输出不变成模型准入；OS强杀或异常发布失败仍由正常外层生命周期处理。

## 4. 当前未闭合范围

本包未实现上游public-model输入能力，也未改变Colab unsupported门。
合法provider授权、固定root/租约、版本与request绑定、输入准备预算、模型依赖和实际加载仍须独立实现/验收。
本次未新查现场账号、provider或Kaggle/Colab状态；协议中的现场状态不能由本peer更新为ready。
未运行15项计划、未测试Linux挂载差异、未读取1525810627 B权重，未运行encoder。
所以没有可用模型首跑命令或新部署能力由本peer产生；保留原所有false与prepared_not_executed。

本件仅新增静态审阅文本；没有H、Git ref/commit/tree操作、候选执行或模型数据读入。
