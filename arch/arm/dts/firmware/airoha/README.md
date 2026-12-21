# EN8811H PHY firmware

The XG-040G-MF U-Boot device tree embeds `en8811h-md32.zlib` so the
2.5G PHY can start before a system image is available. The file is a zlib
stream of the concatenated `airoha/EthMD32.dm.bin` (16 KiB) and
`airoha/EthMD32.DSP.bin` (128 KiB), in that order, from
[linux-firmware at 4ae4d61bcb18](https://kernel.googlesource.com/pub/scm/linux/kernel/git/firmware/linux-firmware/+/4ae4d61bcb180be5a9dc6a0490885b9a70c8812f/airoha/).
The firmware is distributed under [LICENSE.airoha](LICENSE.airoha).
