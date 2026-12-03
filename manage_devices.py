import json
import os
import socket
import subprocess
import sys
import urllib.request
import base64

MAP_FILE = r"d:\Qtmv2\devices_map.json"
HOSTS_INI = r"d:\Qtmv2\hosts.ini"
AUTH_HEADER = "Basic " + base64.b64encode(b"admin:AdminPassword@123").decode()


def get_wsl_ip():
    out = subprocess.check_output(["wsl", "-d", "kali-linux", "-u", "root", "--", "hostname", "-I"], text=True)
    return out.strip().split()[0]


def get_win_ip():
    out = subprocess.check_output(["wsl", "-d", "kali-linux", "-u", "root", "--", "ip", "route", "show", "default"], text=True)
    return out.strip().split()[2]


def awx_req(base_url, path, method="GET", body=None):
    headers = {"Authorization": AUTH_HEADER, "Content-Type": "application/json"}
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(f"{base_url}{path}", data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=8) as resp:
        raw = resp.read()
        return json.loads(raw.decode()) if raw else {}


def load_map():
    with open(MAP_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_map(data):
    with open(MAP_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def is_port_open(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.3)
    try:
        s.connect(("127.0.0.1", port))
        s.close()
        return True
    except Exception:
        return False


def ensure_awx_hosts(base_url, win_ip, devices):
    # Fetch existing groups & hosts in inventory 2
    groups = {g["name"]: g["id"] for g in awx_req(base_url, "/api/v2/inventories/2/groups/")["results"]}
    hosts = {h["name"]: h for h in awx_req(base_url, "/api/v2/inventories/2/hosts/?page_size=100")["results"]}

    for name, cfg in devices.items():
        vars_str = f"ansible_host: {win_ip}\nansible_port: {cfg['ssh_port']}\nansible_network_os: cisco.ios.ios"
        if name not in hosts:
            created = awx_req(base_url, "/api/v2/inventories/2/hosts/", "POST", {
                "name": name,
                "description": f"Pre-configured {cfg['group']} (Telnet {cfg['telnet_port']} -> SSH {cfg['ssh_port']})",
                "enabled": cfg.get("enabled_by_default", False),
                "variables": vars_str,
            })
            hid = created["id"]
            grp_id = groups.get(cfg["group"])
            if grp_id:
                awx_req(base_url, f"/api/v2/groups/{grp_id}/hosts/", "POST", {"id": hid})
            print(f"[+] Created AWX Host '{name}' (ID {hid}, group={cfg['group']}, enabled={cfg.get('enabled_by_default', False)})")
        else:
            hid = hosts[name]["id"]
            awx_req(base_url, f"/api/v2/hosts/{hid}/", "PATCH", {"variables": vars_str})


def set_hosts_enabled(base_url, names, state):
    hosts = {h["name"]: h for h in awx_req(base_url, "/api/v2/inventories/2/hosts/?page_size=100")["results"]}
    for name in names:
        if name not in hosts:
            print(f"[-] Host '{name}' khong ton tai tren AWX. Hay chay: python manage_devices.py sync")
            continue
        hid = hosts[name]["id"]
        awx_req(base_url, f"/api/v2/hosts/{hid}/", "PATCH", {"enabled": state})
        print(f"[+] AWX Host '{name}' -> {'ENABLED (BAT)' if state else 'DISABLED (TAT)'}")
    sync_hosts_ini(base_url)


def sync_hosts_ini(base_url):
    hosts = {h["name"]: h for h in awx_req(base_url, "/api/v2/inventories/2/hosts/?page_size=100")["results"]}
    data = load_map()["devices"]
    win_ip = get_win_ip()
    lines = [
        "# =====================================================================",
        "# DANH SACH THIET BI MANG TRONG PHONG LAB (INVENTORY)",
        "# =====================================================================",
        "",
        "[routers]",
    ]
    for name, cfg in data.items():
        if cfg["group"] == "routers":
            en = hosts.get(name, {}).get("enabled", cfg.get("enabled_by_default", False))
            prefix = "" if en else "# "
            lines.append(f"{prefix}{name:<13} ansible_host={win_ip} ansible_port={cfg['ssh_port']}")
    lines += ["", "[switches]"]
    for name, cfg in data.items():
        if cfg["group"] == "switches":
            en = hosts.get(name, {}).get("enabled", cfg.get("enabled_by_default", False))
            prefix = "" if en else "# "
            lines.append(f"{prefix}{name:<13} ansible_host={win_ip} ansible_port={cfg['ssh_port']}")
    lines += [
        "",
        "[cisco:children]",
        "routers",
        "switches",
        "",
        "[cisco:vars]",
        "ansible_network_os=cisco.ios.ios",
        "ansible_connection=network_cli",
        "ansible_ssh_common_args='-o StrictHostKeyChecking=no'",
        "",
    ]
    with open(HOSTS_INI, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def show_status(base_url, devices):
    hosts = {h["name"]: h for h in awx_req(base_url, "/api/v2/inventories/2/hosts/?page_size=100")["results"]}
    print(f"{'THIET BI':<15} {'NHOM':<10} {'SSH':<6} {'TELNET':<8} {'GNS3 PORT':<12} {'AWX TRANG THAI'}")
    print("-" * 70)
    for name, cfg in devices.items():
        t_open = "OPEN" if is_port_open(cfg["telnet_port"]) else "CLOSED"
        awx_en = "ENABLED" if hosts.get(name, {}).get("enabled") else "disabled"
        print(f"{name:<15} {cfg['group']:<10} {cfg['ssh_port']:<6} {cfg['telnet_port']:<8} {t_open:<12} {awx_en}")


def main():
    if len(sys.argv) < 2:
        print("Cach dung:")
        print("  python manage_devices.py status                  - Xem trang thai tat ca thiet bi & cong GNS3")
        print("  python manage_devices.py sync                    - Tao & dong bo danh sach du phong len AWX")
        print("  python manage_devices.py auto                    - Tu dong BAT cac thiet bi dang mo tren GNS3")
        print("  python manage_devices.py enable router-1 sw...   - Bat thu cong cac thiet bi chi dinh")
        print("  python manage_devices.py disable router-1 sw...  - Tat cac thiet bi khong dung")
        print("  python manage_devices.py map router-1 5004       - Doi cong Telnet GNS3 cho router-1")
        return

    cmd = sys.argv[1].lower()
    data = load_map()
    devices = data["devices"]

    if cmd == "map" and len(sys.argv) == 4:
        name, tport = sys.argv[2], int(sys.argv[3])
        if name not in devices:
            print(f"[-] Khong tim thay '{name}' trong devices_map.json")
            return
        devices[name]["telnet_port"] = tport
        save_map(data)
        print(f"[+] Da doi {name} -> Telnet port {tport}. Hay khoi dong lai cisco_bridge.py!")
        return

    wsl_ip = get_wsl_ip()
    win_ip = get_win_ip()
    base_url = f"http://{wsl_ip}:30080"

    if cmd == "sync":
        ensure_awx_hosts(base_url, win_ip, devices)
        sync_hosts_ini(base_url)
        show_status(base_url, devices)
    elif cmd == "status":
        show_status(base_url, devices)
    elif cmd == "enable":
        ensure_awx_hosts(base_url, win_ip, devices)
        set_hosts_enabled(base_url, sys.argv[2:], True)
    elif cmd == "disable":
        ensure_awx_hosts(base_url, win_ip, devices)
        set_hosts_enabled(base_url, sys.argv[2:], False)
    elif cmd == "auto":
        ensure_awx_hosts(base_url, win_ip, devices)
        on_list = [n for n, c in devices.items() if is_port_open(c["telnet_port"])]
        off_list = [n for n, c in devices.items() if not is_port_open(c["telnet_port"])]
        if on_list:
            set_hosts_enabled(base_url, on_list, True)
        if off_list:
            set_hosts_enabled(base_url, off_list, False)
        print("[+] Da tu dong khop AWX Inventory voi cac thiet bi dang chay trong GNS3!")
        show_status(base_url, devices)
    else:
        print("[-] Lenh khong hop le.")


if __name__ == "__main__":
    main()
