#!/bin/bash
set -Eeuo pipefail
exec > /dev/ttyS0 2>&1
echo "Preparing isolated GNOME test VM"
chmod 666 /dev/ttyS1
trap 'printf "%s\n" "{\"status\":\"failed\",\"error\":\"Provisioning failed; inspect serial.log\"}" > /dev/ttyS1' ERR

if ! test -c /dev/dri/card0; then
    modprobe virtio_gpu
    udevadm settle --timeout=10
fi
if ! test -c /dev/dri/card0; then
    echo "The cloud image does not provide a virtio GPU device" >&2
    false
fi

case "$1" in
    debian)
        export DEBIAN_FRONTEND=noninteractive
        apt-get update
        apt-get install -y --no-install-recommends gdm3 gnome-session gnome-shell dbus-user-session python3-gi gir1.2-gdkpixbuf-2.0
        apt-get install -y /mnt/test-input/*.deb
        gdm_config=/etc/gdm3/daemon.conf
        gdm_service=gdm3
        ;;
    fedora)
        dnf -y install gdm gnome-session gnome-shell python3-gobject
        dnf -y install /mnt/test-input/*.rpm
        gdm_config=/etc/gdm/custom.conf
        gdm_service=gdm
        ;;
    *)
        echo "Unsupported distribution: $1" >&2
        exit 1
        ;;
esac

useradd -m -s /bin/bash gnomesuite
passwd -d gnomesuite
install -Dm755 /mnt/test-input/session-test.py /usr/local/bin/gnomebackground-session-test
install -d -o gnomesuite -g gnomesuite /home/gnomesuite/.config /home/gnomesuite/.config/autostart
cat > /home/gnomesuite/.config/autostart/gnomebackground-test.desktop <<'EOF'
[Desktop Entry]
Type=Application
Name=GNOME background package test
Exec=/usr/bin/python3 /usr/local/bin/gnomebackground-session-test
X-GNOME-Autostart-enabled=true
EOF
chown gnomesuite:gnomesuite /home/gnomesuite/.config/autostart/gnomebackground-test.desktop
cat > "$gdm_config" <<'EOF'
[daemon]
AutomaticLoginEnable=True
AutomaticLogin=gnomesuite
EOF
systemctl enable "$gdm_service"
systemctl start "$gdm_service"
echo "GNOME session started; awaiting test result"
