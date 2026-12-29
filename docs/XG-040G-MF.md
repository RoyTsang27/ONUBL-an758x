# Nokia XG-040G-MF boot compatibility

A device failed to boot after both images from the December 21 LAN1 build
were installed. Avoid that build. The failing boot stage is unknown.

This branch restores the MF device tree, defconfig, Ethernet drivers,
Web Recovery port selection and TF-A memory layout from
[the December 12 build](https://github.com/RoyTsang27/ONUBL-an758x/commit/5ec7fc526e1d917d1950c66b9cc5365cc5af9861).
It retains the shared security updates, the Mbed TLS build declaration and
initialization of unused fields in the host-generated NAND table.

- U-Boot uses GDM1 and the internal switch. Use a 1 GbE switch port
  (LAN2–LAN4) for Web Recovery. LAN1 has no U-Boot PHY firmware or reset
  sequence. Linux manages its own Ethernet configuration.
- The SPI NAND layout keeps BL2 in the first 128 KiB and UBI at offset
  `0x20000`. The board environment still reads its factory MAC from `ri`.
- BL23 has its original `0x58000` bytes for each compressed payload and
  decoder workspace. The build checks that limit, FIP component ranges,
  BL2 CRC, decoded sizes, switch configuration and UBI layout before signing.

## If the device no longer boots

Preserve the device's backups, including its original boot images, factory
data and `ri` and `bosa` volumes. Do not erase NAND or write a whole-flash
image from another unit. The XG-040G-MD and XG-040G-MF have different SoCs.

Capture the power-on serial log at 115200 8N1 using the board's documented
console connection. If BL23 reaches its XMODEM recovery prompt, a matching
MF FIP can be tested in RAM under the device's existing signing policy.
If the preloader fails earlier, FIP-only recovery may be unavailable.
Identify the last working stage before attempting persistent writes.

CI checks file structure and builds the firmware. Successful checks cannot
establish that a particular unit boots or accepts the signing policy.
