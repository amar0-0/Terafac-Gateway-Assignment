# Pin-to-Pin Wiring Table (`TRFC-GW-PI4-01`)

Generated directly from `design.json` for **Raspberry Pi 4 Model B + Waveshare RS485 CAN HAT (B)**.
Official HAT reference: https://www.waveshare.com/wiki/RS485_CAN_HAT_(B)

## 1. Inter-Board & Fieldbus Net Table

| Net ID | Net Name | From Pin / Block | To Pin / Block | Signal / Role |
|---|---|---|---|---|
| `W1` | `VIN_24V_PROT` | J5.1 (VIN+ 24V) | U7.3 (Buck VIN via D2/Fuse) | Power 8-28V DC |
| `W2` | `5V_SYS` | U7 (5V Out) | J1.2,4 (Pi 40-pin 5V) | Regulated 5.0V |
| `W3` | `SPI1_BUS` | J1.35,38,40 (SPI1 BCM 19,20,21) | U3 (SC16IS752 MISO/MOSI/SCLK) | SPI1 RS-485 Bridge Bus |
| `W4` | `SPI1_CE1_RS485` | J1.12 (BCM 18 CE_1) | U3.CS (SC16IS752) | RS-485 Bridge CS |
| `W5` | `RS485_INT_1` | J1.18 (BCM 24 INT_1) | U3.IRQ (SC16IS752) | RS-485 UART Interrupt |
| `W6` | `UART_RS485_ISO` | U3 (TXA/RXA, RTSA) | U8 & U10 (ADUM1201ARZ Isolators) -> U4 (SP3485 DI/RO/DE/RE) | Isolated UART & Direction to RS-485 |
| `W7` | `RS485_BUS` | U4.6,7 (A, B) | J3.1,2 (via D1 TVS) | RS-485 Differential Pair |
| `W8` | `SPI0_CAN_BUS` | J1.19,21,23,24,22 (SPI0 BCM 10,9,11,8,25) | U5 (MCP2515) | CAN Controller SPI0 + INT_0 |
| `W9` | `CAN_BUS` | U5 (TXCAN/RXCAN) -> U9 (ADUM1201ARZ) -> U6.7,6 (CANH, CANL) | J4.1,2 | Isolated CAN Differential Pair |
| `W10` | `ETH_MDI` | U1 (RGMII) | U2 (BCM54213PE) -> J2 (RJ45) | 1000BASE-T Ethernet |
| `W11` | `DBG_UART` | J1.8,10 (BCM 14/15) | J6 (Debug Console) | Linux Serial Console |

## 2. Connector Pinouts (`J1`–`J6`)

### `J1` — 40-Pin Raspberry Pi GPIO Header (`SSQ-120-03-G-D`)
- **Purpose:** Carries 5V power, GND, SPI0 (CAN: BCM 11/10/9/8 + INT 25), SPI1 (RS485: BCM 21/20/19/18 + INT 24), and debug UART.
- **BOM Line:** `BOM-CONN-01 (40-pin 2.54mm Stacking Header)`
- **Nets:** W2 (5V_SYS), W3 (SPI1_BUS), W4 (SPI1_CE1_RS485), W5 (RS485_INT_1), W8 (SPI0_CAN_BUS), W11 (DBG_UART)

| Pin | Signal / Mapping |
|---|---|
| `Pin 1,17` | 3V3 |
| `Pin 2,4` | 5V (Power from HAT J5 or Pi USB-C) |
| `Pin 6,9,14,20,25,30,34,39` | GND |
| `Pin 8` | BCM 14 (UART_TXD0 - Debug Console) |
| `Pin 10` | BCM 15 (UART_RXD0 - Debug Console) |
| `Pin 12` | BCM 18 (SPI1 CE_1 -> SC16IS752 CS) |
| `Pin 18` | BCM 24 (INT_1 <- SC16IS752 IRQ) |
| `Pin 19` | BCM 10 (SPI0 MOSI_0 -> MCP2515 SI) |
| `Pin 21` | BCM 9 (SPI0 MISO_0 <- MCP2515 SO) |
| `Pin 22` | BCM 25 (INT_0 <- MCP2515 INT) |
| `Pin 23` | BCM 11 (SPI0 SCLK_0 -> MCP2515 SCK) |
| `Pin 24` | BCM 8 (SPI0 CE_0 -> MCP2515 CS) |
| `Pin 35` | BCM 19 (SPI1 MISO_1 <- SC16IS752 SO) |
| `Pin 38` | BCM 20 (SPI1 MOSI_1 -> SC16IS752 SI) |
| `Pin 40` | BCM 21 (SPI1 SCLK_1 -> SC16IS752 SCLK) |

### `J2` — RJ45 1000BASE-T Ethernet Port (`RPI4-RJ45-MAG`)
- **Purpose:** Industrial Ethernet interface carrying EtherNet/IP (TCP 44818 / UDP 2222) and Modbus TCP (TCP 502).
- **BOM Line:** `BOM-CONN-02 (Integrated on BRD1 + Cat6 Patch Cable)`
- **Nets:** W10 (ETH_MDI)

| Pin | Signal / Mapping |
|---|---|
| `1` | BI_DA+ (TX+) |
| `2` | BI_DA- (TX-) |
| `3` | BI_DB+ (RX+) |
| `4` | BI_DC+ |
| `5` | BI_DC- |
| `6` | BI_DB- (RX-) |
| `7` | BI_DD+ |
| `8` | BI_DD- |

### `J3` — RS-485 3-Pin Screw Terminal (`1729131`)
- **Purpose:** Isolated RS-485 bus for Modbus RTU (/dev/ttySC0, 115200 8N1, Unit ID 1) with onboard 120-ohm termination jumper.
- **BOM Line:** `BOM-CONN-03 (On BRD2; 3.81mm/5.08mm Screw Terminal)`
- **Nets:** W7 (RS485_BUS), W6 (UART_RS485_ISO)

| Pin | Signal / Mapping |
|---|---|
| `1` | RS485_0_A (D+) |
| `2` | RS485_0_B (D-) |
| `3` | ISO_GND (Shield/Common) |

### `J4` — CAN Bus 2-Pin Screw Terminal (`1729128`)
- **Purpose:** Isolated CAN 2.0B physical port (can0, 120-ohm jumper) reserved for future CANopen extension.
- **BOM Line:** `BOM-CONN-04 (On BRD2; 2-Pin Screw Terminal)`
- **Nets:** W9 (CAN_BUS), W8 (SPI0_CAN_BUS)

| Pin | Signal / Mapping |
|---|---|
| `1` | CAN_H |
| `2` | CAN_L |

### `J5` — 8-28V DC Industrial Power Terminal (`1729128`)
- **Purpose:** 8-28V DC nominal 24V industrial power input feeding onboard buck converter to power HAT and Raspberry Pi.
- **BOM Line:** `BOM-CONN-05 (On BRD2; 2-Pin Power Terminal)`
- **Nets:** W1 (VIN_24V_PROT), W2 (5V_SYS)

| Pin | Signal / Mapping |
|---|---|
| `1` | VIN+ (8-28V DC) |
| `2` | GND_IN (0V) |

### `J6` — USB-C Power & Serial Debug Service Port (`USB-C-RPI4-PWR`)
- **Purpose:** Bench 5V USB-C power & BCM 14/15 serial console / microSD OS image flashing interface.
- **BOM Line:** `BOM-CONN-06 (On BRD1 + USB-UART Debug Cable)`
- **Nets:** W11 (DBG_UART)

| Pin | Signal / Mapping |
|---|---|
| `USB_VBUS` | 5V Bench Supply |
| `BCM14_PIN8` | Console TX (115200 8N1) |
| `BCM15_PIN10` | Console RX (115200 8N1) |
| `SD_SLOT` | microSD Boot / Image Flash Slot |

## 3. Circuit & Layout Details Pending Physical Validation
- `100 ohm` differential pair impedance control on RGMII (`U1`–`U2`) and MDI (`U2`–`J2` RJ45).
- `120 ohm` RS-485 (`J3`) and CAN (`J4`) bus termination & IEC 61000-4-2 / 4-5 ESD/surge testing on `D1`/`D2`.
- Thermal rise of `U7` (8–28V to 5V buck) inside sealed `ENC1` (`CBRPI-DR-4-CLR`) at full Pi 4 CPU + HAT load.
- Exact manufacturer MPNs on Waveshare HAT (B) buck regulator (`U7`), digital isolators (`U8`, `U9`, `U10`), TVS diodes (`D1`, `D2`), and Sheet 2 passives/crystals (`C1`–`C16`, `R1`–`R7`, `F1`, `L1`, `X1`–`X2`) against physical PCB inspection.
