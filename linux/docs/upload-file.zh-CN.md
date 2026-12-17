# 文件上传（`upload-file`）

**简体中文** | [English](upload-file.md)

`upload-file` 把一个 1–1,048,576 字节（最大 1 MiB）的普通文件传进已认证的服务会话，
写入相机 `/setting/zv*/`（如 `/setting/zvc/`、`/setting/zvm/`）下。它面向需要在机内
投放插件组件的项目；不提供任意路径写入。

## 前提

- 系统 2.02（`terminal` 后端）或 2.03（`jiritsu` 后端），服务端带
  `--owner-authorized-write`。
- `state.json` 出现 `upload` 字段（`action` 为 `upload-file`）。没有该字段时使用方
  应回退到自己的分块方式。

## 用法

```sh
.venv/bin/python -B host/zve10_terminal_client.py --session-dir <会话目录> \
  --upload-file ./zvc_fl4.ko --upload-dest /setting/zvc/zvc_fl4.ko --upload-mode 600
```

Windows PowerShell 直接把相机路径作为参数传入即可（不要在 Git Bash 里传
`/setting/...`，MSYS 会把它改写成 Windows 路径）。

成功时返回目标路径、字节数、SHA-256 和 `readback: true`。

## 校验与范围

- 目标必须是 `/setting/zv*/` 下的一层或两层简单文件名；拒绝 `..`、符号链接和其
  他目录。
- 客户端先把载荷放进会话私有目录，服务端核对长度（最大 1 MiB）与 SHA-256 后按
  每块 ≤60 KiB 传输：2.03 经 Jiritsu `SET_FILE2` 逐块校验传到会话 RAM 目录；
  2.02 经 FileControl WRITE（`pFunc 0xff01`）分块写入。文件先暂存在同目录临时文件
  中，多块上传在相机端核对整文件 SHA-256 后再通过 `mv -f` 原子替换，最后由主机整
  文件逐字节回读比较。
- 请求被拒绝（路径、大小、哈希不符）时返回结构化错误，不关闭会话；传输或回读
  失败按未知状态停止，不自动重试。
- 该动作只写用户指定的 `/setting/zvc/` 文件，不修改 `/usr`、Backup 属性或分区。

## 实测

- 2026-11-27，Windows 10，ZV-E10 2.02（`30110_05.2025031501`，terminal）与
  2.03（`30110_06.2026060501`，Jiritsu）：38,832 字节单块文件传输并回读通过，
  2.02 约 0.37 秒、2.03 约 1.3 秒。
- 2026-12-17，Windows 10，ZV-E10 2.03（`30110_06.2026060501`，Jiritsu）：153,600
  字节（150 KiB）3 块分块上传、相机端整文件 SHA-256 校验、原子替换并主机逐字节
  回读通过，总耗时 2.55 秒（FW 2.02 多块路径已由离线单元测试覆盖）。
