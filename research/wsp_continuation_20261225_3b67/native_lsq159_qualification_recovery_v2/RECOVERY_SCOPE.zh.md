# LDL159 来源准备 v2：精确依赖复制，尚未执行

## 已保存的真实失败与诊断

原 source-only stage 的唯一 job 为 `1a2b03c769f-d253-2b6ba`，可信终态 failed、exit 1，stdout 完整且耐久，未超时。原 714 B `STAGE_RESULT.json` 的 SHA256 为 `8204ea529552736c9635a151322dad0e3d648de8bafeeff0e8c86cf1b2aeb289`。失败发生在完整依赖目录成员集合门：当前 120 文件，对照冻结的 121 文件少一项，没有多余项。51 个 payload 成员的复制尚未开始；Hepta import、案例生成、oracle、compile、Core、native 和模型均为 0。

缺失项为 `rpds/rpds.cpython-314-x86_64-linux-gnu.so`，原身份 776,672 B / `f1da8f85c5da2e29b73b09cee9b4c900d7dda3d43b95d8b82e79097346050fa9`。有界只读诊断 job `1a2b03d4f5e-d253-2b6d7` 成功；其余 120 个保存身份均与原 inventory 一致。没有证据解释原私有目录为何缺失此文件，本文不猜测原因。

原 inventory 明示的系统来源 `/usr/lib/python3/dist-packages/rpds/rpds.cpython-314-x86_64-linux-gnu.so` 仍存在，且大小与 SHA256 精确相同、不是 symlink。只读 job `1a2b03e957d-d253-2b6f3` 成功，原回执 380 B / `723c4d1e512883d287335df1c569a1439474a79e7b72e11f4df85ad4e901f66b`。没有联网下载、安装包、换版本或 ABI。

## 准备的恢复行为

新远端根为 `<RESEARCH_ROOT>/native_lsq159_qualification_recovery_v2`，要求不存在，create-only。先核验原研究 311 Python 文件、204 support 文件、原证据、原 inventory 和失败记录，再将已绑定的 120 文件与系统精确原件复制成新任务私有的 121 文件闭包。全部文件独占创建，目录 0700、文件 0600。原依赖目录不写入；缺失项必须在复制前后仍然缺失。原失败 stage 和原协议不覆盖。

新协议仅更改目录、operation key 和显式恢复来源：`dependencies.root`、两条命令路径、`operation_root`、`resources.temporary_root`；新增恢复合同、21 份原始失败/诊断来源以及旧远端失败结果的 pin。原 49 份源逐字保持，包含科学 driver、HIA、符号案例及参考；原科学预算、算序、12 例菜单、121 个依赖身份、解释器合同、Core/native 预期字节身份均保持。

实际研究 Hepta 源仍使用已通过的隔离 budget-v2 安装，不复制或修改该安装。新依赖路径的实际 import/installation identity 尚未运行；完整资格必须再次通过原预期 worker/backend/catalog 和原 Core/native hash 硬门，不能将复制相同文件解释为已经实测通过。此次来源准备不运行 Hepta import，也不调用 QUALIFY。

## 两层执行权限

`CREATE_ONLY_RECOVERY_STAGE.py` 只准备来源，资源保持 1 CPU、H 512 MiB、nice 19、H 75 s、CPU 30/35 s、AS 1 GiB、alarm 60 s。其 `SOURCE_TRANSPORT_FREEZE.json` 与请求已冻结但未执行。任何失败保留原 job 与前缀，不修改文件或扩大预算后自动重试。

科学协议保持 `execution_authorized=false`。其独立请求仍需可信 source-stage 成功、完整原字结果绑定和主代理另行审批。科学资源与原正式协议相同：每例 100,000,000 Core 步，固定案例静态上界 90,911,072，H 2 GiB / 7,440 s；没有证明整项 wall 必然足够，也不允许失败后自动增加。此恢复没有任何新数值、案例、收益或模型质量结论。
