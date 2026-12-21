# Nokia XG-040G-MF 2.5 GbE and boot images

## What failed

The December 1 U-Boot release (`c518a49f`) enables GDM1, which serves the
1 GbE switch. The separate GDM3 Ethernet MAC remains disabled in its control
device tree. The board definition also lacks the EN8811H node and the MDIO0
pin state. The defconfig requests the EN8811H driver without enabling its
`PHY_AIROHA` dependency, and omits the AN7583 MDIO driver. These omissions
explain why U-Boot has no usable interface for LAN1. OpenWrt describes LAN1
as GDM3 over 2500BASE-X through the EN8811H at MDIO address `0xf`.
[OpenWrt board device tree at 14d187f4a3](https://github.com/openwrt/openwrt/blob/14d187f4a3/target/linux/airoha/dts/an7583-nokia_xg-040g-mf-common.dtsi)

The fix describes that path with an active-low PHY reset on GPIO 34,
enables the two drivers, and includes the redistributable MD32 firmware in
the U-Boot control device tree. The MAC-to-PHY link stays at 2500BASE-X
when the cable negotiates a lower speed. Web Recovery tries LAN1 first and
falls back to the 1 GbE switch if LAN1 cannot start. A locked console
selection (`ethrotate=no` and `ethact`) takes precedence. Recovery DHCP and
HTTP use the same selected interface. On AN7583 the driver uses the DMA
source port to keep packets from the two interfaces separate.
[Linux AN7583 receive-port mapping](https://github.com/torvalds/linux/blob/141b164bbe186423e295b139e40e8e2d11cf1341/drivers/net/ethernet/airoha/airoha_eth.c)

If LAN1 fails after Linux starts, check the installed kernel and its DT.
OpenWrt addressed its separate driver-binding problem by declaring the
EN8811H PHY ID in the Linux DT. [OpenWrt fix and hardware results](https://github.com/openwrt/openwrt/pull/24624)

The December 1 FIP and preloader pass offline format, CRC and size checks.
The old BL23 provides 360,448 bytes for the compressed image **and** the
LZMA decoder's probability table. Its original BL33 uses 331,768 bytes of
that space. An offline size fixture made from that BL33 and the new PHY
firmware requires 386,464 bytes and fails the old limit. The AN7583
OpenWrt/UBI BL23 uses a 524,288-byte buffer at the same DRAM address. The
build checks both images before signing, including the FIP extents, the BL2
CRC, the decoded sizes and the decoder workspace. Build and use the new
preloader and FIP as a pair.

## Hardware evidence

| Item | Evidence and limits |
|---|---|
| SoC and CPU | The board uses Airoha AN7583. The board DTS and TF-A platform describe two Arm Cortex-A53 cores. The build uses AArch32 for BL21–BL23 and AArch64 for BL31 and U-Boot. The package ID and silicon revision of the user's unit require its UART log or hardware identification. |
| DRAM | The control DTS declares 512 MiB starting at `0x80000000`. It limits the Linux usable range to `0x80200000`–`0x9fffffff` in that tree. The build links Airoha's AN7583 DDR initialization and timing objects, including DDR3 and DDR4 objects. Presence of both sets does not identify the fitted part, selected rate or trained timings. |
| Boot medium | The MF build uses SPI NAND. OpenWrt's MF profile specifies 2,048-byte pages and 128 KiB eraseblocks. The local table and runtime probe cover multiple JEDEC IDs. The manufacturer, capacity, spare area and ECC requirement of a particular unit require its probe log. |
| UART and clocking | The control DTS selects UART1 at `0x1fbf0000`, 115200 baud, 8N1. The SPI NAND controller sets a 50 MHz ceiling in its DTS. MDIO0 clock, reset and pinmux come from the AN7583 controller and MF board DTS. TF-A initializes the SoC clocks and resets through its AN7583-selected platform code. |
| Reset and watchdog | The DTS describes the reset button and the external PHY reset. TF-A's `plat_system_reset()` programs timer 3 and enables the watchdog for a requested reset. The running unit's reset reason and watchdog state require hardware evidence. |
| XG-040G-MD | The MD profile selects EN7581, its own device tree and a different set of vendor DDR objects. Its December preloader and FIP are separate outputs. |

[OpenWrt image profiles at 14d187f4a3](https://github.com/openwrt/openwrt/blob/14d187f4a3/target/linux/airoha/image/an7583.mk).

## Boot and storage chain

| Stage | Implementation and image | Address or storage |
|---|---|---|
| BootROM | On-chip firmware loads the preloader's TB_FW. The ROM behavior and acceptance on a particular fuse configuration require hardware testing. | SPI NAND preloader FIP starts at `0x800` within the first 128 KiB eraseblock on the repository's UBI layout. |
| BL21 | AArch32 entry linked from the `IMAGE_BL21` platform sources. The packer places it first, opens a fixed little-endian header at preloader offset `0x3c00`, then includes LZMA BL22, BL23 and the SPI NAND table plus an inverted CRC32. | `0x08000000` L2 SRAM entry. |
| BL22 | AArch32 code links the shipped AN7583 DDR/PHY calibration objects, initializes DRAM, and arranges for BL21 to expand BL23 and the flash table. | `0x08004000` SRAM load and entry. |
| BL23 | AArch32 code initializes NAND, obtains the FIP from UBI, a raw fallback or XMODEM, then expands BL31 and BL33. | Entry `0x81000000`, FIP input `0x81800000`, workspace `0x81880000`–`0x818fffff`. |
| BL31 | AArch64 TF-A EL3 runtime from the `en7523` platform with `TCSUPPORT_CPU_AN7583=1`. The FIP stores it as `--soc-fw`. The build has no BL32/OP-TEE component. | Load/entry `0x80003000`, limit `0x80045000`. |
| BL33 | AArch64 U-Boot with the `an7583_nokia_xg-040g-mf_defconfig` control DT, stored as `--nt-fw`. BL31 hands off to the non-secure image. | Load/entry `0x81e00000`, image budget ends at `0x81f00000`. |
| Linux | The boot environment reads the `fit` UBI volume or a TFTP recovery FIT, then invokes `bootm`. The FIT supplies its kernel and Linux DT. Linux attaches UBI and mounts the root filesystem according to the installed system image. | Recovery load address `0x90000000`. The kernel entry and root volumes depend on the FIT/system build. |

The local MF device tree puts `bl2` at `0x0`–`0x1ffff` and `ubi` at
`0x20000` for `0xffe0000` bytes. The preloader file budget after the ROM
prefix is 129,024 bytes. U-Boot provisions a 1 MiB `fip` volume, while this
BL23 can read at most 522,240 bytes of the FIP. The packaged sizes must
satisfy the smaller loader limit. The environment uses redundant
`ubootenv` and `ubootenv2` volumes. Board data `ri` and `bosa` must be
preserved when converting a stock layout. The board preboot reads its
factory MAC from `ri`. The SPI NAND table and UBI loader handle bad
blocks; the configured UBI geometry does not establish a unit's fuse
policy or redundant stock bootloader layout.

The outer BL2 and BL31 sources are in `tf-a/plat/ecnt/en7523/`. The
repository supplies closed AN7583 DDR/NPU objects in
`tf-a/plat/ecnt/an7583/{bl22,bl23,bl31}/`. The BL22 and BL31
`dramc.o` objects identify Buildroot GCC 10.3.0 and 9.1.0 respectively
in their ELF comments. The repository build links those objects from the
checked-in versions, so a complete source rebuild of the proprietary
training code requires vendor sources. No DDR timings or PLL values are
changed by this fix.

The SPI NAND table generator now initializes the unused parallel NAND
fields in its header. The old generator wrote uninitialized host stack
bytes into those fields, so repeated builds could produce different
preloader checksums with the same flash entries.

[OpenWrt TF-A profile](https://github.com/openwrt/openwrt/blob/14d187f4a3/package/boot/arm-trusted-firmware-airoha/Makefile).

## Build and inspect

Use the repository's GNU/Linux build dependencies, including GNU Make,
the AArch64 Linux and ARM32 bare-metal toolchains, Bison, Flex, a device
tree compiler, Python 3 and the OpenSSL headers. Use Mbed TLS 3.6.8 or a
later supported 3.6.x release. Build from a checkout path without spaces
or colons.

TF-A retains its call to the existing X.509 signature parser. The build
also declares that function for Mbed TLS 3.6, whose public header dropped
its declaration. [TF-A compatibility reference](https://chromium.googlesource.com/chromiumos/third_party/arm-trusted-firmware/+/1e0f9ee243186d191c7129b0b859fbdbf46ee563/drivers/auth/mbedtls/mbedtls_crypto.c)

```sh
export CROSS_COMPILE=aarch64-linux-gnu-
export ARM32_CROSS_COMPILE=arm-none-eabi-
export MBEDTLS_DIR=/path/to/mbedtls-3.6.8
sh scripts/build-an758x.sh xg-040g-mf
cd output/xg-040g-mf
sha256sum -c an7583-nokia-xg-040g-mf-SHA256SUMS
```

The build produces `an7583-nokia-xg-040g-mf-preloader.bin` and
`an7583-nokia-xg-040g-mf-bl31-u-boot.fip` in that output directory.
The existing signing step runs after format validation. Use the
repository's required-signing mode and the unit's approved key when
building for enforced secure boot. Unsigned development artifacts require
a boot policy that accepts them.

The OpenWrt snapshot `r39392-14d187f4a3` includes the same two image roles
with a different FIP alignment and a separate U-Boot configuration.
Their published checksums were verified. They provide a format reference
for this investigation.
[OpenWrt profile and checksums](https://downloads.openwrt.org/snapshots/targets/airoha/an7583/profiles.json).

## Hardware validation

1. Establish a serial console and record the original boot, exact
   hardware/package ID, NAND JEDEC ID and geometry, DRAM result and root
   layout. Keep the device-specific dumps and confirm a device-supported
   UART or other service recovery path before any persistent change.
2. With the matching preloader and an approved boot policy, use the MF
   BL23 XMODEM prompt to load the FIP in RAM. Capture any DDR, FIP, or
   LZMA messages before the `AN7583>` prompt. The source emits
   `FIP source: UBI volume` for the persistent path and
   `Received FIP:` on its validated serial recovery path. Capture the
   BL31 banner when enabled and check that U-Boot detects storage and
   reports the expected RAM capacity.
3. Connect a known 2.5 GbE link partner to LAN1 before starting Web
   Recovery. Look for `MD32 firmware version:` and `HTTP management on
   airoha-gdm3`. Check that the partner reports 2.5 Gb/s, DHCP succeeds
   and the recovery page loads. Repeat with a 1 Gb/s partner on LAN1
   and with only LAN2–LAN4 connected to confirm switch fallback. To
   isolate a startup error from fallback, temporarily select
   `setenv ethrotate no`, `setenv ethact airoha-gdm3`, then `httpd dhcp`.
   Record cold boots, warm reboots and whether a link survives replug.
4. Boot the matching Linux FIT in RAM and confirm the Linux device
   tree, root mount, both network paths, MAC addresses and read-only
   flash stability. Validate persistent writes and longer-duration
   transfers only on an approved test unit with a recovery path.

[Third-party report of the XG-040G-MF UART recovery path](https://github.com/Medvedolog/nokia-router-medveflasher/blob/main/docs/ARCHITECTURE_EN.md).
