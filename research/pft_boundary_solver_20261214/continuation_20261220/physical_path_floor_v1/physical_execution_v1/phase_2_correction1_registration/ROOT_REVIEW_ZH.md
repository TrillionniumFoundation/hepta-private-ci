# 解释器纠正启动：根代理复核

原阶段2协调器作业 1a296cf78f1-d253-2375 在导入 threadpoolctl 时因使用 /usr/bin/python3 而失败；原始 stderr、argv 和缺失科学输出的证据已保存在 dd6deb37a1ff42b89cfd18ae6250db2b7d96dd1d。该次是一次失败的操作启动，未进入科学协调器。四个 owner 作业已经成功，不重启。

根代理已逐段读取 launch_phase2_correction1.py，并核对纠正注册和启动参数。新包装器固定绝对虚拟环境解释器，核对 sys.executable / sys.prefix、5个包版本、27项既有文件 SHA256、8个未生成的科学/后续输出、CPU/内存/nice和线程环境；独立 O_EXCL 日志和启动标记保留原失败原件。科学源、输入、选项和门限未变。

本提交先保存登记。允许按登记的 stable id 仅启动一次纠正后的阶段2协调器。实际计数必须保留 operator_launch_failures=1、corrected_launches=1、phase2_total_operator_launches=2、scientific_coordinator_executions_before_correction=0。仅当原协议阶段2成功时，才能继续尚未执行的阶段3 owner 和协调器。此复核不代表纠正作业已经执行或成功。
