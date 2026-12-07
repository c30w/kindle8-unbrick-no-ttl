#!/usr/bin/env python3
"""
Kindle 8 (KT3 / 558 / i.MX6SL Heisenberg) U-Boot 自动进入 Fastboot 补丁脚本

原理：
1. Kindle 8 (i.MX6SL) 无 HAB 安全启动签名校验 (IVT csf=0x00000000)。
2. 社区常用的 MollySophia heisenberg u-boot.imx 默认环境变量中：
   - bootcmd=mmc dev ${mmcdev};if mmc rescan; then run testboot; fi;
   - 从 USB SDP 启动时会优先查找未定义的环境变量 "bootcmd_mfg"，导致停留在命令行或试图从损坏的 eMMC 启动，不会自动进入 fastboot。
3. 本脚本原地修改：
   - 将默认环境变量中的两处 bootcmd= 替换为 bootcmd=fastboot（空格补齐，不改变文件长度与偏移）
   - 将 bootdelay=1 改为 bootdelay=0
   - 将 USB 启动分支查找的变量名 "bootcmd_mfg" 改为 "bootcmd"
   从而实现通过 NXP uuu 灌入 RAM 后，0 延迟无条件自动进入 18d1:d0d0 Fastboot 模式，彻底告别 TTL 串口或玄学长按电源触发。

用法：
  python patch_uboot_fb.py u-boot.imx u-boot-fb.imx
"""

import hashlib
import struct
import sys
from pathlib import Path


def patch_uboot(src_path: Path, dst_path: Path) -> None:
    orig = src_path.read_bytes()
    data = bytearray(orig)

    # 1. 基础校验：检查 0x400 处是否存在 i.MX6 IVT 头且无 HAB 签名 (csf == 0)
    if len(data) < 0x420 or data[0x400:0x403] != b"\xd1\x00\x20":
        raise ValueError("未在 0x400 处找到有效的 i.MX6 IVT 头，请确认输入的是 Kindle 8 heisenberg u-boot.imx")

    entry, _, dcd, boot_data, self_ptr, csf, _ = struct.unpack_from("<7I", data, 0x404)
    if csf != 0:
        raise ValueError(f"检测到非零 CSF (0x{csf:08x})，该镜像可能启用了 HAB 签名校验，不支持直接二进制 Patch")

    # 2. 原地替换默认环境变量中的 bootcmd 与 bootdelay
    target = b"bootcmd=mmc dev ${mmcdev};if mmc rescan; then run testboot; fi; \x00bootdelay=1\x00"
    repl = b"bootcmd=fastboot" + b" " * (64 - len(b"bootcmd=fastboot")) + b"\x00bootdelay=0\x00"
    assert len(repl) == len(target)

    patched_env = 0
    pos = 0
    while True:
        idx = data.find(target, pos)
        if idx < 0:
            break
        data[idx : idx + len(target)] = repl
        patched_env += 1
        pos = idx + len(target)

    if patched_env == 0:
        raise ValueError("未找到预期的默认 bootcmd 字符串，请确认使用的是 MollySophia heisenberg u-boot.imx")

    # 3. 将 USB mfg 启动分支查找的变量名 "bootcmd_mfg\x00" 改为 "bootcmd\x00\x00\x00\x00\x00"
    mfg_key = b"bootcmd_mfg\x00"
    mfg_idx = data.find(mfg_key)
    if mfg_idx < 0:
        raise ValueError("未找到 bootcmd_mfg 字符串，请核对 U-Boot 版本")
    data[mfg_idx : mfg_idx + len(mfg_key)] = b"bootcmd\x00\x00\x00\x00\x00"

    assert len(data) == len(orig)
    dst_path.write_bytes(data)

    print(f"[OK] 已生成: {dst_path} ({len(data)} bytes)")
    print(f"     IVT entry=0x{entry:08x}, dcd=0x{dcd:08x}, csf=0x{csf:x}")
    print(f"     已修改 bootcmd/bootdelay x{patched_env} 处，bootcmd_mfg @ 0x{mfg_idx:x}")
    print(f"     原文件 SHA256: {hashlib.sha256(orig).hexdigest()}")
    print(f"     新文件 SHA256: {hashlib.sha256(data).hexdigest()}")


def main() -> int:
    if len(sys.argv) != 3:
        print("用法: python patch_uboot_fb.py <输入 u-boot.imx> <输出 u-boot-fb.imx>")
        return 1
    patch_uboot(Path(sys.argv[1]), Path(sys.argv[2]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
