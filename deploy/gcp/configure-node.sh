#!/usr/bin/env bash
# Run as root on a Debian Compute Engine VM with the clean Beans source archive as $1.
set -euo pipefail
archive=$(realpath "${1:?pass the Beans source zip}")
metadata=http://metadata.google.internal/computeMetadata/v1/instance/network-interfaces/0
internal=$(curl -fsS -H 'Metadata-Flavor: Google' "$metadata/ip")
external=$(curl -fsS -H 'Metadata-Flavor: Google' "$metadata/access-configs/0/external-ip")

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y build-essential ca-certificates coturn curl elan git openssh-client openssl python3 unzip zstd
if ! id beans >/dev/null 2>&1; then
    useradd --system --create-home --home-dir /var/lib/beans --shell /usr/sbin/nologin beans
fi
install -d -o beans -g beans /var/lib/beans/src /var/lib/beans/workspace
install -o beans -g beans -m 0600 "$archive" /var/lib/beans/src/source.zip
runuser -u beans -- bash -ec '
    cd /var/lib/beans/src
    unzip -qo source.zip
    cd lean-beans
    elan toolchain install "$(cat lean-toolchain)"
    lake build beans
'
install -m 0755 /var/lib/beans/src/lean-beans/.lake/build/bin/beans /usr/local/bin/beans
install -m 0644 /var/lib/beans/src/lean-beans/lean-toolchain /var/lib/beans/workspace/lean-toolchain

cat >/etc/systemd/system/beans.service <<UNIT
[Unit]
Description=Beans bootstrap node
After=network-online.target
Wants=network-online.target
[Service]
User=beans
WorkingDirectory=/var/lib/beans/workspace
ExecStart=/usr/local/bin/beans --bind 0.0.0.0 --port 7331 --advertise http://$external:7331 serve
Restart=on-failure
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths=/var/lib/beans/workspace
[Install]
WantedBy=multi-user.target
UNIT

# coturn validates time-limited credentials. Keep the signing secret on the VM.
umask 077
if [[ ! -s /etc/beans-turn-secret ]]; then
    openssl rand -hex 32 >/etc/beans-turn-secret
fi
tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT
cat >"$tmp" <<TURN
listening-ip=$internal
relay-ip=$internal
external-ip=$external/$internal
listening-port=3478
min-port=49160
max-port=49223
realm=beans-$external
fingerprint
use-auth-secret
static-auth-secret=$(cat /etc/beans-turn-secret)
stale-nonce=600
user-quota=4
total-quota=32
no-cli
no-tls
no-dtls
no-tcp-relay
no-multicast-peers
denied-peer-ip=0.0.0.0-0.255.255.255
denied-peer-ip=10.0.0.0-10.255.255.255
denied-peer-ip=100.64.0.0-100.127.255.255
denied-peer-ip=127.0.0.0-127.255.255.255
denied-peer-ip=169.254.0.0-169.254.255.255
denied-peer-ip=172.16.0.0-172.31.255.255
denied-peer-ip=192.168.0.0-192.168.255.255
TURN
install -o root -g turnserver -m 0640 "$tmp" /etc/turnserver.conf
systemctl daemon-reload
systemctl enable beans coturn
systemctl restart beans coturn
systemctl is-active beans coturn
