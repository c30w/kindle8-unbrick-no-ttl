# Kindle 8（KT3 / 558）免 TTL 串口救砖完整指南

> **适用机型**：Kindle 第 8 代（型号 `SY69JL` / 代号 `KT3` / `558` / 平台 `i.MX6SL Heisenberg`，无 HAB 安全启动签名校验）。  
> **实测状态**：已实机完整跑通——从彻底无法开机的刷机硬砖，**全程免买 1.8V USB-TTL 串口板**，成功恢复原厂 Kindle 系统并正常进入主页。

---

## 一、核心原理：为什么可以免 TTL？

社区绝大多数 Kindle 8 救砖教程都要求购买 1.8V USB-TTL 串口小板，在串口终端里手动输入 `fastboot`。原因在于社区常用的 `MollySophia/imx6_android_u-boot_heisenberg`（`u-boot.imx`）存在两个默认行为：

1. 默认环境变量 `bootcmd` 试图从 eMMC 启动安卓内核（`mmc dev ${mmcdev}; if mmc rescan; then run testboot; fi;`），不会自动进 Fastboot；
2. 当通过 USB SDP 模式加载进 RAM 启动时，U-Boot 会进入 `Boot from USB for mfgtools` 分支去查找环境变量 **`bootcmd_mfg`**，而默认环境里根本没有定义 `bootcmd_mfg`，导致 CPU 停在串口命令行干等。

由于 Kindle 8（i.MX6SL）未启用 HAB 签名校验（IVT 头部 `csf=0x00000000`），本仓库提供的 [`scripts/patch_uboot_fb.py`](scripts/patch_uboot_fb.py) 会原地修改：
- 将两处 `bootcmd=...` 替换为 `bootcmd=fastboot`（空格补齐，文件总长与偏移不变）；
- 将 `bootdelay=1` 改为 `bootdelay=0`；
- 将 USB 启动分支查找的 `bootcmd_mfg` 改为 `bootcmd`。

**效果**：用 NXP 官方 `uuu` 将打完补丁的 `u-boot-fb.imx` 灌入 RAM 后，**1~2 秒即可 0 延迟无条件自动弹出 `18D1:D0D0` Fastboot 模式**，且稳定在线不会 5 秒退出。

---

## 二、准备工作

> **版权说明**：本仓库仅提供开源补丁脚本与流程文档，**不包含**任何亚马逊官方或第三方固件二进制镜像。请自行在社区获取 Kindle 8（KT3 / 558）救砖恢复包（通常包含 `u-boot.imx`、`restore.img`、`userdata.bin`、`diagsys.bin`、`diagkern.bin`、`kernel.bin`、`system.bin` 以及 `fastdownload.exe`）。

### 所需软件与环境
1. **NXP UUU**（推荐 `libuuu 1.5+`，如 `uuu.exe`）—— **不要再使用老旧的 MfgTool**（实测极易报内存初始化失败，且与 UUU 的 WinUSB 驱动互斥）。
2. **Zadig**（Windows 下替换 USB 驱动为 `WinUSB`）。
3. **Python 3**（用于运行本仓库的 `patch_uboot_fb.py`）。
4. **一个 Ubuntu 启动 U 盘（Try Ubuntu 试用模式）**：用于最后一步刷写 439MB 的 `system.bin`（**强烈建议**，可彻底避开 Windows USB 3.1 大包 `Error 31` 掉线坑）。
5. **先给 Kindle 充电 30~60 分钟**：电池彻底亏电会导致初始化或写入 eMMC 瞬间掉压复位。

---

## 三、完整救砖步骤

### 第 1 步：生成自动进 Fastboot 的 U-Boot

将社区救砖包里的 `u-boot.imx` 与本仓库 `scripts/` 放到同一目录，执行：

```bash
python patch_uboot_fb.py u-boot.imx u-boot-fb.imx
```

成功后会生成与原文件等长（368,640 字节）的 `u-boot-fb.imx`。

---

### 第 2 步：拆机短接进 SDP，灌注 `u-boot-fb.imx` 直进 Fastboot

1. **进入 SDP 模式（`15A2:0063`）**：
   - 拆开 Kindle 8 后盖，短接主板上的 SDP 测试点，插上 USB 数据线连接电脑（若电池有电，可同时长按电源键 ~15 秒强制进入 SDP）。
   - 打开 **Zadig** → 勾选 `Options → List All Devices` → 应看到 `SE Blank MEGREZ`（`15A2:0063`）。
   - 将其驱动替换为 **`WinUSB`**（点 `Replace Driver`，完成后关闭 Zadig）。
   - 确认 `15A2:0063` 稳定出现后，**松开短接工具**。

2. **用 `uuu` 灌注并自动进入 Fastboot**：
   ```powershell
   .\uuu.exe -V kt3_fb_auto.uuu
   ```
   - 正常约 1~2 秒跑满 `100% Okay`。
   - 随后 `15A2:0063` 会断开，设备自动枚举为 **`18D1:D0D0`**（Google Fastboot）。
   - 验证连接：
     ```powershell
     .\fastboot.exe devices
     ```
     若输出设备序列号 + `fastboot`，说明通道已彻底打通！（若设备管理器里 `18D1:D0D0` 带黄叹号，用 Zadig 给它也装上 `WinUSB` 即可。）

---

### 第 3 步：刷回原厂恢复引导 `restore.img`（彻底脱离硬砖）

在 `18D1:D0D0` Fastboot 模式下，刷入原厂恢复用 U-Boot：

```powershell
.\fastboot.exe flash bootloader restore.img
.\fastboot.exe reboot
```

> **里程碑**：从这一步起，Kindle 8 已经**彻底脱离硬砖，后续全程不再需要拆机短接或跑 `uuu`**！以后每次长按电源键 ~10~15 秒重启，都会从主板 eMMC 自动进入 `restore.img` 的原厂 Fastboot（`18D1:4E40`，约停留 5 秒窗口，提前挂好 `fastboot` 命令等待即可自动接住）。

---

### 第 4 步：刷入基础原厂分区

提前在终端挂好以下命令等待设备上线（看到 `< waiting for any device >` 后，长按 Kindle 电源键 ~10~15 秒重启即可自动接住）：

```powershell
# 1. 确认接住 restore.img Fastboot (18D1:4E40)
.\fastboot.exe getvar verflag

# 2. 刷入基础分区（每个文件约 8~64MB）
.\fastboot.exe flash userdata userdata.bin
.\fastboot.exe flash diags diagsys.bin
.\fastboot.exe flash diags_kernel diagkern.bin
```

接着在恢复包的 `restore` 目录中运行原厂 `fastdownload.exe`（选 `1`），自动刷入 `cache` 与原厂主内核 `kernel.bin`。

---

### 第 5 步：刷入 439MB 原厂主系统 `system.bin`（关键避坑！）

> **两个实测必踩大坑**：
> 1. **Windows 端大包掉线坑**：`restore.img` 为 USB 1.1 且不支持完整 Android Sparse 分片写入；在 Windows（尤其 AMD USB 3.1 主控）下一次性发送 439MB 的 `system.bin` 极易触发 `AdbWriteEndpointSync failed (Error 31)` 或导致 `fastdownload.exe` 死循环。
> 2. **新版 `fastboot` 协议不兼容坑**：最新 Android 15/16 版 `fastboot`（如 `37.x`）在刷 `system` 前会发送 `fetch:super` 动态分区命令，导致 2019 年的 `restore.img` 状态机异常断开（`Cannot send after transport endpoint shutdown`）。

**最稳妥的解法（实测 100% 一次通过）**：使用 **Ubuntu Live（Try Ubuntu 试用模式）** + **Ubuntu 官方仓库版 `fastboot`**：

1. 将 `system.bin` 拷到 U 盘，用 Ubuntu 启动盘进入 **Try Ubuntu**（无需安装系统，连上网即可）；
2. 在存放 `system.bin` 的目录右键打开终端，安装仓库版 `fastboot` 并开始等待刷写：
   ```bash
   sudo add-apt-repository -y universe
   sudo apt update && sudo apt install -y fastboot
   sudo fastboot flash system system.bin
   ```
3. 看到 `< waiting for any device >` 后，插上 Kindle 8 并**长按电源键 ~10~15 秒重启**；
4. 耐心等待约 **3 分钟**，终端输出如下即 100% 成功：
   ```text
   Sending 'system' (450000 KB)   OKAY [~134s]
   Writing 'system'               OKAY [~45s]
   Finished. Total time: ~180s
   ```
5. 执行重启命令并拔线：
   ```bash
   sudo fastboot reboot
   ```

---

### 第 6 步：解决首次开机全屏白屏与 0.18 GB 容量异常

刷完原厂分区首次开机后，可能会遇到**屏幕全白**、插上电脑能认出 `Kindle` U 盘但**容量仅显示 ~0.18 GB** 的情况。这是因为刚刷完的 `userdata.bin` 只是模板镜像，尚未执行原厂出厂重置。

**解决方法**：
1. 将 Kindle 连上电脑，打开挂载出的 `Kindle` 盘符；
2. 在 **Kindle 根目录** 新建一个名为 **`DO_FACTORY_RESTORE`** 的 **0 字节空文件**（**没有扩展名**，注意别写成 `.txt`）；
3. 在电脑上**安全弹出 Kindle 磁盘**并拔掉 USB 线；
4. **长按 Kindle 电源键 ~10~15 秒重启**；
5. 等待 2~4 分钟，Kindle 会自动完成出厂重置、将存储空间扩容回完整 ~3 GB，并顺利进入原厂语言选择与主界面！

---

## 四、常见排错 FAQ

- **Q：`uuu` 灌完 `u-boot-fb.imx` 后设备管理器还停在 `15A2:0063`，且再跑一次 `uuu` 报 `LIBUSB_ERROR_TIMEOUT (-7)`？**
  - 说明 CPU 已跳出 BootROM，但 U-Boot 未触发 USB 重新枚举。请确认你用的是经 `patch_uboot_fb.py` 同时修改了 `bootcmd` 和 `bootcmd_mfg` 的 `u-boot-fb.imx`，并且先拔线长按电源键 15 秒彻底断电再重进 SDP。
- **Q：刷写中途反复掉线 / 提示 `low battery`？**
  - 先用 5V 充电头踏实充 30~60 分钟再刷写，亏电时 eMMC 连续写入极易拉垮电压触发保护断电。
- **Q：为什么不直接用 `u-boot-fb.imx` 刷 `system.bin`？**
  - `u-boot-fb.imx`（MollySophia 安卓版）使用的是 **GPT 分区表**逻辑，而 Kindle 原厂系统使用 **MBR 分区表**，在 `u-boot-fb.imx` 下直接 `flash system` 不会真正落盘到原厂根分区，必须切回 `restore.img` 再刷 `system.bin`。
- **Q：刷完重启后如果仍然卡在“小孩大树”无限循环（非白屏）？**
  - 社区实证多为 `p3`（`/var/local`）状态分区文件系统损坏，可通过 `DO_FACTORY_RESTORE` 触发原厂重建，或引导 TWRP 执行 `mkfs.ext3 -F /dev/mmcblk0p3` 修复。
