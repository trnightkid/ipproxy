#!/usr/bin/env python
"""
Proxy Pool - VPS 一键部署脚本
使用 paramiko SSH 连接 VPS，自动上传文件、安装依赖、创建 systemd 服务。

用法:
    python deploy.py                    # 交互式部署
    python deploy.py --host IP --user USER --password PASS  # 直接部署
"""
import os
import sys
import io
import time
import json
import argparse

# ═══ VPS 默认配置 (从用户记忆中读取) ═══
DEFAULT_HOST = "149.104.30.168"
DEFAULT_USER = "agent"
DEFAULT_PASSWORD = "reven0504"
REMOTE_DIR = "/home/agent/proxy-pool"
SERVICE_NAME = "proxy-pool"
SERVICE_PORT = 8899
DEFAULT_DOMAIN = "ipproxy.zvisioncom.com"

# 需要上传的文件
UPLOAD_FILES = [
    "config.py",
    "database.py",
    "crawler.py",
    "validator.py",
    "pool_manager.py",
    "server.py",
    "cli.py",
    "index.html",
    "requirements.txt",
]

# systemd 服务文件模板
SERVICE_TEMPLATE = """[Unit]
Description=Proxy Pool - Open Proxy Crawler & Validator
After=network.target

[Service]
Type=simple
User={user}
WorkingDirectory={dir}
ExecStart={dir}/.venv/bin/python server.py
Restart=always
RestartSec=10
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONPATH={dir}

[Install]
WantedBy=multi-user.target
"""


def get_paramiko():
    """导入 paramiko，不可用则提示安装。"""
    try:
        import paramiko
        return paramiko
    except ImportError:
        print("正在安装 paramiko ...")
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "paramiko", "-q"])
        import paramiko
        return paramiko


def ssh_connect(paramiko, host, user, password):
    """建立 SSH 连接"""
    print(f"\n{'='*50}")
    print(f"  连接 VPS: {user}@{host}")
    print(f"{'='*50}")
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    client.connect(host, username=user, password=password, timeout=15)
    print("  ✓ SSH 连接成功")
    return client


def run_cmd(client, cmd, check=False, quiet=False):
    """执行远程命令，返回 (exit_code, stdout, stderr)"""
    if not quiet:
        print(f"  $ {cmd}")
    stdin, stdout, stderr = client.exec_command(cmd, timeout=120)
    exit_code = stdout.channel.recv_exit_status()
    out = stdout.read().decode().strip()
    err = stderr.read().decode().strip()
    if not quiet:
        if out:
            print(f"    {out[:200]}")
        if err and exit_code != 0:
            print(f"    [stderr] {err[:200]}")
    if check and exit_code != 0:
        raise RuntimeError(f"Command failed: {cmd}\n{err}")
    return exit_code, out, err


def upload_file(sftp, local_path, remote_path):
    """上传单个文件"""
    sftp.put(local_path, remote_path)
    fname = os.path.basename(local_path)
    print(f"  ✓ {fname}")


def deploy(host, user, password, port=SERVICE_PORT, domain=DEFAULT_DOMAIN):
    """完整部署流程"""
    paramiko = get_paramiko()
    client = ssh_connect(paramiko, host, user, password)

    # 打开 SFTP
    sftp = client.open_sftp()

    # ── Step 1: 检查 Python 版本 ──
    print(f"\n{'─'*50}")
    print("  Step 1/7: 检查 Python 环境")
    print(f"{'─'*50}")
    code, out, _ = run_cmd(client, "python3 --version 2>&1", quiet=True)
    print(f"  Python: {out}")
    if "3." not in out:
        print("  ⚠ Python 3 未找到，尝试安装...")
        run_cmd(client, "sudo -S apt-get update -qq <<< '" + password + "' && sudo -S apt-get install -y python3 python3-venv python3-pip <<< '" + password + "'", check=True)

    # ── Step 2: 创建项目目录 ──
    print(f"\n{'─'*50}")
    print("  Step 2/7: 创建项目目录")
    print(f"{'─'*50}")
    run_cmd(client, f"mkdir -p {REMOTE_DIR}", check=True)
    print(f"  ✓ {REMOTE_DIR}")

    # ── Step 3: 上传文件 ──
    print(f"\n{'─'*50}")
    print("  Step 3/7: 上传项目文件")
    print(f"{'─'*50}")
    local_dir = os.path.dirname(os.path.abspath(__file__))
    for fname in UPLOAD_FILES:
        local_path = os.path.join(local_dir, fname)
        if not os.path.exists(local_path):
            print(f"  ✗ {fname} 不存在，跳过")
            continue
        remote_path = f"{REMOTE_DIR}/{fname}"
        upload_file(sftp, local_path, remote_path)
    print(f"  ✓ 共上传 {len(UPLOAD_FILES)} 个文件")

    # ── Step 4: 创建虚拟环境 + 安装依赖 ──
    print(f"\n{'─'*50}")
    print("  Step 4/7: 创建虚拟环境并安装依赖")
    print(f"{'─'*50}")
    run_cmd(client, f"python3 -m venv {REMOTE_DIR}/.venv", check=True)
    print("  ✓ 虚拟环境已创建")
    run_cmd(client, f"{REMOTE_DIR}/.venv/bin/pip install --upgrade pip -q", check=True)
    run_cmd(client, f"{REMOTE_DIR}/.venv/bin/pip install -r {REMOTE_DIR}/requirements.txt -q", check=True)
    print("  ✓ 依赖安装完成")

    # ── Step 5: 创建 systemd 服务 ──
    print(f"\n{'─'*50}")
    print("  Step 5/7: 创建 systemd 服务")
    print(f"{'─'*50}")
    service_content = SERVICE_TEMPLATE.format(user=user, dir=REMOTE_DIR)
    # 写入临时文件再 sudo 移动
    run_cmd(client, f"cat > /tmp/{SERVICE_NAME}.service << 'SERVICEEOF'\n{service_content}\nSERVICEEOF", check=True)
    run_cmd(client, f"echo '{password}' | sudo -S cp /tmp/{SERVICE_NAME}.service /etc/systemd/system/{SERVICE_NAME}.service", check=True, quiet=True)
    run_cmd(client, f"echo '{password}' | sudo -S systemctl daemon-reload", check=True, quiet=True)
    print(f"  ✓ 服务文件已创建: /etc/systemd/system/{SERVICE_NAME}.service")

    # ── Step 6: 开放防火墙端口 + 启动服务 ──
    print(f"\n{'─'*50}")
    print("  Step 6/7: 配置防火墙并启动服务")
    print(f"{'─'*50}")
    # 尝试 ufw
    run_cmd(client, f"echo '{password}' | sudo -S ufw allow {port}/tcp 2>/dev/null", quiet=True)
    # 停止旧实例（如果有）
    run_cmd(client, f"echo '{password}' | sudo -S systemctl stop {SERVICE_NAME} 2>/dev/null", quiet=True)
    # 启动服务
    run_cmd(client, f"echo '{password}' | sudo -S systemctl enable {SERVICE_NAME}", check=True, quiet=True)
    run_cmd(client, f"echo '{password}' | sudo -S systemctl start {SERVICE_NAME}", check=True, quiet=True)
    time.sleep(3)
    # 检查状态
    code, out, _ = run_cmd(client, f"echo '{password}' | sudo -S systemctl is-active {SERVICE_NAME}", quiet=True)
    if "active" in out:
        print(f"  ✓ 服务已启动并设为开机自启")
    else:
        print(f"  ⚠ 服务状态: {out}")
        run_cmd(client, f"echo '{password}' | sudo -S journalctl -u {SERVICE_NAME} --no-pager -n 20")

    # ── Step 7: 配置 Caddy 反向代理 + 验证服务 ──
    print(f"\n{'─'*50}")
    print(f"  Step 7/7: 配置 Caddy 域名 + 验证服务")
    print(f"{'─'*50}")

    # 检查 Caddy 是否存在
    code, caddy_path, _ = run_cmd(client, "which caddy 2>/dev/null", quiet=True)
    if caddy_path:
        print(f"  ✓ 检测到 Caddy: {caddy_path}")
        # 创建 Caddy 站点配置
        caddy_conf = f"""{domain} {{
    reverse_proxy 127.0.0.1:{port}
}}
"""
        # 上传 Caddy 配置
        with sftp.open(f"/tmp/{domain}.caddy", "w") as f:
            f.write(caddy_conf)
        run_cmd(client, f"echo '{password}' | sudo -S cp /tmp/{domain}.caddy /etc/caddy/sites/{domain}.caddy", check=True, quiet=True)
        print(f"  ✓ Caddy 站点配置: /etc/caddy/sites/{domain}.caddy")
        # 验证并重载 Caddy
        run_cmd(client, f"echo '{password}' | sudo -S caddy validate --config /etc/caddy/Caddyfile 2>&1", quiet=True)
        run_cmd(client, f"echo '{password}' | sudo -S systemctl reload caddy", check=True, quiet=True)
        print(f"  ✓ Caddy 已重载, SSL 证书自动申请中")
    else:
        print(f"  ⚠ 未检测到 Caddy, 跳过域名配置")
        print(f"    手动配置反向代理 {domain} -> 127.0.0.1:{port}")

    time.sleep(3)
    code, out, _ = run_cmd(client, f"curl -s --connect-timeout 5 http://127.0.0.1:{port}/api/stats 2>&1", quiet=True)
    if out and "total" in out:
        try:
            stats = json.loads(out)
            print(f"  ✓ 服务运行正常!")
            print(f"    代理总数: {stats.get('total', 0)}")
            print(f"    存活数:   {stats.get('alive', 0)}")
            print(f"    待验证:   {stats.get('unchecked', 0)}")
        except:
            print(f"  ✓ 服务已响应")
    else:
        print(f"  ⚠ 服务可能还在启动中，请稍后检查")
        print(f"    手动检查: ssh {user}@{host} 'systemctl status {SERVICE_NAME}'")

    sftp.close()
    client.close()

    # ── 输出使用信息 ──
    print(f"\n{'='*50}")
    print(f"  Deployment Complete!")
    print(f"{'='*50}")
    base_url = f"https://{domain}" if domain else f"http://{host}:{port}"
    print(f"""
  Web Dashboard:  {base_url}
  API Endpoint:   {base_url}/api/stats

  Local CLI (connect to VPS):
    python cli.py config {base_url}
    python cli.py on          # connect to best proxy
    python cli.py on socks5   # connect to best SOCKS5
    python cli.py off         # disconnect
    python cli.py status      # show status
    python cli.py list        # list proxies

  VPS Management:
    ssh {user}@{host}
    sudo systemctl status {SERVICE_NAME}
    sudo systemctl restart {SERVICE_NAME}
    sudo journalctl -u {SERVICE_NAME} -f
""")


def main():
    parser = argparse.ArgumentParser(description="Proxy Pool VPS 部署脚本")
    parser.add_argument("--host", default=DEFAULT_HOST, help="VPS IP 地址")
    parser.add_argument("--user", default=DEFAULT_USER, help="SSH 用户名")
    parser.add_argument("--password", default=DEFAULT_PASSWORD, help="SSH 密码")
    parser.add_argument("--port", type=int, default=SERVICE_PORT, help="服务端口")
    parser.add_argument("--domain", default=DEFAULT_DOMAIN, help="域名 (Caddy 反向代理)")
    args = parser.parse_args()

    print(f"""
╔══════════════════════════════════════╗
║   Proxy Pool VPS 部署脚本            ║
║   目标: {args.host:<26s} ║
║   用户: {args.user:<26s} ║
║   目录: {REMOTE_DIR:<26s} ║
║   端口: {str(args.port):<26d} ║
╚══════════════════════════════════════╝
""")
    # 确认
    if not args.password:
        print("✗ 需要提供 SSH 密码")
        sys.exit(1)

    try:
        deploy(args.host, args.user, args.password, args.port, args.domain)
    except Exception as e:
        print(f"\n✗ 部署失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
