# AN758x U-Boot

U-Boot for Airoha AN7581/AN7583 with a bilingual Web recovery interface.

面向 Airoha AN7581/AN7583 的 U-Boot，集成中英文 Web 恢复页面。

Based on [U-Boot v2026.10](https://github.com/u-boot/u-boot/releases/tag/v2026.10)
(`5508406582f6f7120dce0c4b3059819a41788db2`). See
[upgrade notes](docs/UBOOT-V2026.10.md) for compatibility and validation details.

基于 U-Boot v2026.10，保留原有 12 款设备的板级支持及 Web 恢复功能，并新增两款 XG-140G 实验性目标。

Hold Reset about one second after power-on to enter Web recovery.

上电约一秒后按住 Reset，即可进入 Web 恢复页面。

## Supported devices / 支持机型

[Ethernet wiring for all targets](docs/ETHERNET.md) lists the 2.5 GbE
ports. U-Boot recovery uses the internal switch on every target.

[各机型网口定义](docs/ETHERNET.md) 列出了 2.5G 端口。所有机型的 U-Boot
恢复模式均使用内置交换机。

| Target / 构建目标 | Device / 设备 | SoC | Storage / 存储 |
| --- | --- | --- | --- |
| `hg5382a` | FiberHome HG5382A | AN7581 | Parallel NAND |
| `hg5585f-ct` | FiberHome HG5585F CT | AN7581 | Parallel NAND |
| `hg5585f-cu` | FiberHome HG5585F CU | AN7581 | Parallel NAND |
| `hm2004-du` | H3C HM2004-DU | AN7581 | SPI NAND |
| `xg2010g` | Gemtek XG2010G | AN7581 | SPI NAND |
| `xr1710g` | Gemtek XR1710G | AN7581 | SPI NAND |
| `zn504xg-d` | ZNXT ZN504XG-D | AN7581 | SPI NAND |
| `zn515xg-d` | ZNXT ZN515XG-D | AN7581 | SPI NAND |
| `ung00a` | UnionMan UNG00A | AN7581 | SPI NAND |
| `xg-040g-md` | Nokia XG-040G-MD | AN7581 | SPI NAND |
| `xg-040g-tf` | Nokia XG-040G-TF | AN7581 | SPI NAND |
| `xg-040g-mf` | Nokia XG-040G-MF | AN7583 | SPI NAND |

The two XG-140G targets below are **experimental and have not been boot-tested**.
Use the exact model target; TF and TF-S images are not interchangeable.
Read [hardware evidence and installation limits](docs/XG-140G-TF.md) before using them.

| Experimental target / 实验性目标 | Device | SoC | Storage |
| --- | --- | --- | --- |
| `xg-140g-tf` | Nokia XG-140G-TF | AN7581DT | 256 MiB SPI NAND (public reference) |
| `xg-140g-tf-s` | Nokia XG-140G-TF-S | AN7581DT | S35ML02G3 256 MiB SPI NAND (stock TTL log) |

实验性目标尚未真机启动验证，TF 与 TF-S 镜像不可互换；请先阅读上述硬件与安装限制。

See the [2026-11-03 security review](docs/SECURITY-2026-11-03.md) for vendor TF-A
crypto/SMC fixes, validation limits and the decision to retain stable U-Boot v2026.10.

## Build / 构建

```sh
export CROSS_COMPILE=/path/to/aarch64-linux-musl-
export ARM32_CROSS_COMPILE=/path/to/arm-none-eabi-
export MBEDTLS_DIR=/path/to/mbedtls-3.6.8
export BUILD_JOBS=$(nproc)

sh ./scripts/build-an758x.sh hg5585f-ct
```

TF-A builds require Mbed TLS 3.6.8 or a later 3.6.x security release.
See the [December 1 security review](docs/SECURITY-2026-12-01.md) for fixes and feature applicability.
TF-A 构建需使用 Mbed TLS 3.6.8 或更新的 3.6.x 安全版本；详见安全审查记录。
Artifacts are written to `output/<target>/` / 产物位于 `output/<target>/`

## Installation / 刷入

**XG-140G-TF / TF-S:** the generic instructions below are not a qualified
stock-to-UBI conversion procedure for these new boards. Follow the
[experimental board notes](docs/XG-140G-TF.md); verify boot-ROM acceptance,
GPIOs, Ethernet and a complete backup before any permanent write.


### Automatic / 自动刷机

Run [AN758x-Stock2UBI](https://github.com/pbs05/an758x-stock2ubi) from the
stock system. Back up the needed partitions, then upload `*-preloader.bin` or
`*-firstblock.bin` together with
`*-bl31-u-boot.fip`. The tool writes the recovery bootloader and reboots.<br>
在原厂系统中运行 [AN758x-Stock2UBI](https://github.com/pbs05/an758x-stock2ubi)，
备份需要保留的分区，然后上传 `*-preloader.bin` 或 `*-firstblock.bin`，以及
`*-bl31-u-boot.fip`。工具写入恢复引导后自动重启。

### Manual / 手动刷机

1. Back up every MTD partition and UBI volume.<br>
   备份全部 MTD 分区和 UBI 卷。
2. Write one BL2 image at the beginning of NAND:<br>
   在 NAND 开头写入以下一种 BL2 镜像：

   - Write `*-firstblock.bin` from NAND offset `0x0`.<br>
     从 NAND `0x0` 偏移写入 `*-firstblock.bin`。
   - Leave the first `0x800` bytes erased and write `*-preloader.bin` from
     NAND offset `0x800`.<br>
     保持前 `0x800` 字节为擦除态，从 NAND `0x800` 偏移写入
     `*-preloader.bin`。
3. Boot the device. When BL2 requests a FIP, press `x` and send
   `*-bl31-u-boot.fip` through XMODEM.<br>
   启动设备；BL2 请求 FIP 时按 `x`，通过 XMODEM 发送
   `*-bl31-u-boot.fip`，临时进入 U-Boot。

With either method, connect Ethernet and open `http://192.168.0.1/` (the first
boot may take about one minute). For the first installation, select
**Rebuild UBI / 重建 UBI**, then write `*-bl31-u-boot.fip`, restore the board-data
volumes, upload the sysupgrade image, and select **Boot system / 启动系统**.<br>
通过以上任一方法进入 U-Boot 后，连接网线并打开 `http://192.168.0.1/`（首次启动
可能需要约一分钟）。首次安装选择 **重建 UBI**，随后写入 `*-bl31-u-boot.fip`、
恢复板级数据卷、上传 sysupgrade 镜像，最后选择 **启动系统**。

Subsequent upgrades use **Install system / 刷写系统** directly.

后续升级直接使用 **刷写系统**。

**XG-040G-MF** uses the original 1 GbE switch for U-Boot recovery.
Use LAN2–LAN4. Avoid the December 21 LAN1 test images following a reported
boot failure. [XG-040G-MF compatibility and recovery notes](docs/XG-040G-MF.md)

**XG-040G-MF** 已恢复原有的千兆交换机启动配置。请使用 LAN2–LAN4 进行
U-Boot 网页恢复。已有设备报告无法启动，请勿使用 12 月 21 日的 LAN1 测试镜像。

## TF-A sources / TF-A 来源

- [Ansuel/atf-airoha](https://github.com/Ansuel/atf-airoha)
- [mkshevetskiy/atf-airoha](https://github.com/mkshevetskiy/atf-airoha)
- [Yuzhii0718/atf-airoha](https://github.com/Yuzhii0718/atf-airoha)
