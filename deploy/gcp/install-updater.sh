#!/bin/bash
# Run on the VM as root with the verified GitHub ED25519 host key and node fingerprint.
set -euo pipefail
source_dir=$(dirname "$(realpath "$0")")
host_key=${1:?path to pinned known_hosts}
identity=${2:?expected public Beans identity}
[[ $identity =~ ^[0-9a-f]{64}$ ]]
id beans-builder >/dev/null 2>&1 || useradd --system --create-home --home-dir /var/lib/beans-builder --shell /usr/sbin/nologin beans-builder
install -d -m 0700 -o beans-builder -g beans-builder /var/lib/beans-builder
install -d -m 0755 /etc/beans-deploy /usr/local/libexec
install -d -m 0700 /var/lib/beans-deployment
install -m 0644 "$host_key" /etc/beans-deploy/known_hosts
echo "$identity" > /etc/beans-deploy/identity
if [[ ! -e /var/lib/beans-builder/deploy-key ]]; then
    runuser -u beans-builder -- ssh-keygen -q -t ed25519 -N '' -C beans-bootstrap-readonly -f /var/lib/beans-builder/deploy-key
fi
install -m 0755 "$source_dir/build-bootstrap.sh" /usr/local/libexec/beans-build-bootstrap
install -m 0755 "$source_dir/update-bootstrap.sh" /usr/local/libexec/beans-update-bootstrap
cat >/etc/systemd/system/beans-deploy.service <<'UNIT'
[Unit]
Description=Test and install the latest Lean Beans main revision
After=network-online.target
Wants=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/local/libexec/beans-update-bootstrap
TimeoutStartSec=30min
PrivateTmp=true
Nice=10
UNIT
cat >/etc/systemd/system/beans-deploy.timer <<'UNIT'
[Unit]
Description=Watch the Lean Beans main branch for bootstrap deployments
[Timer]
OnBootSec=45s
OnUnitInactiveSec=5min
AccuracySec=5s
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
cat /var/lib/beans-builder/deploy-key.pub
