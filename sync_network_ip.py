import os
import sys
import subprocess
import urllib.request
import json
import base64
import time

def get_wsl_ip():
    try:
        out = subprocess.check_output(["wsl", "-d", "kali-linux", "-u", "root", "--", "hostname", "-I"], text=True)
        return out.strip().split()[0]
    except Exception as e:
        print(f"Error getting WSL IP: {e}")
        return None

def get_win_ip():
    try:
        out = subprocess.check_output(["wsl", "-d", "kali-linux", "-u", "root", "--", "ip", "route", "show", "default"], text=True)
        return out.strip().split()[2]
    except Exception as e:
        print(f"Error getting Windows Host IP: {e}")
        return None

def update_awx_hosts(wsl_ip, win_ip):
    auth_header = 'Basic ' + base64.b64encode(b'admin:AdminPassword@123').decode()
    base_url = f"http://{wsl_ip}:30080"
    
    print(f"[*] Checking AWX connection at {base_url}...")
    ready = False
    for attempt in range(15):
        try:
            req = urllib.request.Request(f"{base_url}/api/v2/ping/")
            req.add_header('Authorization', auth_header)
            with urllib.request.urlopen(req, timeout=3) as resp:
                if resp.status == 200:
                    ready = True
                    break
        except Exception:
            time.sleep(2)
            
    if not ready:
        print("[-] AWX not responding yet, skipping host update.")
        return

    # Map host names to their SSH Bridge ports from devices_map.json (fallback to defaults)
    port_map = {
        "router-edge": 2221,
        "router-core": 2223,
        "switch-access": 2222
    }
    map_file = r"d:\Qtmv2\devices_map.json"
    if os.path.exists(map_file):
        try:
            with open(map_file, "r", encoding="utf-8") as mf:
                devs = json.load(mf).get("devices", {})
                port_map = {k: v["ssh_port"] for k, v in devs.items()}
        except Exception as me:
            print(f"[!] Could not read devices_map.json: {me}")

    try:
        req = urllib.request.Request(f"{base_url}/api/v2/inventories/2/hosts/")
        req.add_header('Authorization', auth_header)
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode())
            for h in data.get('results', []):
                hname = h.get('name')
                hid = h.get('id')
                if hname in port_map:
                    port = port_map[hname]
                    vars_str = f"ansible_host: {win_ip}\nansible_port: {port}\nansible_network_os: cisco.ios.ios"
                    patch_req = urllib.request.Request(
                        f"{base_url}/api/v2/hosts/{hid}/",
                        data=json.dumps({"variables": vars_str}).encode("utf-8"),
                        headers={
                            "Authorization": auth_header,
                            "Content-Type": "application/json"
                        },
                        method="PATCH"
                    )
                    with urllib.request.urlopen(patch_req, timeout=5) as p_resp:
                        print(f"[+] AWX Host '{hname}' (ID {hid}) updated with ansible_host: {win_ip}, port: {port}")
    except Exception as e:
        print(f"[-] Error querying or updating AWX hosts: {e}")

def sync_windows_hosts(wsl_ip):
    hosts_path = r"C:\Windows\System32\drivers\etc\hosts"
    target_line = f"{wsl_ip} awx.gitops.local gitea.gitops.local"
    try:
        with open(hosts_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()
    except Exception as e:
        print(f"[-] Could not read Windows hosts file: {e}")
        return

    new_lines = []
    already_synced = False
    for line in lines:
        if "awx.gitops.local" in line or "gitea.gitops.local" in line:
            if line.strip() == target_line:
                already_synced = True
            continue
        new_lines.append(line)

    if already_synced:
        print(f"[+] Fixed domains already synced: awx.gitops.local & gitea.gitops.local -> {wsl_ip}")
        return

    if new_lines and not new_lines[-1].endswith("\n"):
        new_lines[-1] += "\n"
    new_lines.append(target_line + "\n")
    content = "".join(new_lines)

    try:
        with open(hosts_path, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"[+] Updated Windows hosts: {target_line}")
    except PermissionError:
        print("[!] Updating Windows hosts requires Administrator privileges (accept UAC prompt)...")
        ps_script = (
            f"$p = '{hosts_path}'; "
            f"$c = @(Get-Content $p | Where-Object {{ $_ -notmatch 'gitops\\.local' }}); "
            f"$c += '{target_line}'; "
            f"Set-Content -Path $p -Value $c -Encoding ASCII"
        )
        encoded = base64.b64encode(ps_script.encode("utf-16-le")).decode("ascii")
        res = subprocess.run([
            "powershell", "-NoProfile", "-Command",
            f"Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile -ExecutionPolicy Bypass -EncodedCommand {encoded}'"
        ])
        if res.returncode == 0:
            print(f"[+] Synced fixed domains via elevated prompt: {target_line}")
        else:
            print(f"[-] Elevated update canceled or failed. Fallback URLs: http://{wsl_ip}:30080 (AWX), http://{wsl_ip}:30300 (Gitea)")
    except Exception as e:
        print(f"[-] Failed updating Windows hosts: {e}")

if __name__ == "__main__":
    wsl_ip = get_wsl_ip()
    win_ip = get_win_ip()
    print(f"[i] WSL IP: {wsl_ip}")
    print(f"[i] Windows Host IP: {win_ip}")
    if wsl_ip:
        sync_windows_hosts(wsl_ip)
    if wsl_ip and win_ip:
        update_awx_hosts(wsl_ip, win_ip)
