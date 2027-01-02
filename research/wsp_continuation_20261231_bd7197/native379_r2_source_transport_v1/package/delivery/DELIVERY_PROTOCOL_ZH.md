# R2 运输与 Root 单次入口

源树为737f0360e7e8015210ec6e7d5e54a9c22af0de2b；43件579163字节，SOURCE_FREEZE为11495字节/62693f9b6806a74d7a4873a3449d768da4bf5f9cb6e94d04160310cd9d73b4c6。43件已从Git逐字读回。source_package保留所有源；delivery只提供运输/控制，不改变冻结源。

## 一、纯字节预置与 source stage

Root 将 SOURCE_TRANSPORT.json.zlib.b64.txt 解码得到103331字节压缩文件，SHA为ac38ea9235ee28f2b93076f631f57edef7664461ec3f87160d7ff432bb4c46a7。只在新同级叶 /home/qian-qi/HeptaRuntimeTasks/wsp-original379-u2432-bd719729-v2.SOURCE_TRANSPORT.json.zlib 不存在时写入，完成后核SHA/字节/版本。不要写旧v1根。

随后使用 SOURCE_STAGE_REQUEST.root_only.json；argv约10KB，不把大源JSON塞入argv或stdin。stager的固定输入路径、压缩/展开SHA/长度、43件原字集合、source tree和freeze全部硬绑。展开最多635543字节，只接纳单zlib frame、恰好635542字节与原SHA；不接尾随帧或未消费输入。所有43成员及7 Python AST在创建新根之前核完；不运行这些模块、不运行Node。

新根必须原先不存在；目录与叶使用目录FD及O_NOFOLLOW，叶O_EXCL/0600。每个源完整写入、文件fsync、原字回读；最后全部源再次SHA核、目录fsync、receipt保存。父/子目录FD在退出时关闭。仅有source intent/result两个额外回执，不创建任何generated_once、private_inputs、SDK store或admission。全部源与回执预记字节上限1MiB。

Stage另列原有资源范围：CPU10/12、AS与cgroup256MiB、单CPU/nice15；工作检查24秒、SIGALRM25秒直接os._exit124、H30秒。同步IO可在工作检查之间阻塞，H终态是总界。旧v1生成20秒限额没有因stage改变。stage的计时是result写入之前前缀，不能称完整端到端时间。

## 二、生成门

GENERATION_ADMISSION.false.json 已填真实源freeze与已观察Node字节身份，generation仍false；review描述符仍未填。Root必须先核新的独立审查，再以create-only写新root下 INDEPENDENT_SOURCE_REVIEW.json 和 GENERATION_ADMISSION.json。generation可以由Root显式置true，science必须false；不能复制旧v1实际admission。

GENERATION_REQUEST.template.json包含原字Python launcher，只有actual admission字节数与SHA待填。脚本same-PID exec Node，整个Python→exec→Node仍H20秒/CPU15,16/256MiB/1CPU。Python启动前源绑定、Node运行前后绑定各有真实工作成本。不得单独直接运行Node跳过launcher。

本包没有默认60秒备用，不自动补跑。若stage或generation返回unknown/失败，保留原身份所有已存原件并交Root独立判断。成功必须同时有完整来源前后验、固定Core字节、结果文件和外部exit0/full/durable/terminalconfirmed。字节生成成功也不代表HIA parse/VM/native或生产接纳。

## 三、本次制作记录

实际仅stdlib字节哈希/ZIP/zlib/CRC和两个新Python源各一次AST；Node/author/Core生成/SDK/VM/native/模型/H派发/ref修改全0。第一次本地apply_patch因空__init__.py的补丁编码拒绝，未派发目标；修正运输拼接后完整源落盘。该局部源安装元数据保留在BYTE_PREPARATION。

SOURCE_PACKAGE.zip为125084字节/SHA8e613be4cb6889449f082ef10546d454b5a6751c2afa1896ca958f039fedd895，43成员均S_IFREG|0600、CRC及全SHA核过。完整源和运输在Library另行保全；Git的base64文件是这103331原压缩字节的可恢复文本，并非新源生成结果。
