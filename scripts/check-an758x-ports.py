#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Check board identity, recovery selection and external wiring in the compiled DTB."""
import argparse
from pathlib import Path
import subprocess


# Physical references and exceptions are in docs/ETHERNET.md. A disabled node
# describes wiring without probing the PHY or changing bootloader networking.
EN8811 = 'ethernet-phy-id03a2.a411'
# PHY compatibility, address, reset GPIO, assert/deassert times in us, NBQ, jack
LAN1 = (EN8811, 15, 31, 10000, 20000, None, 'lan1')
PORTS = {
    'hg5382a': ('maxlinear,gpy211 ethernet-phy-ieee802.3-c45', 7, 34, 100000, 100000, None, 'lan1'),
    'hg5585f-ct': ('ethernet-phy-id67c9.de10', 7, 34, 100000, 100000, None, 'lan1'),
    'hg5585f-cu': None,  # Internal PHYs 1 to 4
    'hm2004-du': (EN8811, 15, 31, 10000, 20000, 0, 'lan1'),
    'xg2010g': (EN8811, 15, 31, 1000000, 100000, 1, 'lan3'),
    'xr1710g': None,  # External USXGMII, no dedicated 2500BASE-X jack
    'zn504xg-d': LAN1,
    'zn515xg-d': LAN1,
    'ung00a': LAN1,
    'xg-040g-md': LAN1,
    'xg-040g-tf': LAN1,
    'xg-040g-mf': None,  # Preserve original switch-only AN7583 boot DT
    'xg-140g-tf': (EN8811, 15, 31, 10000, 2000000, None, 'lan1'),
    'xg-140g-tf-s': None,  # Unconfirmed PHY
}


def check(board, dtb):
    def get(*args):
        return subprocess.check_output(['fdtget', *args], text=True).strip()

    def prop(node, key, kind='s'):
        return get('-t', kind, str(dtb), node, key)

    def expect(node, key, expected, kind='s'):
        value = prop(node, key, kind)
        if value != str(expected):
            raise ValueError(f'{node} {key} = {value}, expected {expected}')

    def link(node, key, dest):
        expect(node, key, prop(dest, 'phandle', 'u'), 'u')

    mf = board == 'xg-040g-mf'
    expected = board + ('-ubi' if board.startswith('xg-') else '')
    if prop('/', 'compatible').split()[0].split(',')[-1] != expected:
        raise ValueError(f'unexpected device tree for {board}')
    eth = '/soc/ethernet@1fb50000'
    switch = eth + '/ethernet@1'
    ext = eth + ('/ethernet@3' if mf else '/ethernet@4')
    mdio = '/soc/switch@1fb58000/mdio'
    expect(switch, 'status', 'okay')
    expect(switch, 'phy-mode', 'internal')
    expect(switch, 'reg', 1, 'u')
    expect(eth + '/ethernet@2', 'status', 'disabled')
    expect(ext, 'status', 'disabled')
    expect(ext, 'reg', 3 if mf else 4, 'u')
    if b'u-boot,recovery-ethernet' in dtb.read_bytes() or b'u-boot,firmware-zlib' in dtb.read_bytes():
        raise ValueError('unexpected recovery override or embedded firmware')
    wiring = PORTS[board]
    if not wiring:
        if get('-l', str(dtb), mdio) or b'2500base-x' in dtb.read_bytes():
            raise ValueError('unexpected external PHY or 2500BASE-X declaration')
        print(f'{board}: GDM1 recovery, no external 2500BASE-X node')
        return
    compatible, address, gpio, hold, wait, queue, label = wiring
    phy = mdio + f'/ethernet-phy@{address:x}'
    if get('-l', str(dtb), mdio) != phy.split('/')[-1]:
        raise ValueError('unexpected switch MDIO population')
    expect(phy, 'compatible', compatible)
    expect(phy, 'status', 'disabled')
    expect(phy, 'reg', address, 'u')
    controller = prop('/soc/system-controller@1fbf0200/pinctrl', 'phandle', 'u')
    expect(phy, 'reset-gpios', f'{controller} {gpio} 1', 'u')
    expect(phy, 'reset-assert-us', hold, 'u')
    expect(phy, 'reset-deassert-us', wait, 'u')
    port = ext
    pcs = '/soc/pcs@1fa09000'
    if queue is not None:
        port += f'/ethernet-port@{queue}'
        expect(port, 'reg', queue, 'u')
        expect(port, 'status', 'disabled')
        if queue == 1:
            pcs = '/soc/pcs@1fa07000'
            expect(pcs, 'status', 'disabled')
    link(port, 'pcs' if queue is None else 'pcs-handle', pcs)
    link(port, 'phy-handle', phy)
    expect(port, 'phy-mode', '2500base-x')
    expect(port, 'label', label)
    print(f'{board}: GDM1 recovery, {label} on {port} with {phy} disabled')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', choices=PORTS)
    parser.add_argument('dtb', type=Path)
    args = parser.parse_args()
    try:
        check(args.board, args.dtb)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f'{args.board}: {error}\n')
