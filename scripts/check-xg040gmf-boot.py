#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Verify the unsigned XG-040G-MF images before signing and publication."""

import argparse
import binascii
import lzma
from pathlib import Path
import struct
import subprocess
import zlib
from uuid import UUID


TOC_MAGIC = 0xaa640001
ALIGNMENT = 0x400
ENTRY = struct.Struct("<16sQQQ")
TB_FW = UUID("5ff9ec0b-4d22-3e4d-a544-c39d81c73f0a").bytes
SOC_FW = UUID("47d4086d-4cfe-9846-9b95-2950cbbd5a00").bytes
NT_FW = UUID("d6d0eea7-fcea-d54b-9782-9934f234b6e4").bytes

# These are the non-TPL AN7583 BootROM and BL23 limits in platform_def.h.
PRELOADER_LIMIT = 0x20000 - 0x800
FIP_LIMIT = 0x7f800
BL2_HEADER_OFFSET = 0x3c00
BL23_WORKSPACE = 0x80000
LEGACY_BL23_WORKSPACE = 0x58000
BL31_LIMIT = 0x42000
BL33_LIMIT = 0x100000


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_fip(path, limit, required):
    data = path.read_bytes()
    require(len(data) <= limit, f"{path.name} exceeds {limit:#x} bytes")
    require(len(data) >= ALIGNMENT, f"{path.name} is too short")
    require(struct.unpack_from("<I", data)[0] == TOC_MAGIC,
            f"{path.name} has an invalid FIP header")
    components = {}
    end = ALIGNMENT
    for index, expected in enumerate((*required, bytes(16))):
        image_id, offset, size, flags = ENTRY.unpack_from(data, 16 + index * ENTRY.size)
        require(image_id == expected and not flags,
                f"{path.name} has an unexpected FIP entry {index}")
        if image_id == bytes(16):
            require(size == 0 and end <= offset == len(data),
                    f"{path.name} has an invalid FIP terminator")
            break
        require(offset % ALIGNMENT == 0 and offset >= end
                and size > 0 and offset + size <= len(data),
                f"{path.name} has an invalid component extent at entry {index}")
        components[image_id] = (offset, data[offset:offset + size])
        end = offset + size
    return components


def inspect_lzma(data, name, expanded_limit, workspace=None):
    require(len(data) >= 13 and data[0] < 225, f"{name} has an invalid LZMA header")
    size = int.from_bytes(data[5:13], "little")
    require(0 < size <= expanded_limit, f"{name} expands to {size} bytes, limit {expanded_limit}")
    if workspace is not None:
        lc, lp = data[0] % 9, data[0] // 9 % 5
        # BL23 is AArch32. LzmaDec.c uses 16-bit probabilities, aligned by
        # LzmaTools.c to sizeof(void *) after the compressed stream.
        used = ((len(data) + 3) & ~3) + 2 * (1846 + (768 << (lc + lp)))
        require(used <= workspace, f"{name} needs {used} bytes of BL23 workspace, limit {workspace}")
        print(f"{name}: {len(data)} compressed, {size} expanded, workspace {used}/{workspace} bytes")
    decoder = lzma.LZMADecompressor(format=lzma.FORMAT_ALONE, memlimit=64 << 20)
    require(len(decoder.decompress(data, max_length=size + 1)) == size and decoder.eof,
            f"{name} does not decode to its declared length")


def inspect_preloader(path):
    offset, payload = read_fip(path, PRELOADER_LIMIT, (TB_FW,))[TB_FW]
    header = BL2_HEADER_OFFSET - offset
    require(offset == ALIGNMENT and len(payload) >= header + 40,
            "TB_FW is too short or the BL2 header is misplaced")
    bl22, bl23, flash, source, dest, length, command, _, _ = struct.unpack_from(
        "<9I", payload, header)
    require(source == 0x1e843c24 and dest == 0x08004000 and length == bl22 and command == 0,
            "Unexpected BL2 expansion parameters")
    start = header + 36
    require(start + bl22 + bl23 + flash == len(payload) - 4, "Invalid BL2 component lengths")
    require((~binascii.crc32(payload[:-4]) & 0xffffffff) ==
            struct.unpack_from("<I", payload, len(payload) - 4)[0],
            "Incorrect BL2 payload CRC")
    for size, name in ((bl22, "BL22"), (bl23, "BL23"), (flash, "SPI NAND table")):
        require(0 < size <= 0x10000, f"{name} does not fit the BL21 input window")
        inspect_lzma(payload[start:start + size], name, 0x19000)
        start += size
    print(f"{path.name}: TB_FW and BL2 CRC valid, {path.stat().st_size}/{PRELOADER_LIMIT} bytes")


def inspect_control_dtb(dtb):
    def prop(node, name, kind='s'):
        return subprocess.check_output(['fdtget', '-t', kind, str(dtb), node, name],
                                       text=True).strip()

    lan1 = prop('/chosen', 'u-boot,recovery-ethernet')
    phy = '/soc/system-controller@1fb00000/mdio-bus@c8/ethernet-phy@f'
    require(prop('/', 'model') == 'Nokia XG-040G-MF', 'Incorrect U-Boot device tree')
    require(prop(lan1, 'reg', 'x') == '3' and prop(lan1, 'status') == 'okay'
            and prop(lan1, 'phy-mode') == '2500base-x',
            'LAN1 recovery is not enabled on GDM3 over 2500BASE-X')
    require(prop(lan1, 'phy-handle', 'x') == prop(phy, 'phandle', 'x')
            and prop(phy, 'compatible') == 'ethernet-phy-id03a2.a411'
            and prop(phy, 'reg', 'x') == 'f', 'Incorrect LAN1 PHY binding')
    require(prop(phy, 'reset-gpios', 'x').split()[1:] == ['22', '1'],
            'Incorrect active-low PHY reset on GPIO 34')
    firmware = bytes(int(byte, 16) for byte in prop(phy, 'u-boot,firmware-zlib', 'bx').split())
    firmware_size = 144 * 1024
    decoder = zlib.decompressobj()
    image = decoder.decompress(firmware, firmware_size + 1)
    require(len(image) == firmware_size and decoder.eof and not decoder.unused_data,
            'Incorrect EN8811H firmware size in U-Boot control device tree')
    print('XG-040G-MF device tree: GDM3 recovery, EN8811H reset and MD32 firmware verified')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("preloader", type=Path)
    parser.add_argument("fip", type=Path)
    parser.add_argument("--dtb", type=Path, help="validate the built U-Boot control device tree")
    parser.add_argument("--legacy", action="store_true", help="check the original BL23 workspace")
    args = parser.parse_args()
    workspace = LEGACY_BL23_WORKSPACE if args.legacy else BL23_WORKSPACE
    try:
        inspect_preloader(args.preloader)
        components = read_fip(args.fip, FIP_LIMIT, (SOC_FW, NT_FW))
        inspect_lzma(components[SOC_FW][1], "BL31", BL31_LIMIT, workspace)
        inspect_lzma(components[NT_FW][1], "BL33", BL33_LIMIT, workspace)
        if args.dtb:
            inspect_control_dtb(args.dtb)
    except (OSError, ValueError, lzma.LZMAError, zlib.error, subprocess.CalledProcessError) as error:
        parser.exit(1, f"FAIL: {error}\n")
    print(f"{args.fip.name}: valid BL31 and BL33, {args.fip.stat().st_size}/{FIP_LIMIT} bytes")


if __name__ == "__main__":
    main()
