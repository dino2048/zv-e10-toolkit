# Sony ZV-E10 服务接口与 BootROM 工具

**简体中文** | [English](README.md) | [Tiếng Việt](README.vi.md)

本仓库提供 Sony ZV-E10 的两组工具。

## 两种主要用途

1. **正常使用 / 全盘备份**  
   相机能启动 Linux 时，用 `linux/` 通过 USB 服务接口读取文件、整个 eMMC 和 BootROM，并做离线校验。

2. **救砖 / 分区恢复**  
   Linux 无法启动时，用 `fastboot/` 的 fastboot 工具读取或写回用户分区，从已有备份恢复。Pico 的 BootROM 串口注入只是进入 fastboot 的方式。

两条路线对部分数据提供不同的读取方式。

## 路线

| 路线 | 进入方式 | 主要能力 | 从这里开始 |
|---|---|---|---|
| `linux/`：Linux 系统内操作 | 相机启动 Linux 后，通过 USB 服务接口连接 | root 终端、文件提取、原始 eMMC 备份、BootROM 提取、离线校验 | [Linux 使用说明](linux/README.zh-CN.md) |
| `fastboot/`：Fastboot 工具（BootROM 注入启动） | Pico 串口注入 stage1，USB 加载 stage2 | fastboot 分区读取、raw/sparse 写入、备份/分区恢复、长会话 | [Fastboot 使用说明](fastboot/README.zh-CN.md) |

## 使用条件与操作

- 相机可启动并接受 USB 服务连接时，使用 [Linux 工具](linux/README.zh-CN.md)访问终端、读取文件或制作备份。
- 制作可供后续分区恢复的备份时，首次修改前读取一次完整 eMMC 镜像（用户区与 B0/B1）并执行[离线校验](linux/docs/verification.zh-CN.md)即可（同一台相机只需备份一次，后续升级无需重复备份；如需极致交叉核对也可指定两遍读取）。
- Linux 无法启动但 BootROM 注入和 fastboot 通信正常时，可按[分区恢复说明](fastboot/docs/recovery.zh-CN.md)从已有备份恢复受支持的用户分区。

## 内容布局

```text
linux/                      Linux 系统内操作
  host/                     电脑端：终端、提取、备份与离线校验
  scripts/                  环境安装和启动入口
  helpers/bootrom-reader/   相机端：Linux BootROM 读取助手
  docs/                     服务模式与各项操作说明
  examples/                 备份清单与分区表示例
  requirements.txt          Linux 路线 Python 依赖
fastboot/                    Fastboot 工具（BootROM 注入启动）
  stage1/                   第一级：USB 传输与内存访问
  stage2/                   第二级：eMMC / fastboot；含离线测试
  host/                     电脑端：加载、备份比较与恢复
  pico/                     Pico 固件、协议和注入工具
  tools/                    ABI 校验与 sparse 生成
  prebuilt/                 正式配套镜像与完整 SHA-256
  docs/                     接线、内存读取和分区恢复说明
  Makefile                  统一构建、检查、测试入口
  requirements.txt          fastboot 路线 Python 依赖
```

每条路线的命令从各自目录执行；Linux 环境、依赖仓库、备份和会话输出也以 `linux/` 为根。
正式镜像集中在 `fastboot/prebuilt/`，不包含本地构建中间文件。构建和测试见 [开发说明](CONTRIBUTING.md)。

## 当前范围

- USB 服务路线支持 macOS，以及 Windows 上的 ZV-E10 2.03。Windows 安装与备份见 [Linux 使用说明](linux/README.zh-CN.md)；平台与固件范围见[兼容性与验证](linux/docs/validation.zh-CN.md)。
- fastboot 提供分区读取、raw/sparse 写入、写后校验及恢复，可保持连接直到主动重启或断电。
- **其他 CXD90045 机型（社区实测）**：官方仅针对 Sony ZV-E10 维护和测试，但社区已在同款 **CXD90045** SoC 的 **ILCE-6100**（Multi 接口）上通过预编译的 `stage1.bin` 与 `stage2-flash.bin` 零修改完成整机救砖恢复（[#6](https://github.com/dino2048/zv-e10-toolkit/issues/6)）。跨机型属于社区实验性用法，需自行适配物理接口接线，并在写入前核对本机分区表与本机备份。
- 恢复脚本支持 16 个用户分区，不处理 boot0/boot1、分区表或硬件故障。
- Linux 路线读取的 BootROM 范围为 24 KiB；裸机 `peek` 允许的地址范围见[内存读取说明](fastboot/docs/exploration.zh-CN.md)。
- 本仓库不包含 Sony 固件、BootROM 镜像、服务密钥表或设备备份。研究历史与原始证据保留在发布仓库之外。

## 开发与自动化

构建与测试见[开发说明](CONTRIBUTING.md)。使用 AI Agent 操作相机时，先让它读取 [AGENTS.md](AGENTS.md) 和[会话操作规范](linux/docs/agent-workflow.zh-CN.md)。推荐按固定顺序推进：

1. **检查本机环境**：macOS 先确认已装 Xcode Command Line Tools（`xcode-select --install`，提供 `git`）和 `libusb`；Windows 确认已装 `libusb-win32` 驱动与 `.venv`。
2. **只读建连核对**：启动只读持久会话，确认 `state=ready`、机型与固件版本（2.02 / 2.03）。
3. **保留原始备份**：首次改动前先做双遍 eMMC 备份并完成离线哈希校验。
4. **授权写入与读回**：仅在机主明确授权后开启可写会话，写后逐项读回校验，失败即停写。
5. **安全收尾**：发送 `close` 确认会话退出，再拔 USB、抠电池冷启动验收。后续升级配套插件时，建议直接回到当初安装的同一 AI 对话窗口继续操作。

## 来源与致谢

- [ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE)（MIT）：USB 服务模式传输；Linux 安装脚本单独下载。
- [DavidBuchanan314/ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE)：BootROM 两级程序中部分 DWC3、USB、SDHCI、寄存器定义和 I/O 代码移植或改编自其 `payloads/fastboot` 实现。上游仓库目前未声明再发布许可证。
- [cokeenet/zve10-qemu](https://github.com/cokeenet/zve10-qemu)（MIT）：UART 启动协议、分区表及硬件参考。
- [YuuLuo/a7c2-service-preload](https://github.com/YuuLuo/a7c2-service-preload) 与 [leogenot/sony-a7iv-feature-research](https://github.com/leogenot/sony-a7iv-feature-research)（MIT）：Jiritsu 与服务模式研究参考。
- [xyzhangxin/sony-a6700-powerful](https://github.com/xyzhangxin/sony-a6700-powerful)（GPL-3.0）：Pico/CC 方法参考。
- [ma1co/OpenMemories-Platform](https://github.com/ma1co/OpenMemories-Platform)（MIT）：BootROM 基址参考。
- [ma1co/fwtool.py](https://github.com/ma1co/fwtool.py)（MIT）与 [DavidBuchanan314/fwtool.py](https://github.com/DavidBuchanan314/fwtool.py)：固件解包研究参考，未收入本仓库。

仅用于拥有或获授权维修的设备。项目与 Sony 无关，也未获 Sony 认可。
仓库的 MIT 许可见 [LICENSE](LICENSE)；上游代码仍保留其原有权利。
