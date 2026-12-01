@echo off
chcp 65001 >nul
title KHOI DONG HE THONG GITOPS CISCO - GITEA & AWX (100%% LOCAL)
cls
echo ======================================================================
echo    HE THONG TU DONG HOA CAU HINH MANG (IaC) GITOPS - 100%% LOCAL
echo ======================================================================
echo.

echo [1/5] Khoi dong WSL2 (Kali) & Kubernetes K3s (AWX + Gitea)...
start "WSL2 K3s KeepAlive (Khong dong cua so nay)" /min cmd /c "wsl -d kali-linux -u root -- sh -c 'systemctl start k3s && sleep infinity'"
timeout /t 5 >nul

echo [2/5] Khoi dong Cisco SSH Bridge (Port 2221: Edge, 2223: Core, 2222: Switch)...
start "Cisco SSH Bridge (Port 2221-Edge, 2223-Core, 2222-Switch)" cmd /k "cd /d d:\Qtmv2 && python cisco_bridge.py"

echo [3/5] Bo qua Cloudflare Tunnel - Su dung Gitea Local + Ten mien co dinh!
echo       - AWX Dashboard : http://awx.gitops.local
echo       - Gitea Server  : http://gitea.gitops.local

echo [4/5] Dong bo IP mang & Ten mien co dinh (awx.gitops.local / gitea.gitops.local)...
python d:\Qtmv2\sync_network_ip.py

for /f "tokens=1" %%i in ('wsl -d kali-linux -u root -- hostname -I') do set CURRENT_WSL_IP=%%i

echo [5/5] Mo phong Lab GNS3 (Lab-GitOps-Cisco)...
if exist "C:\Program Files\GNS3\gns3.exe" (
    start "" "C:\Program Files\GNS3\gns3.exe" "C:\Users\TechCare\GNS3\projects\Lab-GitOps-Cisco\Lab-GitOps-Cisco.gns3"
) else (
    echo [!] Khong tim thay GNS3 tai C:\Program Files\GNS3\gns3.exe. Hay mo GNS3 thu cong.
)

echo Mo trinh duyet truy cap AWX & Gitea Local...
start http://awx.gitops.local
start http://gitea.gitops.local

echo.
echo ======================================================================
echo                       KHOI DONG HOAN TAT (OFFLINE READY)!
echo ======================================================================
echo 1. AWX Web UI   : http://awx.gitops.local   (hoac http://%CURRENT_WSL_IP%:30080)
echo    - Dang nhap  : admin / AdminPassword@123
echo 2. Gitea Local  : http://gitea.gitops.local (hoac http://%CURRENT_WSL_IP%:30300)
echo    - Dang nhap  : gitops / AdminPassword@123
echo 3. Quy trinh GitOps Offline:
echo    - Sua code -> git commit -am "..." -> git push local main
echo    - Gitea tu dong ban Webhook noi bo K3s kich hoat AWX ngay lap tuc!
echo ======================================================================
echo Giu cac cua so CMD dang chay trong suot buoi demo!
echo.
pause
