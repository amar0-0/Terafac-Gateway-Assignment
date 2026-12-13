# Raspberry Pi 4 Target Flashing, Setup & Hardware Validation Guide

> **Validation Status:**
> - **Host Python simulation:** Verified on Windows 11 (`Python 3.12.10`)
> - **Target Raspberry Pi 4 deployment archive:** Packaged for Pi 4, **untested on a Raspberry Pi and on Python 3.13** (`dist/terafac-gateway-pi4-arm64.tar.gz`). Any `.pyc` bytecode compiled on the host was built with **Python 3.12** (the archive ships `.py` source files, which Python 3.13 compiles on the Pi).
> - **Target hardware validation:** **Pending hardware unavailable** (no physical Raspberry Pi 4 or Waveshare HAT on hand)

---

## 1. Flash Raspberry Pi OS to microSD (`J6` SD Slot)
1. Download **Raspberry Pi Imager** (`rpi-imager`).
2. Select **Raspberry Pi 4** -> **Raspberry Pi OS Lite (64-bit, Debian Trixie — Python 3.13)**.
3. In Imager OS Customization: enable **SSH**, set hostname `terafac-gw`, username `pi`, and configure static `eth0` IP (e.g., `192.168.1.10/24`) if connecting directly to a PLC/robot LAN.
4. Flash the microSD card and insert it into the Raspberry Pi 4 `J6` microSD slot.

## 2. Copy Package & Enable HAT Overlays (SPI0 CAN + SPI1 RS-485)
From your Windows host, copy the deployment archive to the Pi:
```powershell
scp dist\terafac-gateway-pi4-arm64.tar.gz pi@terafac-gw.local:~/
```

Mount the Waveshare **RS485 CAN HAT (B)** onto the 40-pin GPIO header `J1`, connect `24V DC` (or `8-28V`) to `J5`, and power on. Extract the archive and append `target/pi4/boot_config_snippet.txt` to `/boot/firmware/config.txt`:
```bash
sudo mkdir -p /opt/terafac-gateway /var/lib/terafac-gateway /var/log/terafac-gateway
sudo tar -xzf ~/terafac-gateway-pi4-arm64.tar.gz -C /opt/terafac-gateway
sudo tee -a /boot/firmware/config.txt < /opt/terafac-gateway/target/pi4/boot_config_snippet.txt
sudo reboot
```
Verify kernel device nodes after reboot:
```bash
ls -l /dev/ttySC0 /dev/ttySC1   # SC16IS752 dual RS-485 UARTs (SPI1, IRQ=BCM24)
ip link show can0               # MCP2515 CAN controller (SPI0, INT=BCM25)
```

## 3. Configure Target IPs, Install & Start Service
Edit the target peer IPs inside `/opt/terafac-gateway/design.json` under `config.target_pi4` before starting:
- `enip_scanner_target_ip` (default `"192.168.1.50"`): IP of the remote EtherNet/IP robot/adapter when running `--mode enip_scanner_modbus_tcp`.
- `modbus_tcp_target_host` (default `"127.0.0.1"`): IP of the remote Modbus TCP robot/peripheral when running `--mode enip_adapter_modbus_tcp`.

**Entrypoint & Service Paths:**
- **Entrypoint:** `/opt/terafac-gateway/target/pi4/gateway_service.py`
- **Service Unit:** `terafac-gateway.service` (`target/pi4/terafac-gateway.service`), configured with `WorkingDirectory=/opt/terafac-gateway` and `ExecStart=/opt/terafac-gateway/.venv/bin/python /opt/terafac-gateway/target/pi4/gateway_service.py --mode enip_adapter_modbus_rtu` (all paths match the `/opt/terafac-gateway` install folder).

```bash
cd /opt/terafac-gateway
sudo python3 -m venv .venv
sudo .venv/bin/pip install -r target/pi4/requirements-pi4.txt

# Enable and start systemd service
sudo cp target/pi4/terafac-gateway.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now terafac-gateway

# Check service status and live logs
sudo systemctl status terafac-gateway
sudo journalctl -u terafac-gateway -f
```

## 4. Pending Hardware Validation Tests
- [ ] Verify `/dev/ttySC0` RS-485 auto-direction TX/RX at `115200 8N1` with `120 ohm` jumper enabled on `J3` against a physical Modbus RTU slave.
- [ ] Verify `eth0` EtherNet/IP Class 1 cyclic I/O (TCP `44818` / UDP `2222`) against a physical PLC/robot with `tcpdump` capture.
- [ ] Verify `24V -> 5V` HAT buck thermal stability inside `CBRPI-DR-4-CLR` enclosure under load.
- [ ] Test power-loss / reboot replay protection using `/var/lib/terafac-gateway/gateway_state.json`.
- [ ] Confirm all Python dependencies (`ethernetip2`, `pymodbus`, `websockets`) install and run cleanly on Debian Trixie **Python 3.13** ARM64.
