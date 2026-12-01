@echo off
chcp 65001 >nul
title KHOI DONG HE THONG GITOPS CISCO - GITHUB & GITEA LOCAL
cls
echo ======================================================================
echo    HE THONG TU DONG HOA CAU HINH MANG (IaC) GITOPS - DUAL PIPELINE
echo ======================================================================
echo.

echo [1/5] Khoi dong WSL2 (Kali) & Kubernetes K3s (AWX + Gitea)...
wsl -d kali-linux -u root -- systemctl start k3s
start "WSL2 K3s KeepAlive (Khong dong cua so nay)" /min wsl -d kali-linux -u root -- sleep infinity
timeout /t 5 >nul

echo [2/5] Khoi dong Cisco SSH Bridge (Port 2221: Edge, 2223: Core, 2222: Switch)...
start "Cisco SSH Bridge (Port 2221-Edge, 2223-Core, 2222-Switch)" cmd /k "cd /d d:\Qtmv2 && python cisco_bridge.py"

echo [3/5] Bat Tailscale Funnel (Ten mien Public CO DINH thay cho Cloudflare)...
wsl -d kali-linux -u root -- tailscale funnel --bg http://10.43.248.169:80

echo [4/5] Dong bo IP mang & Ten mien co dinh (awx.gitops.local / gitea.gitops.local)...
python d:\Qtmv2\sync_network_ip.py

for /f "tokens=1" %%i in ('wsl -d kali-linux -u root -- hostname -I') do set CURRENT_WSL_IP=%%i

echo [5/5] Mo phong Lab GNS3 (Lab-GitOps-Cisco)...
if exist "C:\Program Files\GNS3\gns3.exe" (
    start "" "C:\Program Files\GNS3\gns3.exe" "C:\Users\TechCare\GNS3\projects\Lab-GitOps-Cisco\Lab-GitOps-Cisco.gns3"
) else (
    echo [!] Khong tim thay GNS3 tai C:\Program Files\GNS3\gns3.exe. Hay mo GNS3 thu cong.
)

echo [*] Dang cho AWX va Gitea khoi dong xong (khoang 15-40 giay)...
python -c "import time, urllib.request
for i in range(25):
    try:
        s1 = urllib.request.urlopen('http://awx.gitops.local/api/v2/ping/', timeout=2).status
        s2 = urllib.request.urlopen('http://gitea.gitops.local/api/v1/version', timeout=2).status
        if s1 == 200 and s2 == 200:
            print('[+] AWX va Gitea da san sang!')
            break
    except Exception:
        print(f'    Dang cho dich vu san sang ({i+1}/25)...')
        time.sleep(3)
"

echo Mo trinh duyet truy cap AWX & Gitea Local...
start http://awx.gitops.local
start http://gitea.gitops.local

echo.
echo ======================================================================
echo                       KHOI DONG HOAN TAT (DUAL GITOPS)!
echo ======================================================================
echo 1. AWX Web UI     : http://awx.gitops.local (hoac http://%CURRENT_WSL_IP%:30080)
echo    - Dang nhap    : admin / AdminPassword@123
echo 2. Gitea Local    : http://gitea.gitops.local (hoac http://%CURRENT_WSL_IP%:30300)
echo    - Dang nhap    : gitops / AdminPassword@123
echo 3. Public URL Co Dinh (Tailscale Funnel - Khong bao gio doi):
echo    - https://desktop-8tfgqj5.taild1595c.ts.net
echo    - GitHub Webhook URL:
echo      https://desktop-8tfgqj5.taild1595c.ts.net/api/v2/job_templates/10/github/
echo 4. Hai che do GitOps:
echo    - Online (GitHub) : git push origin main -> Template 10 (Deploy-Cisco-Network)
echo    - Offline (Local) : git push local main  -> Template 13 (Deploy-Cisco-Network-Local)
echo ======================================================================
echo Giu cac cua so CMD dang chay trong suot buoi demo!
echo.
pause
