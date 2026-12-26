# Observer v4 固定文件材料化合同

## 范围和已绑定来源

本包定义一次 create-only 文件准备请求，尚未执行。Root 已发布的 observer 源提交为 5197d81f35d2e8c68a3683b350eac77702c4a541，批准提交为 fba45f2ac5a80da4e36440425ca04988cb5877dc。CONFIG 与完整 REQUEST 均嵌入原字。

只创建17个原 observer 源文件（167729 B）、批准 AUTH（12526 B）和一个原 Root 审阅副本（5373 B），共19个数据文件185628 B；另创建一个材料化 receipt。不启动 observer，不安装依赖，不导入数值库或模型，不执行推理。

新 observer root：
/home/qian-qi/.cache/ndu-minilm-runtime-observation-282018167c22-v4

源进入 source_v1，AUTH 进入 transport_v1/AUTH.observe.json。run_v1 必须保持不存在。

## 唯一跨目录副本

固定目标：
/home/qian-qi/.cache/ndu-minilm-english-runtime-282018167c22-v2/transport_v4/ROOT_REVIEW.json

原文来自普通提交 acba85e37d2cb8586640201db761d0da34d57a50，blob a6c336bb7e9d84a2923b31664bdc7d2328755628，5373 B，SHA256 32b8dde8ae54f69548a88b6847ba027642ea694d3ab671b28df733aecf65cf6f。

原 observer 的 proof_inputs 要求部署证据位于 producer root；非 root_review 项还须直接位于 install_v4。这个副本位于 producer transport_v4，满足原合同；新 observer 自身 transport 不满足 producer-root 门。

Git 中发布不表示宿主副本存在。本脚本要求该路径不存在，以 O_EXCL/O_NOFOLLOW 创建；已经存在即失败，不覆盖、不当作新成功。producer root 和 transport_v4 必须已经存在且归有效 UID 所有，脚本不替它们创建目录。

原 AUTH.install.json 的14490 B全文首末 SHA和metadata必须相同，其SHA256为 aa66f5613daf946ee175302ce340dd35cb08dff8e2cca41350e965431b3af195。producer 顶层原项及 transport 原项 metadata 保持；仅 transport 目录自身因新文件引起的内容metadata变化被允许。原 install_v4 的24输出、OUTPUT_MANIFEST和已装venv/model均不打开写入。

## 写入前准入

stdin完整长度/SHA必须匹配argv。JSON拒绝重复键及非有限常量。17源完整pin、固定SOURCE_FREEZE、原AUTH模板、批准AUTH和原ROOT_REVIEW先全部核完。批准AUTH必须等于原模板只填已声明Root槽的对象：approved、deployment accepted、原八字段H、RESULT/MF/TREE/RESOLVED pins和固定root_review path/pin。其余字段逐结构相等，numeric_epoch_admitted仍false。

第一次目录创建与文件写入前，13个实际Python byte strings逐个调用builtin compile，mode=exec、dont_inherit=true、optimize=0；立即删除code对象，不exec、不import候选模块。本作者没有执行compile；这是未来一次材料化请求的有限操作。

observer root可以不存在，或含其他普通旧项；source_v1、transport_v1、run_v1和唯一receipt必须不存在。只创建六个固定子目录及必要的新root。普通新文件必须为当前owner、0600、nlink1，且fd/path identity一致。

## 首末与失败

19数据文件均O_EXCL写入、fsync、close后第一次全读；目录fsync后第二次全读，pin及first metadata同时严格相等。新增目录完整成员集合与metadata首末相等；旧顶层项首末相等。失败保留first_error、已建目录、已写前缀及cleanup；无删除、回滚或自动重放。

receipt有65536 B上限，并要求create-only、fsync和全文读回。写receipt后再次检查旧根及producer/transport身份，再关闭剩余fd。最终stdout summary和H共同决定成功，不能只用较早的receipt.complete=true；晚期receipt、inventory或close错使最终失败。过早失败可能没有receipt，必须保留stdout/H原件。

## 有限预算

H60秒、工作截止30秒、收尾截止50秒，256 MiB、CPU100。保留原stdin393216 B、累计requested read1048576 B、write524288 B、read/write各4096次、explicit opens128、metadata1024、directory entries512、fsync128、mkdir7、receipt65536 B。

实际CONFIG214375 B、AUTH12526 B下，完整块返回路径requested read上界680189 B、write上界251164 B。41次普通文件全文读取：38次数据首末、2次原AUTH、1次receipt；stdin另一次。若按CONFIG/AUTH等原caps极值计算，则965050 B/304174 B，仍在原帽。

完整块路径explicit opens74、tracked fd峰14（另可有一个词法scandir handle）、fsync30。旧producer/transport/observer顶层项最大64/63/61时，directory entries487、metadata789。详细算式见BUDGET。

short read可增加requested-byte/call占用并提前失败；大旧inventory可使receipt超帽而保留晚期失败。30/50秒在操作边界检查，不保证阻塞OS调用时长；H60为外部上限。首末metadata仅是有界观察，不证明全机无写者或独占访问。

## 父源和静态证据

主父da1e5c992acbed2970346632961607bb51f45b98对应实际成功提交0fc28448776cd150b603ef49889d3fadecf8d18e。18个IO/close/JSON辅助函数原字保留；三个嵌套目录辅助函数来自e94f937ad7c9a5a21fcb927fdf5670f84e4576fc，仅声明源码复用，不把该父未执行状态改成通过。

完整父差分8 hunks、+265/−88，纯JavaScript已正反逐字重构。STATIC_REVIEW记录17原件、AUTH、review、CONFIG/REQUEST内嵌字节和计数核对；所有交付最终全文回读。

这里的实际空槽仅指尚未执行的材料化。源码审查不等于observer数值epoch或原13科学资格已经通过。Root负责一次实际派发与原始回执核收。
