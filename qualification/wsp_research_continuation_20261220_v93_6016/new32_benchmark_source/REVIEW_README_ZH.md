# 新国家三臂基准：源冻结与 tokenizer-only 资格

**本包没有执行新模型、编辑器、DAG、训练或分词器资格。** 当前完成的是固定原端点恢复、完整已知曝光集合核对、数据与源码冻结。SOURCE_FREEZE.json 绑定八个科学 worker 模块、协议、端点及两个 CPU 资格驱动。tokenizer_admission/QUALIFICATION_REQUEST_AWAIT_ROOT_REVIEW.private.json 是待根审请求；完整三臂质量运行另需实际资格、绑定、正式 T4 plan 和执行审阅。

## 固定端点

| 顺序 | 支持字节 SHA256 | 全参数记录 canonical SHA256 |
| --- | --- | --- |
| parent | 28ee975e5e73e078b21a9737d9ecb1951b54c0c2b2f922ca574b775a0392fb28 | 391f1d1d5d2e6930719cf3bd8f7c24799837b15403a725b3560179a500475ca1 |
| E3 | 7f03680a8a0df0ee91f5879b36d06cbc2c784bf6905e9e29b3093ff0ffbd817c | fd74261363cf33328939137dcf93ea45cb6598c2ba4f8992b949f9459abaca09 |
| Adam C82 | bdbf522218027c44fd530402d82e234a68556d0a0b95575265930fabdb40a496 | 2dd1d4c23904d4d9774de080d003e39619ef99c3a60018baac6708c273d060f6 |

模型为 Qwen2.5-0.5B revision060db6499f32faf8b98477b0a26969ef7d8b9987。支持仍是 layer14/unit4234 的 gate/up 行和 down 列，各896字，总2688字/10752B。三个端点符合坐标变化≤1/4、L2≤2；C82实际L2约1.999511717、E3约1.231003724，同上限不等于同实际norm或同总发现成本。

C82由同一 immutable version 的49块恢复完整3,210,826B原ZIP，SHA604289be365bdf64373d878c4a9e5d5f54b09b652881080dc417ecd15c92e6ee。只打开固定 allowlist：EDIT_SLICES、TRAINING_STATE原字及4个参数身份文件；RESULT/生成/TEACHER/loss/PPL/日志未打开。candidate是固定源码 before/candidate/restored 三次保存的中段。首尾支持等于父原字，before/restored/final身份文件逐字相同。没有以失败v81代替C82或按C质量选版本。完整ZIP只存一个私有原件，训练状态未作数值诊断。

## 数据与提示

EXPOSURE_UNION160.json完整保留作者train16/dev30/test114的160个实体及M49映射。C82冻结train16/test114与原来源逐条相同；旧dev30全部排除。声明仅限已保留来源，不证明作者44轮未记录上下文或模型预训练未见。

原35项和未修订保守30项保持不变。显式条件修订34项：226 Ciudad de la Paz；296 South Tarawa，并接受同一官方页面的Tarawa Teinainano；585 Ngerulmud；798 Funafuti。520不进入未限定首都城市问题。Malabo/Bairiki/Melekeok/Fongafale不自动作新指称别名，旧cityID不伪装成新城市ID。

按三位M49升序取固定首32，798/882仅因排序未选。共有33个接受答案，不按质量或token长度补选。完整第三方原表/网页/PDF/别名和私有数据不在公共白名单；未宣称CC/公共领域许可。HTTP日期与client日期差异原样记录。

六格式逐字沿用外部标签读取前的静态稿：Input/Output、Q/A、箭头、word/answer，以及 Country/Capital city 与 Name the capital city of.../Answer 两个新格式；精确字符串见 benchmark_contract.py。D8 scoring.py原字复用。主终点预先固定为最后两格式 strict-firstline 正确数和，分母64/端点；六格式×三个规则及逐实体配对全报。两格式不是两个独立国家样本。

归一化维持原NFKD、组合符号、大小写/末尾标点规则；不增加内部标点或Saint/St修补。原生成和token保留，不能在输出后新增别名或改指令。新基准不回写B/D8原主指标。

## 分词器资格的具体界

拟在正常desktop CPU入口建立一个新私有venv，复用已固定官方元数据中的19个CPU wheel（含pip），不含Torch/CUDA/cuDNN或模型权重。仅按25个确切路径核旧完整缓存；匹配则只读复用，缺失对象才一次GET，旧partial不当完整对象。全部载荷只在远端专属目录，本地workspace不下载wheel或tokenizer。

上限25逻辑GET=19wheel+6固定tokenizer/config/license对象，53,781,293B，最多4对象并发；每对象重定向≤5、另计，不冒称线缆总字节。0重试、0对象替换、0全局安装或服务改动。

一次AutoTokenizer加载，462次API：192prompt、66独立答案、198边界、6batch32。每prompt≤64token；所有接受答案和边界后缀≤8；left-padding必须等于独立前缀字串并末位非padding。失败不删行/改别名/延长生成。子进程禁止导入Torch/TensorFlow/JAX/Flax/Accelerate，并离线加载。

外层timeout360s、CPUQuota100%、MemoryMax2GiB。父CPU90/91s、pip60/61s、pip-check10/11s、tokenizer45/46s是各进程界，不是总CPU90s。下载循环240s、整体工作330s是合作门，socket30s及正常外层超时另列。tokenizer墙钟60s/地址空间1GiB，新目录≤512MiB；parent CPU和waited-child CPU分列，不能重复累加内部pip。

放行必须同时具备正常控制成功、setup completed、tokenizer子进程exit0及完整admission，不能只看已写出的completed字段。未来GPU worker在首个目标前向前重复同一462-call view，逐对象核token/边界/padding；CPU资格不声称整个producer与GPU相同。

## 三臂科学预算和开放项

parent→E3→C82，各六格式32行和原24个WikiText窗；最后在capital_field再生父32行。最多224根前向、4936根序列行、80032输入槽、328320显式mask槽；PPL不传mask，mask槽不是FLOP。

608生成行分5片，每片≤128行/行≤16384B。八次全参数hash15,809,048,576B，额外支持外重构副本156,893,184B；模块前后hash各≤8GiB。30件工件，单件4MiB、worker24MiB、collect32MiB。云600s/worker585s/work530s/cleanup580s，SIGINT5s、SIGKILL2s固定。

原Torch2.14.1+cu130、CUDA13.0、NumPy2.4.6、T4、F32/SDPA/TF32关闭及五隔离包版本保持。每臂全参数/支持外核对后才前向；ordinary finally赋回原字，最终逐token/string和全参数恢复。没有kill/device-loss/live-service原子性主张。

source_diffs保留D8差异。GPU CONFIG/CLOUD须在真实admission之后唯一数据绑定，当前缺失输入不伪造成成功。固定端点评价不等于自主全网定位、同总发现费用或部署收益；随机支持/隐藏位置控制仍独立开放，没有混入224前向预算，也不重训E3/C82。

