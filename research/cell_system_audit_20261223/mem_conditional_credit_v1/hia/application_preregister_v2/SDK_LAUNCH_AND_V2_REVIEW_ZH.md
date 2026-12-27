# Direct-quarter application V2：实际启动证据与最小修订

本件为静态修订，不是新的运行许可。当前新增 render/compiler/native/Reader/model/data/训练均为 0。原 V1 失败已由 root 发布到 research d4eaa069b390483d355e4af09309b1c640ec1d85；原23科学源、实际ELF和固定33+6名册不变。

## 1. 实际 SDK 路径

本次 V1 原 collect stdout（原 h 1a2a719fb6a-d253-19c8e，23069 B，SHA31c4325af556b62e60738f3c17c81c1c6bda08136158d0b9030c1add9c0393b3）声明 CPU600 protocol，schema=hepta-colab-private-inputs-cpu600-v1，protocol_sha256=1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9；不是 owned-encoder protocol。

已完整读取 installed /home/qian-qi/.hepta-colab-releases/private-owned-encoder-v1/remote_runner.py：42920 B，SHA80b94654b31fb659a1468f4ffa634ce31f99f13308275684da6c0ed74fa37171。对应发布映射是当前 scientific job release；新目录 sdk-source/remote_runner.original.py 保存完整读取字节。

原文件最后的分支只有 owned-encoder schema 才走 _hepta_owned_main；CPU600走 _hepta_main。其325–339行在私有输入分支调用 child_bootstrap，然后真正启动：

    subprocess.Popen([sys.executable, "-u", "-c", bootstrap, str(script)],
                     cwd=work, stdout=stdout, stderr=stderr, start_new_session=True)

因此此路径没有 -I/-S/-B。773行另一个 owned-encoder 分支的 -I 不能用于本次论证。本地 dispatcher 的 -I 也不能替代远端子进程参数。

完整 CPU600 colab_private_cpu600.py 16064 B、SHA1c300b275fdf0d75d5e25fb012caa829a3979dddd90ba6cee50cc8f4fc5f94c9，同样保存原文。其 child_bootstrap 先 import os/resource/runpy/sys/json，降低而不提高 rlimit，设置 affinity/nice/thread/offline键，写资源回执，再设置 HEPTA_PRIVATE_INPUT_ROOT/ATTESTATION，sys.argv=[sys.argv[1]]，最后 runpy.run_path(sys.argv[0],run_name="__main__")；没有清 PYTHONPATH，也没有主动给 sys.path 插入任务目录。runpy 运行的对象是绝对普通 code.py，不是目录/zip。

这是 installed source 与原 V1 协议/实际失败原件的交叉核对，不追写 V1 未记录的 sys.flags。V2必须另观察真实flags。未读取账户认证文件或修改任何SDK/config。

## 2. 官方 Python 3.13 依据

- https://docs.python.org/3.13/using/cmdline.html#cmdoption-I ：-I包括-E/-P/-s；忽略PYTHON环境对启动路径等的影响，不自动清除os.environ。
- 同页 -E：忽略PYTHON*环境配置；-s：不加入user site；-S：不执行site导入及其路径处理；-B：只禁止写pyc，不能据此声称不会读旧缓存。
- https://docs.python.org/3.13/library/runpy.html#runpy.run_path ：普通脚本直接执行；目录/zip可改变sys.path；runpy不是沙箱。

V2明确要求-I/-S/-B及safe_path、optimize=0，并用-X pycache_prefix=/dev/null防读任务侧已有pyc；科学child继续使用原全新私有cache prefix。固定系统解释器/标准库与SDK bootstrap是受信任平台，不能把新隔离解释为撤销此前bootstrap的任何副作用。

## 3. V2 精确行为

1. 新 wrapper 在自己的任何非内建模块导入前只用 sys、posix、time，并核后二者 origin=built-in。记录第一时钟/CPU、原flags、PID/PGID、原override键、PYTHONPATH是否存在及byte长度；值不公开。原BEGIN文本同时写stderr，并create-only+fsync文件/目录。
2. 所有其它LD_/DYLD_/Rust/Cargo覆盖键和原禁止Python键先拒绝；原env全字节原样传一次 same-PID execve。argv固定同一sys.executable、-I -S -B -u -X pycache_prefix=/dev/null、同一绝对wrapper及唯一内部carrier。没有新进程组，没有重启预算，没有SDK修订。
3. 第二入口必须实际flags=(isolated1,ignore_environment1,no_user_site1,no_site1,dont_write_bytecode1,optimize0,safe_path1)，必须同PID/PGID和原起点。不能再exec。全部标准库import只在这次验证后发生。
4. 原300s wrapper deadline及CPU观察使用exec前起点；内层120/30/30、150s命令墙钟、CPU600/FSIZE4MiB/AS16GiB/栈8MiB/单核/nice15不变。before-BEGIN和最终receipt写出仍各有明确provider终态边界。
5. 在原root scope GO/23源/ELF/协议全校验后，复制parent环境；仅不给固定qualification child传PYTHONPATH。父环境不改。落CHILD_ENVIRONMENT_HANDOFF.json，列parent/child键、唯一removed、added=[]、changed=[]、省略值os.fsencode长度/SHA、整个map摘要；不公开值。其余环境逐项相等。唯一subprocess.run显式env=该副本；前后核parent未变。
6. 这让原run_direct_qualification.py及其两个固定子进程保留原严格环境检查。科学源没有被monkeypatch、改函数或临时改字节。
7. 原BEGIN缺失/异常调用仍保留UNKNOWN规则；不改变33+6原件checker。主库/对象/实际frame/admission的原身份不变；没有新render/B3。新root scope必须显式允许一次exec和唯一child键省略。
8. INPUT_NAME及30成员包继续复用旧APPLICATION_INPUT_V1.tar.gz、48305 B/debe8ef0f30933b8d8f4afd2a911a1a192ab8989dbeed3ff0486b61c50ef590a。其content manifest原V1请求标签是已冻结来源，不改写。真正本轮授权为新的ROOT_APPLICATION_SCOPE_GO_V2.json/request-id=cell-fcf2-mem-direct-quarter-qualification-v2/新source及SDK manifest owning_task；原V1 GO不会通过新wrapper。

## 4. 失败和范围

若早于隔离main的exec或入口验证失败，不会进入qualification；原stderr保留第一BEGIN，工作目录也保留其fsync文件。固定SDK artifact发布可能因后续包未形成而不完整，不能把缺RESULT当成功；必须收原provider/h日志。这个限制没有被扩大为“任意断电可恢复”。

本件仅实现受审阅的环境交接。原V1仍为provider failed，qualification_parent_launch_attempted=false；新V2当前0次plan/execute。若以后33+6通过，只能证明固定direct-quarter算术/ABI/零写拒绝与留存一致性，不能证明任务学习收益、伴随owner冷恢复或完整MEM–LEARN闭环。
