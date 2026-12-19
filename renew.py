import os
import re
import sys
import json
import time
import urllib.parse
import subprocess
import urllib.request
import tarfile
from seleniumbase import SB

# ================= 配置区域 =================
HY2_URI = os.environ.get("HY2_URI", "").strip().strip('"').strip("'")
DISCORD_TOKEN = os.environ.get("DISCORD_TOKEN", "").strip().strip('"').strip("'")
TARGET_HOME = "https://codnex.xyz/"
OVERVIEW_URL = "https://codnex.xyz/dashboard/free-hosting/247a2b85-354e-4f9a-8290-94decd8fe187"
RENEWAL_URL = f"{OVERVIEW_URL}/renewal"
LOCAL_PROXY_PORT = 10808
# ===========================================


def setup_and_start_singbox(hy2_uri: str):
    """解析 Hysteria2 链接并下载启动 sing-box"""
    parsed = urllib.parse.urlparse(hy2_uri)
    password = parsed.username
    server = parsed.hostname
    port = parsed.port
    qs = urllib.parse.parse_qs(parsed.query)

    sni = qs.get("sni", [server])[0]
    alpn = qs.get("alpn", ["h3"])
    insecure = qs.get("insecure", ["0"])[0] in ("1", "true", "True")

    if not os.path.exists("./sing-box"):
        print("[*] 正在下载 sing-box...")
        sb_version = "1.11.4"
        url = f"https://github.com/SagerNet/sing-box/releases/download/v{sb_version}/sing-box-{sb_version}-linux-amd64.tar.gz"
        urllib.request.urlretrieve(url, "sb.tar.gz")
        with tarfile.open("sb.tar.gz", "r:gz") as tar:
            for member in tar.getmembers():
                if member.name.endswith("/sing-box"):
                    member.name = "sing-box"
                    tar.extract(member, ".")
        os.chmod("./sing-box", 0o755)
        os.remove("sb.tar.gz")

    config = {
        "log": {"level": "warn"},
        "inbounds": [
            {
                "type": "mixed",
                "tag": "mixed-in",
                "listen": "127.0.0.1",
                "listen_port": LOCAL_PROXY_PORT
            }
        ],
        "outbounds": [
            {
                "type": "hysteria2",
                "tag": "hy2-out",
                "server": server,
                "server_port": port,
                "password": password,
                "tls": {
                    "enabled": True,
                    "server_name": sni,
                    "insecure": insecure,
                    "alpn": alpn
                }
            }
        ]
    }

    with open("sb_config.json", "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)

    print(f"[*] 启动 sing-box 代理 (127.0.0.1:{LOCAL_PROXY_PORT})...")
    proc = subprocess.Popen(
        ["./sing-box", "run", "-c", "sb_config.json"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE
    )
    time.sleep(3)
    if proc.poll() is not None:
        raise RuntimeError("sing-box 启动失败，请检查 HY2_URI 格式是否正确")
    return proc


def verify_proxy(port: int):
    """验证 sing-box 本地代理连通性（
