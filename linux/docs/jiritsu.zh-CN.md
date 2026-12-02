# Jiritsu 持续会话与慢速原始备份

**简体中文** | [English](jiritsu.md)

Jiritsu 是相机 Linux 内的临时执行后端，用于 2.03 的服务终端和原始备份。它临时上传加载程序，不安装开机自启。连接与清理规则见[会话操作规范](agent-workflow.zh-CN.md)，平台范围和备份耗时见[兼容性与验证](validation.zh-CN.md)。

| 系统 | 路线 | 实测范围 |
|---|---|---|
| 2.02 `30110_05.2025031501` | 原终端 / FileControl | 已有完整双遍备份，约 12 MiB/s |
| 2.03 `30110_06.2026060501` | Jiritsu | 持续 root shell；4 MiB 分块完整用户区+B0/B1 单遍，940.956 秒 / 1.989 MiB/s |
| 2.02 | 可选 Jiritsu | 此后端尚未完成该版本实机验证 |

本机 2.03 的旧终端命令通道失败，启用终端前后 FileControl 都返回 `0x80`、0 字节。这是该设备/会话的结果，不能扩大成所有 2.03 都删除了该协议。

## 建立唯一连接

启动脚本先写临时权限文件及 PID，完成后在同一 RAM 目录内改名为 ready；电脑对尚不存在或 UID 内容不完整的标记，在原有 15 秒等待窗口内继续查询。只有完整 UID 行的四个值全为零才接受；明确非 root、其他读取/USB 错误或超时仍停止，绝不重新上传载荷。成功、非 root 或超时时，将最后一次读到的原始内容私密保存为 `root-ready-last.txt`；后续 RuntimeError 中断查询时也保留此前读到的内容。此修复已有离线回归测试，新版本尚未实机验证。

在 `linux/` 完成环境准备后：

```sh
./scripts/run_terminal.sh --backend jiritsu --firmware 2.03 --owner-authorized-exec --idle-timeout 3600
.venv/bin/python -B host/zve10_terminal_client.py
```

等待 `state.json` 为 `ready`。默认仍限制为只读命令；经机主授权的写操作还需给服务端加 `--owner-authorized-write`。命令在同一个 shell 执行，保留工作目录及变量，但不是完整 PTY，单条输出限 64 KiB。不要用结构化命令中的 `exit/exec/kill/trap/return` 结束或替换子 shell；客户端输入 `exit` 会关闭服务。

建立后端需要**临时向相机服务工作区上传自有的 440 字节载荷及脚本**，所以不能把整个流程称为“相机端零写入”。载荷在 `helpers/jiritsu-shell/` 有汇编源码和构建脚本，构建哈希与实测二进制一致。命令、结果及数据块放在唯一的、已验证为 tmpfs 的 `/tmp_network` 内存目录；不会安装开机自启 root。

启动时先完成两次精确固件版本核对，再发送相机自带的 MOUNT 命令（编号 `2`，参数 `00 00`），然后才检查旧载荷文件和上传。由相机固件在需要时创建 `/tmp/jiritsu`，再挂载维修工作区。初始化失败立即停止并报告命令及状态码，不重试上传。正常清理删除上传的文件，保留挂载点目录；这个目录可能在断电后仍然存在。

旧版 toolkit 缺少这项初始化。已有 2.03 代码证据表明，SET_FILE2 返回 `0x10000004` 表示打开目标文件之前挂载工作区失败；缺少挂载点只是可能原因，不能据此诊断所有相机。若初始化也失败，应保留完整错误，不格式化工作区。这次启动流程修改已有离线回归测试，尚未在社区报告故障的相机上验证。

## 慢速原始备份

另一终端复用同一会话：

```sh
.venv/bin/python -B host/zve10_terminal_client.py --timeout 3600 --request-json '{"action":"raw-backup","passes":1}'
# 安装前建议：独立双遍读取，使用专用 RAM 缓冲。
.venv/bin/python -B host/zve10_terminal_client.py --timeout 7200 --request-json '{"action":"raw-backup","passes":2,"chunk_kib":4096}'
# 单遍选项：独立 8 MiB RAM 缓冲，4 MiB 分块。
.venv/bin/python -B host/zve10_terminal_client.py --timeout 3600 --request-json '{"action":"raw-backup","passes":1,"chunk_kib":4096}'
# 可选 passes=2，执行独立双遍完整读取；客户端 --timeout 建议 7200。
```

范围为 Linux 暴露的整个 `/dev/nflasha`（含间隙及尾部），以及 B0/B1 启动区，各按已核对的实际容量读取。原测试机用户区为 1,954,545,664 字节、启动区各 4 MiB，这是实测值，不是所有相机必须满足的容量。见[容量核对与诊断](emmc-layout.zh-CN.md)。不含 RPMB、OTP/eFuse 或隐藏区域，不提供镜像恢复。

root 默认每次读取 512 KiB 到内存；设置 `chunk_kib=4096` 时，先检查主机磁盘与相机内存，建立独立 8 MiB tmpfs，完成或取消后自动卸载并删除挂载点。分块通过同一个 Jiritsu 连接回传，逐块核对相机与主机 SHA-256，保存后再从电脑磁盘独立重读校验。结果位于私密会话目录的 `raw-backup-*`。只有精确长度和保存文件验证通过后，`.part` 才改为正式文件；不把部分数据标成完整。

4 MiB 分块使用专用缓冲，默认 512 KiB 使用共享缓冲；完整备份耗时见[测量说明](validation.zh-CN.md)。双遍读取时运行中的可写数据可能变化，保留两份镜像并审阅差异。

取消时不要强杀进程：

```sh
.venv/bin/python -B host/zve10_terminal_client.py --cancel-backup
```

取消在完整数据块之间处理，保留 `.part` 和未完成/已取消清单，连接继续用于清理。SIGINT/SIGTERM 也请求在边界停止。短读取消已实机验证：保留 8,912,896 字节和未完成清单，主机重读一致，取消后连接可继续。

## Windows 服务响应读取

Windows 默认使用 `host/zve10_senser.py`，按响应头声明的长度读取，核对序号与功能码，交换失败后停止使用该通道。macOS/Linux 保留原读取器。排查兼容性时可用 `ZVE10_SENSER_FRAMING=stock` 或 `length` 强制选择；一般使用无需设置。

## Loader 工作区检查与重置

会话在删除 `run.sh/libJit.so/out.txt` 之前中断（进程被杀、USB 掉线、先断电）时，由于 `/tmp` 由 eMMC 承载，这三个文件会留在相机里，之后每次启动都报 `Existing loader workspace: inspect it before starting; no overwrite`。这是有意的防覆盖保护，不要手动删除或覆盖这些文件。

`host/zve10_loader_workspace.py` 只处理这三个固定路径：

```sh
# 只读：MOUNT 后逐个读取，输出是否存在、字节数和 SHA-256
.venv/bin/python -B host/zve10_loader_workspace.py inspect --firmware 2.03

# 显式清理：先取电池约 30 秒，再带确认开关运行
.venv/bin/python -B host/zve10_loader_workspace.py reset --firmware 2.03 --confirm-cold-boot
```

Windows 将 `.venv/bin/python` 换成 `.venv\Scripts\python.exe`。

`reset` 的步骤：核对固件两次 → MOUNT → 若 `libJit.so` 已存在则比对其 SHA-256，不匹配立即中止 → 把清理脚本写入 `run.sh` 并回读 → 重写内置 `libJit.so` 触发 loader（跳过回读）→ 轮询三个路径直到都不存在。清理脚本在 `rm -f` 后会保持 RAM 子进程驻留，避免紧接着的 `GET_FILE` 回读触发 USB 超时；确认 `reset-ok` 后请关机、拔 USB 并短暂取下电池以结束该空闲内存进程，再开始新会话。超时会列出仍存在的路径并以非零退出；失败不重试，文件状态与执行前相同。

> **验证范围**：覆盖写 `libJit.so` 触发清理三个文件已在 ZV-E10 2.02（作者实机）与 2.03（社区实机反馈，确认清空并成功建立后续会话）上验证通过；新版保活回读（`d046360`）的零超时 `reset-ok` 路径仍待实机确认。若 `reset` 返回 `reset-unconfirmed`，保留现场并在重新插拔 USB 后跑只读 `inspect`，不要反复运行 `reset`。

## 结束和断电

客户端输入 `exit` 或提交 `close`。先删除并确认 `run.sh/libJit.so/out.txt` 不存在，再退出服务；等待 `state=closed`、`service_returned=true`、`loader_files_removed=true`。随后关机、拔 USB、取电池约 30 秒，结束剩余的内存进程。

实测先结束子 shell 再访问服务会导致 GET_FILE 超时；“先清理文件、关闭服务、再断电”的顺序成功。内部原因未确定，不能宣传任意子进程退出均可靠。发生超时可能留下临时文件，应保留状态并核查，不盲目覆盖旧载荷。
