# V2 数据、编码与开放顺序

## 已知实际来源，尚未声称就绪

旧 bank manifest 是 c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc；旧 16 个 participant 全部排除。已完整读取的官方 metadata 为 700 个 video_info 行、700 个 split 行、3375 个 publisher MD5 行，其中700个唯一MP4。只读 metadata 交叉表得到 180 个训练/validation 视频、18 个未在旧 bank 中使用的 participant。尚未调用新 selection 函数，尚未选择实际16行，也未读取新 annotation/media/target。

原官方表没有 frame_count。V1 假设精确 frame_count 的随机四原帧规则不能直接从 duration×fps 得到。V2 改为：先冻结 participant/video，再在 private-prep 中选择预定的最早合法 annotation action 和中心一秒窗口。按 timestamp、narration_id 排序；合法条件为动作至少1.2秒、UTF-8 narration为1..63字节且无CR/LF/NUL、窗口内外时间边界满足固定0.1秒余量。找不到则整个任务失败，不替换该视频或 participant。

目标构造沿原 epic_media_windows 的实际 PTS 及有覆盖证明的帧选择、原 RGB center-nearest 网格、真实音频线性重采样、PNG/PCM/AVI 序列化和固定破损规则。V1 的 center-square 提议与本版原模块的逐轴 center-nearest 不混同。音频线性插值不自称带限重采样；narration 标签也不自称已人工证实每个视频窗口语义。

## 实际分阶段入口

run_fresh_phase.py 每个进程只允许一个 role，不能自动继续下一阶段：
registry → head → get → prepare → encode → generate_score。

root 必须在每次调用前核上一阶段真实 normal-h exit0、两流完整、完整归档/前缀 manifest，然后把实际输出 payload SHA 与源/config/真实提交写入 root authorization。代码核这些字段的明确绑定，但不伪称它们是独立签名或操作系统隔离证明。root 仍是外层真实终态的权威观察者。

registry 仅消费五份固定原 metadata，选择种子固定为 b771424066aaf088314793cdd15471ae9925292f0612f66767ff68e8c91149f2，按 SHA rank 排序并取前16个不同 participant。因每组视频数不同，不声称 participant 均匀抽样。registry 输出后先封存，才允许任何新的 HEAD/body/annotation。

head 对16个固定官方URL做每源一次 HEAD；必须200、原URL、不跟随redirect、明确Content-Length、无Range/压缩传输。每文件512MiB、总8GiB是预先工程门，未知视频超门即失败；不会看到文件大小后改选。get 使用同一计划每源一次完整GET，完整 prefix 先落盘，再检查长度、publisher MD5、SHA与磁盘读回；无Range、无重试。完整 SHA 原先未知，实际成功后才成为下游原件身份。MD5只是发布者兼容校验，同时保留新完整 SHA256，不声称MD5提供对抗性密码安全。

prepare 是唯一可在编码前读取 annotation 和目标媒体内容的角色。两份完整 annotation 原 SHA 均固定。它保存完整 extraction 返回和全部目标/观察原字；public OBSERVED_MANIFEST只列破损输入路径及目标承诺，不含目标路径或标签。私有完整归档由root准入。后续 encoder仅接public根与其manifest，不扫描 private/ 或整个准备档案。这个隔离是受审程序的数据流与角色合同，不是对恶意同用户进程的权限证明。

## 全返回编码合同

固定模型 google/embeddinggemma-2，revision f9972ac22e696a105c482202646979e33e4b5a1e。15个完整资产逐字核验；model.safetensors为1,488,915,288B，SHA197a32965d4b1105faf060417baa899e193fb73cd401f42ec9295234d5553d79。不能重建/替代权重或因为路径未知偷偷重新下载。

旧模型API报告744371512个safetensors元素；原真实CPU run报告744371488个PyTorch参数，两者差24。源码准入明确使用实际参数计数744371488，不猜测这24的原因。旧run完整result SHA bc52939f7ee6257b274f58c6ac0300210ba2883e06c85ce6b6a440b7c610b7c3；64 forwards、CPU467.640044秒、whole wall501.2745171秒、峰值RSS4,990,132,224B。旧run只保存部分processor信息及pooling词，明确未保存完整hidden/processor张量；不能把它当作新完整返回保全验证。

新 Encoder 保留原 processor_arguments 与原 model(**inputs) 调用。每次 processor返回、完整模型返回、mask/pooled/unit返回，都先按命名字段保存所有 dense tensor 原字节、dtype、shape、stride、byteorder、设备和SHA，然后才做有限性/形状/大小断言。ModelOutput若为dataclass，连None字段也保存；Mapping完整键值保存。无需pickle、无动态对象复活。对象别名不用于跳过张量读字；Store只按完整内容SHA复用不可变字节。

每个接受的processor返回张量最多16MiB，完整模型返回最多4MiB，pooling64KiB；先保存后判门。这是成功返回布局与存储工作范围，不是任意未知返回的预先内存保证。稠密以外、循环或不支持的对象会明确失败；强杀、磁盘失败或不支持对象只保留已经获得的物理prefix，不假称完整返回已保存。

固定16×4=64 forwards，processor/model/pooling各64；vision32、audio16、language64。F32 raw+unit两向量6144B逐返回先保存。下游仅把实际unit F32词精确转为F64，不重新encoder、不用旧16个embedding冒充新样本。

## 当前确切环境缺口

已核旧 runtime lock要求Python3.12.3及完整版本集合，transformers commit c4c4605f961877852b89b97478536bb3a26b6fd1，并包含10个实际transformers源文件身份。新环境必须明确绑定真实可执行文件与同源资产；不能从旧包版本推断新主机ABI逐字相同。

历史路径 /home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6：
- 首次h search是native_worker_setup_error，0覆盖，不当成权限拒绝。
- root授权的一次正常h只读metadata清点 job1a2b275c949-d253-2f8c1 实际exit0，但该根返回FileNotFoundError(errno2)，0条目、0内容读取。
- 旧bank result、provenance与原encoder源不含当时实际 --model-dir。
- 已读 consumer local_resource_runner.py 是自然-memory后续CLI，不是foundation编码器调用；不含模型根。

所以实际模型目录及可用同源编码环境仍未定位；本包不会猜默认HF缓存、扩大扫描、读凭据或重新下载1.5GB权重。接口已接受显式 model_root，并完成完整资产/返回保全实施。root可从正常现有项目控制/明确授权资产位置补充路径；发现/部署须另记真实身份。

## 目标开放和实际计费

生成 role 恢复固定接受的完整text owner d891bc...，17个原F64块共825327词；不按code重建。export_original只把已认证实际capture的原数组输送为新NPY容器，明确NPY头是新transport，不宣称原档已有相同NPY文件。原C/B仍是历史事实；它们不替代新cohort的固定不修比较。

每行一次实际初态和完整四头作为离线anchor，三臂实际compose；合计16个root、64个完整head examples、48 bundles、192 hard payload。所有48份完整返回及GENERATION_BEFORE_ANY_TARGET_OPEN先完成，才首次读取新私有target manifest、逐目标解码并评分。无旧Bank fake Tree、无新eval选择、无训练/反向/拟合。

H兼容行只是已保存payoff的解析费用对照：actual ticks/actor/kernel/C0均0。保留19P阈值的同决策direct comparator，不能用P阈值的实际paid_router混同。新3臂报告F64经验CE点值与原精确质量，不称严格区间证书或人口总体保证。

## 许可与统计边界

固定旧candidate/规范文件记载Bristol55/100及annotation为CC BY-NC 4.0；同时保留目录中“Non-Commercial Government Licence”标签冲突未解决这一事实。本包只设计非商业研究、保留来源/署名/改动说明，不替用户扩大商业授权。模型API的Apache2.0标签也是源元数据事实；没有重新确认所有完整license原文。

旧研究曾为旧选择读取完整annotation CSV，因此这里不声称这些label字节从未被任何过程打开。新的含义是新规则先冻结、旧participant全排除、新媒体/特征/评价尚未消费。foundation预训练是否见过这些材料未知。全16个participant只做一次预注册描述性配对评价，不把失败后的同批调参称为样本外确认。
