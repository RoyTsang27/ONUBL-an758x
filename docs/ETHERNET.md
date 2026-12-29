# AN758x Ethernet wiring

Every bootloader uses the GDM1 internal switch for recovery. A disabled
2500BASE-X device-tree node records the panel wiring without activating the
external PHY, changing the boot port or embedding firmware. A working Linux
port needs support in the installed system's own device tree and drivers.
These checks do not establish link negotiation on physical hardware.

| Target | Dedicated 2.5 GbE panel jack | Board wiring | U-Boot control tree |
| --- | --- | --- | --- |
| [HG5382A][5382] | LAN1 | GDM4, GPY211, MDIO 7, GPIO34 | Disabled |
| [HG5585F CT][ct] | LAN1 | GDM4, GPY211C, MDIO 7, GPIO34 | Disabled |
| [HG5585F CU][cu] | None in the reference | Internal PHYs 1–4 | Switch only |
| [HM2004-DU][hm] | LAN1 | GDM4 NBQ0, Ethernet SerDes, EN8811H, MDIO 15, GPIO31 | Disabled. NBQ1 is FTTR |
| [XG2010G][xg] | LAN3 | GDM4 NBQ1, USB1 SerDes, EN8811H, MDIO 15, GPIO31 | Disabled. LAN1 and LAN2 use 10 GbE paths |
| [XR1710G][xr] | No dedicated 2500BASE-X jack | External WAN and LAN2 use USXGMII | Switch only |
| [ZN504XG-D][zn] | LAN1 | GDM4, EN8811H, MDIO 15, GPIO31 | Disabled |
| [ZN515XG-D][zn] | LAN1 | GDM4, EN8811H, MDIO 15, GPIO31 | Disabled |
| [UNG00A][ung] | LAN1 | GDM4, EN8811H, MDIO 15, GPIO31 | Disabled |
| [XG-040G-MD][md] | LAN1 | GDM4, EN8811H, MDIO 15, GPIO31 | Disabled |
| [XG-040G-TF][tf] | LAN1 | Inherits MD wiring in PonWrt | Disabled |
| [XG-040G-MF][mf] | LAN1 | GDM3, EN8811H, MDIO0 address 15, GPIO34 | [Original switch-only configuration](XG-040G-MF.md) |
| [XG-140G-TF][140] | LAN1, provisional | Shared PCB reference suggests GDM4, EN8811H, MDIO 15, GPIO31 | Disabled, experimental |
| [XG-140G-TF-S](XG-140G-TF.md) | Unconfirmed | No reliable PHY ID, bus or GPIO assignment | Switch only |

Reset GPIOs listed above are active low. The board sources linked in the
table describe physical wiring. The XG-140G-TF reference is an unmerged
contribution and does not establish TF-S pin compatibility.

The build runs [the port check](../scripts/check-an758x-ports.py) on each
compiled U-Boot DTB. It checks board identity, active recovery MAC, disabled
external paths, PCS and PHY references, bus addresses, GPIOs, reset times
and labels. The MF also has preloader, FIP and flash-layout checks.

[5382]: https://github.com/pbs05/ponwrt/blob/c2dec6dfb81255ba739eec13f186573318316fb8/target/linux/airoha/dts/an7581-fiberhome-hg5382a.dts
[ct]: https://github.com/pbs05/ponwrt/blob/c2dec6dfb81255ba739eec13f186573318316fb8/target/linux/airoha/dts/an7581-fiberhome-hg5585f-ct-common.dtsi
[cu]: https://github.com/pbs05/ponwrt/blob/c2dec6dfb81255ba739eec13f186573318316fb8/target/linux/airoha/dts/an7581-fiberhome-hg5585f-cu-common.dtsi
[hm]: https://github.com/pbs05/ponwrt/blob/c2dec6dfb81255ba739eec13f186573318316fb8/target/linux/airoha/dts/an7581-h3c-hm2004-du.dts
[xg]: https://github.com/pbs05/ponwrt/blob/c2dec6dfb81255ba739eec13f186573318316fb8/target/linux/airoha/dts/an7581-gemtek-xg2010g.dts
[xr]: https://github.com/openwrt/openwrt/blob/00b7606518cb73f4d8a68eec047efce71434f0d8/target/linux/airoha/dts/an7581-gemtek-common.dtsi
[zn]: https://github.com/pbs05/ponwrt/blob/c2dec6dfb81255ba739eec13f186573318316fb8/target/linux/airoha/dts/an7581-znxt-zn50xg-d-common.dtsi
[ung]: https://github.com/pbs05/ponwrt/blob/c2dec6dfb81255ba739eec13f186573318316fb8/target/linux/airoha/dts/an7581-unionman-ung00a.dts
[md]: https://github.com/openwrt/openwrt/blob/00b7606518cb73f4d8a68eec047efce71434f0d8/target/linux/airoha/dts/an7581-nokia_xg-040g-md-common.dtsi
[tf]: https://github.com/pbs05/ponwrt/blob/c2dec6dfb81255ba739eec13f186573318316fb8/target/linux/airoha/dts/an7581-nokia_xg-040g-tf-common.dtsi
[mf]: https://github.com/openwrt/openwrt/blob/00b7606518cb73f4d8a68eec047efce71434f0d8/target/linux/airoha/dts/an7583-nokia_xg-040g-mf-common.dtsi
[140]: https://github.com/openwrt/openwrt/pull/20486
