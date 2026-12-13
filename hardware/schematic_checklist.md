# KiCad Schematic Checklist (Generated from `design.json`)

Use this checklist when drawing your KiCad schematics so every Reference Designator, MPN, Pin, and Net matches `design.json`, the BOM, and the 3D viewer.

## Parts & Reference Designators

| Ref | MPN | Board | Category | Verified | Key Nets / Pins |
|---|---|---|---|---|---|
| `U1` | `BCM2711` | `BRD1` | MCU/MPU | True | SPI0_SCLK_0: BCM 11 (Pin 23) -> MCP2515 SCK; SPI0_MOSI_0: BCM 10 (Pin 19) -> MCP2515 SI; SPI0_MISO_0: BCM 9 (Pin 21) -> MCP2515 SO; SPI0_CE_0: BCM 8 / CE0 (Pin 24) -> MCP2515 CS; CAN_INT_0: BCM 25 (Pin 22) <- MCP2515 INT; SPI1_SCLK_1: BCM 21 (Pin 40) -> SC16IS752 SCLK; SPI1_MOSI_1: BCM 20 (Pin 38) -> SC16IS752 SI; SPI1_MISO_1: BCM 19 (Pin 35) -> SC16IS752 SO; SPI1_CE_1: BCM 18 / CE0 (Pin 12) -> SC16IS752 CS; RS485_INT_1: BCM 24 (Pin 18) <- SC16IS752 IRQ; DBG_UART_TXD: BCM 14 (Pin 8); DBG_UART_RXD: BCM 15 (Pin 10) |
| `U2` | `BCM54213PE` | `BRD1` | Ethernet PHY | True | MAC_IF: RGMII to BCM2711; MDI_A..D: 4-pair differential to J2 magnetics; LED_LINK: RJ45 Green LED; LED_ACT: RJ45 Amber LED |
| `U3` | `SC16IS752IPW` | `BRD2` | UART Bridge | True | SCLK_1: BCM 21 (Pin 40); MOSI_1: BCM 20 (Pin 38); MISO_1: BCM 19 (Pin 35); CE_1: BCM 18 (Pin 12); INT_1: BCM 24 (Pin 18); TXA/RXA: To U8 ADuM1201ARZ isolator -> U4 SP3485 DI/RO (UART_RS485_ISO); RTSA: To U10 ADuM1201ARZ isolator -> U4 SP3485 DE/RE (RS485_RTSA -> RS485_DE_RE_ISO) |
| `U4` | `SP3485EN-L/TR` | `BRD2` | RS-485 Transceiver | True | 1_RO: Isolated RXA to SC16IS752; 2_RE_n: From U10 isolator (RS485_DE_RE_ISO) / HAT auto-dir unverified; 3_DE: From U10 isolator (RS485_DE_RE_ISO) / HAT auto-dir unverified; 4_DI: Isolated TXA from SC16IS752; 5_GND: ISO_GND; 6_A: RS485_0_A (Non-inverting) -> J3.1; 7_B: RS485_0_B (Inverting) -> J3.2; 8_VCC: ISO_3V3 |
| `U5` | `MCP2515-I/SO` | `BRD2` | CAN Controller | True | SCLK_0: BCM 11 (Pin 23); MOSI_0: BCM 10 (Pin 19); MISO_0: BCM 9 (Pin 21); CE_0: BCM 8 (Pin 24); INT_0: BCM 25 (Pin 22); TXCAN/RXCAN: To U9 ADuM1201ARZ Digital Isolator -> U6 SN65HVD230 |
| `U6` | `SN65HVD230DR` | `BRD2` | CAN Transceiver | True | 1_D: CAN_TX_ISO (from U9 isolator); 2_GND: ISO_GND; 3_VCC: ISO_3V3; 4_R: CAN_RX_ISO (to U9 isolator); 6_CANL: J4.2 (CANL); 7_CANH: J4.1 (CANH) |
| `U7` | `TPS54302DDCR` | `BRD2` | Power Supply | False | 1_GND: PGND; 2_SW: Switch node to buck inductor; 3_VIN: VIN_8_28V protected rail (after fuse/TVS); 4_FB: Feedback divider (5.0V); 5_EN: Enable; 6_BOOT: Bootstrap 100nF |
| `U8` | `ADUM1201ARZ` | `BRD2` | Galvanic Isolation | False | VDD1/GND1: Pi +3V3 / GND; VIB/VOA: UART_TXA -> / <- UART_RXA (logic side); VDD2/GND2: ISO_3V3 / ISO_GND; VOB/VIA: RS485_DI -> / <- RS485_RO (isolated side) |
| `U9` | `ADUM1201ARZ` | `BRD2` | Galvanic Isolation | False | VDD1/GND1: Pi +3V3 / GND; VIB/VOA: TXCAN -> / <- RXCAN (logic side); VDD2/GND2: ISO_3V3 / ISO_GND; VOB/VIA: CAN_TX_ISO -> / <- CAN_RX_ISO (isolated side) |
| `U10` | `ADUM1201ARZ` | `BRD2` | Galvanic Isolation | False | VDD1/GND1: Pi +3V3 / GND; VIB/VOA: RS485_RTSA -> / VOA NC (logic side); VDD2/GND2: ISO_3V3 / ISO_GND; VOB/VIA: RS485_DE_RE_ISO -> / VIA 10k to ISO_GND |
| `D1` | `SM712-02HTG` | `BRD2` | Protection | False | 1_A: RS485_A; 2_B: RS485_B; 3_GND: ISO_GND |
| `D2` | `SMBJ28A` | `BRD2` | Protection | False | A: GND; K: VIN_24V_PROT |

## Sheet 2 Passives, Fuse, Inductor & Crystals (`proposed_production.kicad_sch`)

| Ref(s) | Qty | Value / Role | BOM Line | MPN / Rating Status |
|---|---:|---|---|---|
| `C1, C4, C7–C16` | 12 | `100 nF` boot & IC decoupling (`U3`–`U10`) | `BOM-CAP-01` | UNVERIFIED (MPN/voltage/price) |
| `C2` | 1 | `1 uF` reset delay cap (`NRST`–`GND`) | `BOM-CAP-02` | UNVERIFIED (MPN/voltage/price) |
| `C3` | 1 | `10 uF` (>=35V) buck input cap (`U7 Cin`) | `BOM-CAP-03` | UNVERIFIED (MPN/voltage/price) |
| `C5, C6` | 2 | `22 uF` (16V) buck output caps (`U7 Cout`) | `BOM-CAP-04` | UNVERIFIED (MPN/voltage/price) |
| `R1` | 1 | `100 kohm` buck feedback top (`5V_SYS`–`BUCK_FB`) | `BOM-RES-01` | UNVERIFIED (MPN/price) |
| `R2` | 1 | `13.3 kohm` buck feedback bottom (`BUCK_FB`–`GND`) | `BOM-RES-02` | UNVERIFIED (MPN/price) |
| `R3, R7` | 2 | `10 kohm` (`NRST` pull-up `R3`, `U10.7` `ISO_GND` pull-down `R7`) | `BOM-RES-03` | UNVERIFIED (MPN/price) |
| `R4, R5` | 2 | `120 ohm` bus termination (`RS485 R4`, `CAN R5`) | `BOM-RES-04` | UNVERIFIED (MPN/price) |
| `R6` | 1 | `0 ohm` jumper (`GND_IN` to `GND`) | `BOM-RES-05` | UNVERIFIED (MPN/price) |
| `F1` | 1 | `2.0A` PTC resettable polyfuse (`VIN_24V_PROT`->`VIN_FUSED`) | `BOM-FUS-01` | UNVERIFIED (MPN/price) |
| `L1` | 1 | `10 uH` buck power inductor (`BUCK_SW`->`5V_SYS`) | `BOM-IND-01` | UNVERIFIED (MPN/price) |
| `X1` | 1 | `16 MHz` CAN crystal (`MCP2515` `CAN_OSC1/2`) | `BOM-XTAL-01` | UNVERIFIED (MPN/load caps/price) |
| `X2` | 1 | UART bridge crystal (`SC16IS752` `SC_XTAL1/2`) | `BOM-XTAL-02` | UNVERIFIED (freq/MPN/load caps/price) |

## Connectors

| Ref | MPN | BOM Line | Nets | Pin Count / Key Pins |
|---|---|---|---|---|
| `J1` | `SSQ-120-03-G-D` | `BOM-CONN-01 (40-pin 2.54mm Stacking Header)` | W2 (5V_SYS), W3 (SPI1_BUS), W4 (SPI1_CE1_RS485), W5 (RS485_INT_1), W8 (SPI0_CAN_BUS), W11 (DBG_UART) | 15 pin entries |
| `J2` | `RPI4-RJ45-MAG` | `BOM-CONN-02 (Integrated on BRD1 + Cat6 Patch Cable)` | W10 (ETH_MDI) | 8 pin entries |
| `J3` | `1729131` | `BOM-CONN-03 (On BRD2; 3.81mm/5.08mm Screw Terminal)` | W7 (RS485_BUS), W6 (UART_RS485_ISO) | 3 pin entries |
| `J4` | `1729128` | `BOM-CONN-04 (On BRD2; 2-Pin Screw Terminal)` | W9 (CAN_BUS), W8 (SPI0_CAN_BUS) | 2 pin entries |
| `J5` | `1729128` | `BOM-CONN-05 (On BRD2; 2-Pin Power Terminal)` | W1 (VIN_24V_PROT), W2 (5V_SYS) | 2 pin entries |
| `J6` | `USB-C-RPI4-PWR` | `BOM-CONN-06 (On BRD1 + USB-UART Debug Cable)` | W11 (DBG_UART) | 4 pin entries |

## Required Global / Hierarchical Net Names

- [ ] **`VIN_24V_PROT`** (`W1`): J5.1 (VIN+ 24V) → U7.3 (Buck VIN via D2/Fuse) (Power 8-28V DC)
- [ ] **`5V_SYS`** (`W2`): U7 (5V Out) → J1.2,4 (Pi 40-pin 5V) (Regulated 5.0V)
- [ ] **`SPI1_BUS`** (`W3`): J1.35,38,40 (SPI1 BCM 19,20,21) → U3 (SC16IS752 MISO/MOSI/SCLK) (SPI1 RS-485 Bridge Bus)
- [ ] **`SPI1_CE1_RS485`** (`W4`): J1.12 (BCM 18 CE_1) → U3.CS (SC16IS752) (RS-485 Bridge CS)
- [ ] **`RS485_INT_1`** (`W5`): J1.18 (BCM 24 INT_1) → U3.IRQ (SC16IS752) (RS-485 UART Interrupt)
- [ ] **`UART_RS485_ISO`** (`W6`): U3 (TXA/RXA, RTSA) → U8 & U10 (ADUM1201ARZ Isolators) -> U4 (SP3485 DI/RO/DE/RE) (Isolated UART & Direction to RS-485)
- [ ] **`RS485_BUS`** (`W7`): U4.6,7 (A, B) → J3.1,2 (via D1 TVS) (RS-485 Differential Pair)
- [ ] **`SPI0_CAN_BUS`** (`W8`): J1.19,21,23,24,22 (SPI0 BCM 10,9,11,8,25) → U5 (MCP2515) (CAN Controller SPI0 + INT_0)
- [ ] **`CAN_BUS`** (`W9`): U5 (TXCAN/RXCAN) -> U9 (ADUM1201ARZ) -> U6.7,6 (CANH, CANL) → J4.1,2 (Isolated CAN Differential Pair)
- [ ] **`ETH_MDI`** (`W10`): U1 (RGMII) → U2 (BCM54213PE) -> J2 (RJ45) (1000BASE-T Ethernet)
- [ ] **`DBG_UART`** (`W11`): J1.8,10 (BCM 14/15) → J6 (Debug Console) (Linux Serial Console)

## Once You Add Your KiCad Files
Place your `.kicad_sch` and `.kicad_pcb` files inside `hardware/kicad/` and run:
```powershell
.\.venv\Scripts\python.exe scripts\check_kicad.py
```
