# 单份模型与隔离环境恢复：source-only v1

当前没有可证明完整可用的旧模型。desktop原目录只留7/15小文件，本轮已按原Git/SHA逐字验证；8缺件含1.49GB权重。原ASSET_INCOMPLETE与原成功64前向是不同阶段/主机状态，二者均保留。现有19个wheel只是目录身份，实际复用时仍按固定SHA完整读回。14个旧复用包的distribution/RECORD已缺失。

## 三个互不自动串接的正常角色

model：在desktop新独立目录创建唯一完整15资产。7原小文件只读复制；8缺失文件按固定公开revision正常GET一次，完整保存partial或最终字节、长度/SHA/Git blob、回读与来源，再准入。原目录、原失败和ROG均不放第二份大权重。若旧目录后来出现缺失资产，拒绝本计划，先核新身份，避免不知情复制完整模型。没有模型加载、credential读取、Range续传或自动重试。普通官方重定向限已观察的HTTPS域；签名query只由HTTP客户端使用，日志只存是否存在而不存query正文。

resolve：只读取官方固定版本元数据。24个wheel直接继承原锁；14个已缺复用包和pip24.0通过13个版本JSON、2个CPU index、2个HEAD取得候选wheel身份，共17个逻辑请求，重定向另列事件。限定CPython3.12/Linux x86_64的显式标签子集，不是完整依赖解析器。每个版本仍必须精确等于原39包集合，不能改成latest。返回原metadata、39条URL/长度/SHA和完整控制，等待根核真实exit0/完整归档后另冻结其结果。该阶段不下载wheel正文、安装或导入模型；网络404/无固定wheel/不支持标签即失败，不自动改版本。

environment：仅在根绑定resolve原件及权威成功后，完整校验先前source/manifest/result/process；读取19旧wheel或获取固定缺件，每件一次、总压缩上限2GiB、声明解压总上限4GiB。创建一个全新venv --copies --without-pip，固定已核desktop Python3.12.3二进制。用已核pip24 wheel引导正常--isolated --no-index --no-deps --require-hashes --only-binary安装；不改系统Python、旧venv、已有runtime或认证配置。完整原stdout/stderr与INSTALLATION报告先留，再验退出。最终只做包metadata、10个关键transformers源码字节、pip check及完整venv文件身份，不导入Torch/Transformer模型、不运行encoder。

实际旧锁吻合仅指39个声明版本、10关键源、CPU/F32接口后续门和实际解释器，不声称还原已丢失的历史完整文件系统。恢复安装所得新wheel/venv本身完整封存身份。模型构造/多模态接口资格仍由独立冻结的数据编码阶段承担。

## 主机、目标隔离与科学范围

只使用desktop的公开模型与依赖资产。原private-prep/annotation/targets保留ROG。未来encoder阶段只传public observed小包和明确owner source，64个完整输入/返回按新实际host/profile保存后回传。不能把恢复成功当科学通过。三实际臂必须共享同一实际编码器和decoder环境。若旧39包无法正常取得，新版兼容profile须另立源/清单、实际版本和10源合同，不能删除当前V2旧锁门。旁支工具版本复原和科学兼容性分别报告，不用“公平三臂”冒充历史IEEE同字。

## 时限和容量

PLAN_FIXED绑定model1800秒工作/1980秒normal operator、resolve180/270、environment1200/1380；CPU/AS/FSIZE均实际set/readback并限制1CPU。model依据原约524MB/303秒不完整前缀设更长有界获取窗，这仍不是完成保证。父I/O和调度由正常operator外层处理，内部deadline是准入/wait accounting，不宣称硬实时。

所有返回网络chunk在下次deadline/extent检查前写入原partial；完整成功文件fsync和全读回之后才rename。7小原件复制与raw metadata写入也write-all/fsync/全读回。模型总固定1525810627字节，单份目标2GiB上限；安装39wheel总2GiB、wheel声明展开4GiB、实际venv4GiB、控制archive256MiB。free门分别8/1/16GiB，没有预留独占磁盘，竞争或I/O失败仍保留失败prefix，不声称保证完成。控制归档不复制assets/wheelhouse/venv，完整实际大文件仍原地留存且有全量SHA清单；root必须同时核原大资产身份。finalization各阶段独立尝试，任何封口错误都不能正式通过；RESULT单独存在不代表成功。

## 实际入口和权限

restore_once.py --role {model|resolve|environment} --source ABS --source-manifest SHA --authorization ABS。
授权文件schema hepta.encoder-recovery.authorization.v1，必须包含实际source commit、source SHA、role、host=desktop、对应固定output和execution_authorized=true。environment还须绑定同源resolver完整四原件及normal_exit0_full_controls_verified=true。该布尔是根实际看过权威终态后的操作合同，不是由内层材料自动证明远端退出，也不构造新的鉴权机制。

包中的operator模板不是执行授权。当前0下载/安装/模型/科学。每个role固定独立key与新output，失败不改key重试，不恢复旧失败作业。
