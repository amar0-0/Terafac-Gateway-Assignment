# Terafac Gateway Web Page Guide (`WEBPAGE_GUIDE.md`)

## 1. Purpose & How to Start
This local web app provides a live **3D digital twin and control dashboard** for the simulated `TRFC-GW-PI4-01` communication gateway (`Raspberry Pi 4 Model B + Waveshare RS485 CAN HAT (B)`). It lets you inspect hardware parts/wiring from `design.json` and trigger real simulated **EtherNet/IP ↔ Modbus TCP/RTU** jobs, link faults, recovery, and gateway restarts over WebSocket.

Start from the repository root:
```powershell
.\.venv\Scripts\python.exe gateway\live_server.py
```
Open **`http://127.0.0.1:8080`** in a browser (WebSocket telemetry runs on **`ws://127.0.0.1:8765`**).

## 2. Screen Layout
- **Top Bar:** Displays the `SIMULATED ON HOST` badge, title (`Terafac Robotics Communication Gateway`), `design.json` subtitle, and live WebSocket status pill (`WS Connected (:8765)` with a green dot when connected, red dot when disconnected).
- **Left Panel (`300 px`):** Four stacked cards — *3D View Controls*, *Live Gateway Setup*, *Send Job / Fault / Recovery*, and *Live Event Stream (WebSocket)*.
- **Center Viewport:** Full-height Three.js 3D assembly showing `ENC1` (DIN base + transparent lid), green `BRD1` (Pi 4), brass standoffs, blue `BRD2` (HAT), ICs, connectors, virtual LEDs, colour-coded wiring tubes, and floating text labels.
- **Right Panel (`360 px`):** Three stacked cards — *Component Inspector*, *All Selectable Items*, and *Unified 16-Word Register Map*.

## 3. Controls Reference
- **3D View Controls:**
  - `Exploded View: OFF` / `ON` — separates enclosure lid, HAT, standoffs, parts, wires, and labels vertically.
  - `Hide Lid` / `Show Lid` — toggles the translucent top cover (`ENC1`).
  - `Labels: ON` / `OFF` — toggles floating 3D labels.
  - `Reset Cam` — returns the camera to `(108, 92, 118)` aiming at `(0, 14, 0)`.
  - `Explode Amount` slider (`0–100`) — smoothly adjusts vertical explode distance and updates the `Exploded View` button text.
  - **Mouse on 3D Canvas:** Left-drag to rotate, scroll wheel to zoom, right-drag to pan, hover to preview `<ref>: <name>`, left-click to select and highlight (cyan glow + yellow bounding box). The transparent lid and text labels never block clicks on inner components.
- **Live Gateway Setup (`#setup-select`):** Switches between the 3 simulated gateway modes (clears runtime state for a fresh start).
- **Send Job / Fault / Recovery:**
  - Inputs: `Job ID` (`1–65535`, default `101`), `Op` (`1: PICK_PLACE`, `2: HOME`, `3: FORCE_FAULT`), `Speed` (`10–1000`, default `300`), `Target X` (`0–5000`, default `1200`).
  - `Send Job` — increments `cmd_seq` and sends the command through the upstream simulated PLC across the gateway.
  - `Drop Link` — stops the simulated downstream robot peer to trigger timeout/loss detection.
  - `Recover` — restarts the simulated downstream robot peer without rebooting `GatewayBridge` (only acts if link was dropped).
  - `Restart GW` — restarts `GatewayBridge` with `reset_state=False` (keeping persisted `last_accepted_seq` in `data/live_gateway_state.json`) to prove non-replay on restart.
  - Latency bar (`Latency: ...`) & **Live Event Stream:** Shows min/avg/max job round-trip latency and the newest 60 WebSocket events (green = normal, red = `link_loss`, `stale_state_changed`, `user_dropped_link`, `modbus_io_error`).

## 4. The Three Gateway Setups
1. **Setup 1 (`setup1`) — ENIP Adapter ↔ Modbus TCP:** Simulated ENIP PLC Scanner → Gateway (`EnipAdapterEndpoint` + `ModbusGatewayClient`) → Simulated Modbus TCP Robot (`127.0.0.1:5502`).
2. **Setup 2 (`setup2`) — ENIP Scanner ↔ Modbus TCP:** Simulated Modbus TCP PLC Client → Gateway (`ModbusGatewayServer` + `EnipScannerEndpoint`) → Simulated ENIP Robot Adapter (`127.0.0.2`).
3. **Setup 3 (`setup3`) — ENIP Adapter ↔ Modbus RTU (`socket://`):** Simulated ENIP PLC Scanner → Gateway (`EnipAdapterEndpoint` + `ModbusGatewayClient` RTU) → Simulated Modbus RTU Robot over `socket://127.0.0.1:15502` (`115200` baud).

## 5. Indicators & Colours
Both the left-panel LED strip (`LED1–LED5`) and the 3D LED spheres above `BRD2` update every `100 ms` from `LiveGatewayRuntime.snapshot()` (dark `#334155` / unlit when OFF or WS disconnected):
- **`LED1` (`PWR` — Green `#22c55e`):** ON whenever the `GatewayBridge` runtime is active.
- **`LED2` (`ENIP` — Blue `#3b82f6`):** ON when EtherNet/IP is connected and `STALE_ENIP` is clear.
- **`LED3` (`MB_TCP` — Cyan `#06b6d4`):** ON when Modbus is connected and not stale in `setup1` or `setup2`.
- **`LED4` (`MB_RTU` — Amber `#f59e0b`):** ON when Modbus is connected and not stale in `setup3`.
- **`LED5` (`FAULT` — Red `#ef4444`):** ON whenever `fault_code != 0` or `stale_flags != 0` (job fault, link loss, stale data, or restart hold).
- **3D Wire Emissive Glow:** `enip` (`W10`), `mb_tcp` (`W11`), and `mb_rtu` (`W3–W7`) wires glow blue/cyan/amber for `350 ms` after recent activity, or **red** while `LED5` (`FAULT`) is active.

## 6. Component Inspector, Item List & 16-Word Register Map
- **All Selectable Items (`37` chips):** `ENC1`, `BRD1`–`BRD2`, `U1`–`U10`, `D1`–`D2`, `J1`–`J6`, `LED1`–`LED5`, and wires `W1`–`W11`. Clicking any chip or 3D mesh opens **Component Inspector** showing Name, status badge (`VERIFIED DOCS`, `REFERENCE / UNVERIFIED`, or `VIRTUAL INDICATOR (NOT ON HAT)`), MPN, Category, BOM Line, Purpose, Notes, Connected Nets, Firmware/OS Config table (where defined), and Pin/Signal table (`pinout`).
- **Unified 16-Word Register Map (`HR 0–15`, changed values flash cyan):**

| HR | Name | Dir | Meaning (`design.json`) | HR | Name | Dir | Meaning (`design.json`) |
|---:|---|---|---|---:|---|---|---|
| `0` | `cmd_seq` | `CMD` | Monotonic sequence (anti-replay) | `8` | `ack_seq` | `STS` | Last acknowledged `cmd_seq` |
| `1` | `job_id` | `CMD` | Job ID (`1..65535`) | `9` | `ack_job_id` | `STS` | Last acknowledged `job_id` |
| `2` | `job_op` | `CMD` | `1=PICK_PLACE`, `2=HOME`, `3=FORCE_FAULT` | `10` | `job_state` | `STS` | Number + label (`0 IDLE`..`4 FAULT`) |
| `3` | `param_speed` | `CMD` | Speed setting (`mm/s`) | `11` | `progress_pct` | `STS` | Progress (`0..100`) |
| `4` | `param_x` | `CMD` | Target X (`0.1 mm`) | `12` | `fault_code` | `STS` | Gateway/job fault code |
| `5` | `param_y` | `CMD` | Target Y (`0.1 mm`) | `13` | `stale_flags` | `STS` | Stale / restart-hold bitmask |
| `6` | `param_z` | `CMD` | Target Z (`0.1 mm`) | `14` | `actual_x` | `STS` | Actual X feedback (`0.1 mm`) |
| `7` | `cmd_heartbeat` | `CMD` | Rolling controller heartbeat | `15` | `status_heartbeat` | `STS` | Rolling device heartbeat |

## 7. Job States, Fault Codes & Stale Flags (`gateway/bridge_core.py`)
- **Job States (`HR 10`):** `0 = JOB_IDLE`, `1 = JOB_ACK`, `2 = JOB_BUSY`, `3 = JOB_COMPLETE`, `4 = JOB_FAULT`.
- **Fault Codes (`HR 12`):** `0 = FAULT_NONE`, `1 = FAULT_ROBOT_JOB`, `2 = FAULT_ENIP_LOSS`, `3 = FAULT_MODBUS_TCP_LOSS`, `4 = FAULT_MODBUS_RTU_LOSS`, `5 = FAULT_STALE_DATA`.
- **Stale Bitmask (`HR 13`):** `1` (`bit 0` = `STALE_ENIP`), `2` (`bit 1` = `STALE_MB_TCP`), `4` (`bit 2` = `STALE_MB_RTU`), `8` (`bit 3` = `STALE_RESTART_HOLD`, set after gateway restart if the controller still presents `last_accepted_seq` until a new `cmd_seq` arrives).

## 8. Quick 2-Minute Demo
1. **3D Inspect:** Click `Exploded View: OFF` (becomes `ON`), rotate/zoom, then click chip `U9` or `J3` to inspect MPN, BOM line, nets, and pinout in the right panel.
2. **Send Job (`setup1`):** Keep defaults (`Job ID 101`, `1: PICK_PLACE`, `Speed 300`, `Target X 1200`) and click `Send Job`. *Expected:* `LED1–LED3` ON, `cmd_seq=1`, `ack_seq=1`, `job_state=3 (COMPLETE)`, `progress_pct=100`, `actual_x=1200`, latency logged.
3. **Force Job Fault:** Set `Op` to `3: FORCE_FAULT` and click `Send Job`. *Expected:* `LED5 (FAULT)` turns red, `job_state=4 (FAULT)`, `fault_code=1`.
4. **Link Drop & Recovery:** Click `Drop Link`. *Expected:* `LED3` turns OFF, `LED5` red, `fault_code` becomes `5` (`stale_flags=2`), `cmd_seq` disarms to `0`. Click `Recover`. *Expected:* `LED3` restores cyan, `LED5` turns OFF, `fault_code=0`, `job_state=0 (IDLE)` — old job does **not** replay.
5. **Restart Non-Replay:** Click `Restart GW`. *Expected:* `[gateway_boot] ... restart_hold_active=true` logs, `stale_flags=8`, `LED5` stays red, and `ack_seq=0` (old job does not re-run).
6. **Switch Setups:** Change dropdown to `Setup 2` and click `Send Job` (`source=modbus_tcp` → `enip`), then `Setup 3` (`LED4` amber, `source=modbus_rtu`).

## 9. Limitations (Simulated, Virtual & Simplified)
- **Simulated host network only:** Runs locally on `127.0.0.1` / `127.0.0.2` and `socket://127.0.0.1:15502` virtual serial (no real Raspberry Pi, RS-485 transceiver, or hardware PLC); both EtherNet/IP ends use `ethernetip2`.
- **Virtual LEDs & schematic passives:** `LED1–LED5` are software telemetry indicators only (not physical HAT LEDs), and discrete passives (`C1–C16`, `R1–R7`, `F1`, `L1`, `X1–X2`) from KiCad Sheet 2 are omitted from the 3D PCB meshes.
- **Simplified 3D & UI form:** Target `Y` (`400`) and `Z` (`200`) have no UI input fields and are hardcoded in `gateway/live_server.py`. `W1`/`W2` (power) and `W8`/`W9` (CAN) wires are static in the 3D scene and do not animate.
