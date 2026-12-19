# EPIC16 首次完整GET实际失败：初步完整双日志与终态

原job1a28a4bf1b0-774e-603d现已权威failed/exit1、非外层timeout/cancel，24232 B stdout、0 B stderr完整durable。
业务共享840秒截止触发，wall840.3630788312294s、CPU17.409368s；源前后SHA相同。
16项分母完整保留：3件全长、publisher MD5和完整盘读SHA通过（P03_26/P26_30/P11_21），6项保留已写partial，7项未尝试。
其中P28_23/P32_07发生读取超时，其余未完成项记共享deadline；不能把所有失败归因于同一未经证明的网络原因。
partial的前缀stream hash不是已全盘身份，不能直接称完整视频。后续如显式使用前缀，必须先重新完整盘读核对原固定前缀身份，再在新来源链中完成整文件publisher MD5/SHA。
本次download_verified_all/media_admitted/encoder_executed均false，不能进入P/E或换少量成功样本作原16组实验。
本文仅根读完整stdout/status；两页原process_read和全部小证据正在收回，原件未齐不称接收全部完成。
新分段传输候选将保持原16视频和目标，先冻结所有缺口计划，按有界批次单独准入；不重放旧GET或伪造旧success receipt。
