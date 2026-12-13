# Terafac Robotics Communication Gateway (`TRFC-GW-PI4-01`)

Prototype industrial protocol gateway bridging **EtherNet/IP ↔ Modbus TCP** and **Modbus RTU**, built around a single source of truth ([`design.json`](design.json)) targeting **Raspberry Pi 4 Model B + Waveshare RS485 CAN HAT (B)** inside a **CamdenBoss `CBRPI-DR-4-CLR`** DIN-rail enclosure.

---

## Setup (Windows)

`ethernetip2` requires **Python 3.12+**. From the repository root:

```powershell
# 1. Install Python 3.12 if not already installed
winget install Python.Python.3.12

# 2. Create a Python 3.12 virtual environment and install pinned dependencies
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. Validate design.json and run the 7 automated tests
.\.venv\Scripts\python.exe scripts\validate_design.py
.\.venv\Scripts\pytest.exe -v tests\test_gateway.py
```

---

## Demo Walkthrough (Simulated on Host)

```powershell
# Run bidirectional Setup 1, Setup 2, and Modbus RTU virtual-serial demos (writes logs/demo_report.json)
.\.venv\Scripts\python.exe sim\run_demos.py

# Run 105-job latency benchmark per setup (writes logs/latency_benchmark.json)
.\.venv\Scripts\python.exe scripts\benchmark_latency.py

# Launch live 3D Three.js Web App + WebSocket gateway
.\.venv\Scripts\python.exe gateway\live_server.py
# Open http://127.0.0.1:8080 in a browser (rotate, zoom, exploded view, click parts, send jobs, drop/recover link)
```

---

## Run on Raspberry Pi (Untested on Hardware)

> **Untested on a Raspberry Pi and on Python 3.13.** Host tests ran on Python 3.12.10, and any `.pyc` bytecode generated on the host was built with Python 3.12 (the tar archive ships `.py` source files, which Python 3.13 compiles on first run). Full guide: [`target/pi4/FLASH_AND_DEPLOY.md`](target/pi4/FLASH_AND_DEPLOY.md).

1. **Build package on Windows host:**
   ```powershell
   .\.venv\Scripts\python.exe target\pi4\build_package.py
   ```
   Produces `dist/terafac-gateway-pi4-arm64.tar.gz` and `dist/SHA256SUMS.txt`.
2. **Flash OS:** Use **Raspberry Pi Imager** to flash **Raspberry Pi OS Lite (64-bit, Debian Trixie — Python 3.13)** onto a microSD card (enable SSH, set hostname `terafac-gw`) and insert into `J6`.
3. **Copy package to Pi 4 from Windows:**
   ```powershell
   scp dist\terafac-gateway-pi4-arm64.tar.gz pi@terafac-gw.local:~/
   ```
4. **Configure target IPs & overlays on Pi 4:**
   Extract to `/opt/terafac-gateway`, edit `config.target_pi4` in `/opt/terafac-gateway/design.json` (`enip_scanner_target_ip` for `--mode enip_scanner_modbus_tcp`, `modbus_tcp_target_host` for `--mode enip_adapter_modbus_tcp`), append `target/pi4/boot_config_snippet.txt` to `/boot/firmware/config.txt`, and reboot (`can0` on `SPI0`, `/dev/ttySC0` on `SPI1`).
5. **Install & start service (`terafac-gateway.service`, entrypoint `target/pi4/gateway_service.py`):**
   *(Service file paths verified against `/opt/terafac-gateway`: `WorkingDirectory=/opt/terafac-gateway`, `ExecStart=/opt/terafac-gateway/.venv/bin/python /opt/terafac-gateway/target/pi4/gateway_service.py --mode enip_adapter_modbus_rtu`.)*
   ```bash
   sudo mkdir -p /opt/terafac-gateway /var/lib/terafac-gateway /var/log/terafac-gateway
   sudo tar -xzf ~/terafac-gateway-pi4-arm64.tar.gz -C /opt/terafac-gateway
   cd /opt/terafac-gateway && sudo python3 -m venv .venv && sudo .venv/bin/pip install -r target/pi4/requirements-pi4.txt
   sudo cp target/pi4/terafac-gateway.service /etc/systemd/system/
   sudo systemctl daemon-reload && sudo systemctl enable --now terafac-gateway
   sudo systemctl status terafac-gateway
   sudo journalctl -u terafac-gateway -f
   ```

---

## 1. Validation Status Summary

| Area | Status | Notes |
|---|---|---|
| Core Bridge, Replay Guard, Fault/Recovery | **Simulated on host** | 7/7 `pytest` tests passing (`tests/test_gateway.py`) |
| Editable KiCad 10 Schematic (`hardware/kicad/`) | **AI-generated, partial, not validated, PCB not routed** | 2 sheets (`TRFC-GW-PI4-01.kicad_sch` Prototype + `proposed_production.kicad_sch`), PDF (`TRFC-GW-PI4-01.pdf`), `kicad-cli` ERC (`0` errors, `5` warnings), `check_kicad.py` passed (`2 schematic(s), 0 PCB(s)`) |
| 105-Job Bidirectional & RTU Benchmarks | **Simulated on host** | 315 total jobs, `0` failures, `0` timeouts, `0` IO errors |
| Interactive 3D Three.js Digital Twin | **Simulated on host** | HTML/CSS/JS + Three.js r170 driven by live WebSocket (`gateway/live_server.py`) |
| Power / Reset / RS-485 Circuit Sims | **Simulated (`ngspice-46`)** | Run via KiCad's `ngspice.dll` (`hardware/sim/spice_summary.json`). `D2` (`SMBJ28A`) is a `1 MΩ` resistor placeholder; surge clamping is NOT simulated. |
| BOM & Cost Summary ([`bom/`](bom/)) | **Synced with KiCad Sheet 2** | **Prototype:** `INR 27,413.72`; **Partial Production (@100u):** `INR 24,858.90` (*seller prices plus converted estimates, GST basis varies, unpriced items excluded*). Sheet 2 adds `BOM-IC-08` `U8, U9, U10` Qty `3`, itemized `UNVERIFIED` passives (`C1`–`C16`, `R1`–`R7`, `F1`, `L1`, `X1`–`X2`), `CBL4`/`WIR1`, and Pi 4 4GB `$75` (Tom's Hardware, Oct 2026) |
| Target Runtime & Pi 4 Package | **Packaged for Pi 4, untested on target** | Source archive `dist/terafac-gateway-pi4-arm64.tar.gz` + SHA-256 (not executed on Pi 4) |
| Physical Board / Fieldbus Bench Tests | **Pending hardware unavailable** | Listed in [`target/pi4/FLASH_AND_DEPLOY.md`](target/pi4/FLASH_AND_DEPLOY.md) & [`hardware/wiring_table.md`](hardware/wiring_table.md) |

---

## 2. Protocol Stack & Role Verification

| Protocol | Stack Used | Roles Supported & Verified | Transport |
|---|---|---|---|
| **EtherNet/IP** | `ethernetip2 1.1.2.1` | **Adapter/Device** (`EtherNetIPAdapter`, Class 1 cyclic UDP 2222 + TCP 44818) & **Scanner/Controller** (`EtherNetIP` + `ForwardOpen` Class 1 cyclic I/O) | Ethernet (`127.0.0.2` sim / `eth0` target) |
| **Modbus TCP** | `pymodbus 3.16.3` | **Client/Master** (`AsyncModbusTcpClient`) & **Server/Slave** (`ModbusTcpServer`) | TCP (`5502` sim / `502` target) |
| **Modbus RTU** | `pymodbus 3.16.3` + `pyserial 3.5` | **Client/Master** & **Server/Slave** (`FramerType.RTU`, CRC-16, 115200 8N1, Unit ID 1) | `socket://127.0.0.1:15502` (sim) / `/dev/ttySC0` (target) |

---

## 3. Latest Measured Delay & Benchmark Findings

From [`logs/latency_benchmark.json`](logs/latency_benchmark.json) (`105` jobs per setup using `time.perf_counter_ns()`):

| Setup | Job Originator → Destination | Jobs | Failures | Timeouts | IO Errors | Min (ms) | Avg (ms) | p95 (ms) | Max (ms) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Setup 1 (`ENIP Adapter ↔ Modbus TCP`) | ENIP PLC → GW → Modbus TCP Robot | 105 | 0 | 0 | 0 | 4.032 | 11.952 | 17.283 | 38.179 |
| Setup 2 (`ENIP Scanner ↔ Modbus TCP`) | Modbus TCP PLC → GW → ENIP Robot | 105 | 0 | 0 | 0 | 32.685 | 61.020 | 80.621 | 94.456 |
| Setup 3 (`ENIP Adapter ↔ Modbus RTU`) | ENIP PLC → GW → Modbus RTU (`socket://`) | 105 | 0 | 0 | 0 | 4.482 | 7.396 | 15.270 | 46.620 |

- **Why Setup 2 averages ~61.0 ms (up to 94.5 ms):** On the downstream side, `EnipScannerEndpoint` ↔ `SimulatedEnipRobotAdapter` uses asynchronous Class 1 cyclic UDP I/O in both directions (`O→T` RPI + `T→O` RPI) plus 20 ms gateway and 15 ms adapter polling ticks; worst-case phase alignment sums ~2× RPI + polling ticks. Setups 1 and 3 use synchronous Modbus request/response immediately upon command change.
- **Earlier teardown warning root cause (resolved):** The `"Cancel send, because not connected!"`, `"Failed to connect"`, and `"No response received after 1 retries"` messages observed in the initial benchmark run happened **only during shutdown**, because `robot.stop()` closed the Modbus server before `ModbusGatewayClient` exited its in-flight poll. Reordering teardown to stop `ModbusGatewayClient` before `robot.stop()` and silencing `pymodbus` debug frame logging (`Log.setLevel(logging.CRITICAL)`) eliminated them completely (`0` failures, `0` timeouts, `0` IO errors across all 315 jobs).

---

## 4. Known Limitations & Reused Components

1. **Virtual Serial (`socket://`) in Simulation:** Modbus RTU runs real CRC-16 ADUs over `pyserial`'s `socket://127.0.0.1:15502` link on the host instead of `/dev/ttySC0`. Physical 115200 bps UART serialization and RS-485 transceiver turnaround are unverified until hardware testing.
2. **Both EtherNet/IP Ends Use `ethernetip2`:** Both the gateway and simulated EtherNet/IP peers use `ethernetip2 1.1.2.1`. Cross-vendor interoperability against an independent EtherNet/IP stack (`OpENer`, `cpppo`, or a physical Rockwell/Omron PLC) is pending.
3. **Reference-Equivalent Carrier BOM Items & Virtual Indicators:** `U7` (`TPS54302DDCR`), `U8`–`U10` (`ADUM1201ARZ`, Qty 3), `D1` (`SM712-02HTG`), and `D2` (`SMBJ28A`) are discrete reference equivalents for the Waveshare HAT (B) integrated power/isolation/TVS blocks; exact Waveshare PCB sub-IC MPNs, discrete passives/fuse/inductor/crystals (`C1`–`C16`, `R1`–`R7`, `F1`, `L1`, `X1`–`X2`), `CBL4`/`WIR1` harness parts, and custom PCB/CNC quotes (`BOM-PCB-01`, `BOM-ENC-MOD`) remain unverified/unquoted. `LED1`–`LED5` are **virtual WebSocket telemetry indicators only** (not physical LEDs on the Waveshare HAT and excluded from the hardware BOM).
4. **Placeholder TVS in SPICE:** In `hardware/sim/power_24v_to_5v_3v3.cir`, `D2` (`SMBJ28A`) is a `1 MΩ` resistor placeholder (`Rclamp`); transient surge clamping is **not** simulated.
5. **KiCad Schematic Status & Unverified Pins/Circuits:** The editable KiCad 10 schematic in [`hardware/kicad/`](hardware/kicad/) is **AI-generated, partial, not validated, and the PCB is not routed (`0 PCB(s)`)**. On Sheet 2 (`Proposed, not validated`), `U8` (RS-485 TX/RX), `U10` (RS-485 `RTSA`→`DE`/`~RE`), and `U9` (CAN `TXCAN`/`RXCAN`) provide full `GND`↔`ISO_GND` isolation with `U7` `Cin`/`Cout` and `100 nF` IC decoupling caps; items that cannot be verified from datasheets/KiCad libraries without inspecting the physical Waveshare HAT (B) PCB remain marked `UNVERIFIED`: (a) exact `+3V3` LDO and `+3V3_ISO` isolated DC-DC converter MPNs, (b) `SC16IS752IPW` crystal (`X2`) frequency and HAT auto-direction circuit on `~RTSA`/`DE`/`~RE`, and (c) exact capacitor/resistor/fuse/inductor MPNs and voltage ratings.
6. **Reused Open-Source / Vendor Designs:** `ethernetip2`, `pymodbus`, `pyserial`, `websockets`, `Three.js` (r170), KiCad `ngspice.dll`, KiCad 10 official symbol libraries, and the [Waveshare RS485 CAN HAT (B)](https://www.waveshare.com/wiki/RS485_CAN_HAT_(B)) hardware design ([Schematic PDF](https://files.waveshare.com/upload/c/cb/RS485-CAN-HAT-B-schematic.pdf)). Implemented in-house: unified `design.json` schema, `GatewayBridge` state machine with disk-persisted replay protection (`last_accepted_seq`), stale/link-loss fault isolation, bidirectional endpoints, live 3D digital twin, BOM, circuit diagrams, KiCad schematic files, SPICE sims, and Pi 4 packaging.

---

## 5. Future Protocol Extensibility (PROFINET, EtherCAT, CANopen)

`GatewayBridge` (`gateway/bridge_core.py`) decouples **protocol transport drivers** from the **canonical 16-word command/status image** (`cmd_seq`, `job_id`, `job_op`, `params`, `ack_seq`, `job_state`, `fault_code`, `stale_flags`). Adding new fieldbuses requires implementing only a new endpoint adapter that reads `get_forwarded_command_words()` / calls `update_command_from_upstream()` and `update_status_from_downstream()`:
- **CANopen:** Hardware is already present on `BRD2` (`U5 MCP2515` on `SPI0` + `U6 SN65HVD230` on `J4`, Linux SocketCAN `can0`). Add a `canopen` Python adapter mapping RPDO1/TPDO1 (8 bytes + heartbeat/NMT) to the 16-word `GatewayBridge` image.
- **PROFINET (RT / Device):** On Raspberry Pi 4 `eth0` (with PREEMPT_RT kernel patch for deterministic cycle jitter), integrate an open-source C PROFINET IO Device stack (e.g., `p-net`) exposed via shared memory or UNIX socket to `GatewayBridge` cyclic slots.
- **EtherCAT:** Because Pi 4's `BCM54213PE` MAC lacks a hardware EtherCAT ESC for Slave/SubDevice mode, add an SPI **EtherCAT Slave Controller** (e.g., Microchip `LAN9252` on an SPI expansion board) for SubDevice mode, or run **SOEM / IgH EtherCAT Master** on `eth0` (with RT kernel) for MainDevice/Master mode bridged to `GatewayBridge`.

---

## 6. Repository Map

- **Single Source of Truth:** [`design.json`](design.json) (`scripts/validate_design.py`)
- **Gateway Core & Endpoints:** [`gateway/`](gateway/) (`bridge_core.py`, `enip_endpoint.py`, `modbus_endpoint.py`, `live_server.py`)
- **Simulators & Tests:** [`sim/endpoints.py`](sim/endpoints.py), [`sim/run_demos.py`](sim/run_demos.py), [`tests/test_gateway.py`](tests/test_gateway.py), [`scripts/benchmark_latency.py`](scripts/benchmark_latency.py)
- **3D Viewer:** [`web/`](web/) (`index.html`, `styles.css`, `app.js`, local `web/vendor/` Three.js)
- **BOM:** [`bom/Terafac_Gateway_BOM.xlsx`](bom/Terafac_Gateway_BOM.xlsx) (`Prototype_BOM` `INR 27,413.72`, partial `Production_BOM_100u` `INR 24,858.90` — *seller prices plus converted estimates, GST basis varies, unpriced items excluded*; `Cost_Summary`), [`bom/Prototype_BOM.csv`](bom/Prototype_BOM.csv), [`bom/Production_BOM_100u.csv`](bom/Production_BOM_100u.csv)
- **Hardware Docs, KiCad, Diagrams & SPICE:** [`hardware/kicad/TRFC-GW-PI4-01.kicad_sch`](hardware/kicad/TRFC-GW-PI4-01.kicad_sch) (Sheet 1 `Prototype`), [`hardware/kicad/proposed_production.kicad_sch`](hardware/kicad/proposed_production.kicad_sch) (Sheet 2 `Proposed, not validated`), [`hardware/kicad/TRFC-GW-PI4-01.pdf`](hardware/kicad/TRFC-GW-PI4-01.pdf), [`hardware/kicad/erc_report.rpt`](hardware/kicad/erc_report.rpt), [`hardware/wiring_table.md`](hardware/wiring_table.md), [`hardware/wiring_diagram.svg`](hardware/wiring_diagram.svg), [`hardware/placement_drawing.svg`](hardware/placement_drawing.svg), [`hardware/schematic_checklist.md`](hardware/schematic_checklist.md), [`hardware/circuits/`](hardware/circuits/) (SVG + PNG), [`hardware/sim/`](hardware/sim/) (`ngspice` netlists, CSVs, SVGs), [`scripts/check_kicad.py`](scripts/check_kicad.py)
- **Target Deployment & Flashing:** [`target/pi4/`](target/pi4/) (`gateway_service.py`, `terafac-gateway.service`, `boot_config_snippet.txt`, [`FLASH_AND_DEPLOY.md`](target/pi4/FLASH_AND_DEPLOY.md), `build_package.py`) and [`dist/terafac-gateway-pi4-arm64.tar.gz`](dist/terafac-gateway-pi4-arm64.tar.gz)

---

## Optional: Regenerate Generated Artifacts

> **Warning:** Running `scripts\generate_bom.py` will **overwrite** `bom/Terafac_Gateway_BOM.xlsx` and its CSV exports, discarding any manual price or link edits made directly in Excel.

```powershell
.\.venv\Scripts\python.exe scripts\generate_bom.py             # Overwrites BOM spreadsheet & CSVs
.\.venv\Scripts\python.exe scripts\generate_kicad_prep.py      # Regenerates wiring/placement/checklist
.\.venv\Scripts\python.exe scripts\generate_circuit_diagrams.py # Regenerates hardware/circuits/ SVG + PNG
.\.venv\Scripts\python.exe scripts\run_spice_sims.py           # Re-runs KiCad ngspice.dll simulations
.\.venv\Scripts\python.exe target\pi4\build_package.py         # Rebuilds dist/ package & SHA256SUMS.txt
```
