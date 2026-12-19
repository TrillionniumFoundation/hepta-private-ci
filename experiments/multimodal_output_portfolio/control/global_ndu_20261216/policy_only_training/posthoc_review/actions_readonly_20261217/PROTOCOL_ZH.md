# 原 teacher ZIP：唯一只读 Actions 后验包装

状态：前瞻源码；未 AST/YAML parse/import/下载/H/运行。只取已有原件并执行冻结后验reader一次，不改原科学trial、accepted或3reader字节。

## 原件与源码

原repo TrillionniumFoundation/hepta-private-ci；run50148127313 attempt1；job154638181071；head75efa615069a17bffe373022acec822e7348e7e3。
artifact17166970556，name ndu-policy-only-teacher-50148127313-1；ZIP950629B，SHA2564364a898bd901874fcf77c94ce4043328ed8a84369b6cd4bfcc8ea497faf7059。

原posthoc_review/保持：verify_policy_round_artifact.py=9879f77dcbedb3422856765d330df47115811159，policy_artifact_io.py=7fb18ef98bdff95cc589e908c136f1c52496a390，policy_artifact_numeric.py=6d777e159841b9b33575dcd06ec3bb1a7b3db480，POSTHOC_REVIEW_PROTOCOL_ZH.md=0cc7f042cb7976e923fe5b3adf057329bef46863。
新actions_readonly_20261217/包含helper、原phase b6e6ffa8e1fad77d9f23b217582d38409198567e、此协议和RUN。workflow独立为.github/workflows/ndu-teacher-artifact-review.yml。RUN固定8源；helper当前29a0f8c3d413ed95ee66182d168551951f2df8f8，482行。
入口和phase同raw hash→compile；原reader按固定Git blob加载支持模块，不执行ZIP代码。完整source快照保留相对路径及隐藏workflow/RUN。

## API授权和原件保存

仅GITHUB_TOKEN actions:read/contents:read。固定GET artifact/run/job metadata，保存原JSON，核run/head/attempt/job/artifact/name/digest/bytes/未过期。原run须completed/push，job须completed；conclusion只记录。
API Authorization只发固定api.github.com路径，NoRedirect；仅artifact/zip接受302。随后全新无Authorization/cookie opener，只HTTPS、最多5个后续重定向。socket每次最多10秒，总deadline另外监管；无应用层重试。Token/signedURL不落盘，未知exception只记录type/http_status/errno。
ZIP先create-only写original.zip.part，精确SHA/bytes通过才rename original.zip；partial保留。本流程不依赖OpenAI短期转存地址，不重新生成/解包原artifact。

## 唯一执行与资源

Ubuntu24.04、CPython3.12.16、-I -B、optimize0，仅stdlib。parent和唯一worker各AS768MiB、CPU90/91、CORE0、nice15、实际affinity限制到当前allowed最小一个CPU并读回。AS是虚拟地址空间硬限，不是RSS/cgroup；成功另要求parent+reaped child CPU合计<=90秒（观测拒绝，非aggregate cgroup硬限）。
整体180秒从helper首计时点到最终stdout，含源准入/网络/reader/报告/inventory/receipt。预留5秒，worker+phase共享parent deadline减5。Linux3.12使用同机跨进程monotonic；不将此合同移植到Python3.9 Mac。
phase b6e6监管唯一worker，leader退出后仍核原group；失败仅共享2秒kill/reap。worker在同PID调用冻结main.main()一次，无inner孤立进程。CLI原样--zip/--zip-sha256/--zip-bytes/--run-id/--artifact-id/--output。
Actions step4分钟/job8分钟包括checkout/setup/upload，不延长180秒成功界。只允许本新push attempt1，无rerun/重试/改预算/新科学。正常启动成功也不是训练接受。

## 归档和报告日志

输出create-only RUNNER_TEMP/ndu-teacher-posthoc-20261217-v1。总保留16MiB；final inventory/receipt写入前payload<=12MiB，各finalJSON<=2MiB。源总额<=1MiB、worker日志各256KiB、原reader报告<=2MiB。没有Torch、pip安装、actor、RNG、训练或trajectory replay。
保存API三原件、原ZIP/partial、source/RUN、execution_identity、worker两日志/receipt、artifact_review、全文件inventory和parent receipt；失败always upload且include-hidden-files=true。inventory不自称新上传ZIP已独立取回核验。
完整artifact_review按24KiB原字节base64分块进CI日志：BEGIN含bytes/SHA/Git blob/chunk数，CHUNK含index/data，END重述SHA和数量。回收端只拼接解码/hash，不重跑reader；日志截断时不补造缺块。
成功需原新process/job exit0、parent passed、phase complete/group_absent、worker passed/reader_invocations1、ZIP与源码终验、frozen report review_complete/structural_checks_passed且accepted=false。原数值差仍仅diagnostic，不加未经证明的容差或升级科学接受。
缺receipt、资源失败、身份变化或结构失败都保留实际失败/partial。原ZIP保持不变；没有自动新运输身份。此门不安装just或修改snapshot格式；最终格式验证可另行进行，不构成重读原teacher的理由。
