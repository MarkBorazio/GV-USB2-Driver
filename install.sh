#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ $EUID == 0 ]] || { echo "Run sudo bash install.sh"; exit 1; }
name=gvusb2-ntsc
version=0.2.0_rc1
src=/usr/src/$name-$version
kernel=$(uname -r)
if [[ ${1:-} == --kernel ]]; then
    kernel=${2:?Specify the target kernel version}
    [[ $kernel =~ ^[a-zA-Z0-9._+-]+$ ]] || exit 1
fi
if [[ ${1:-} == --remove ]]; then
    if dkms status -m "$name" -v "$version" | grep -q "$name"; then
        dkms remove "$name/$version" --all
    fi
    rm -f /etc/modprobe.d/gvusb2-ntsc.conf /usr/local/bin/gvusb2-fps \
        /usr/local/libexec/gvusb2-save-fps /usr/local/share/applications/gvusb2-fps.desktop
    if [[ -f "$src/.gvusb2-installed" ]]; then
        rm -f "$src"/{gvusb2-*.c,gvusb2*.h,Makefile,dkms.conf,.gvusb2-installed}
        rmdir "$src"
    fi
    echo "Removed. Restart to unload the driver."
    exit
fi
[[ -d /lib/modules/$kernel/build ]] || { echo "Install matching headers for $kernel and restart."; exit 1; }
if [[ -d "$src" && ! -f "$src/.gvusb2-installed" ]]; then
    echo "$src already exists. Check your DKMS installation first."
    exit 1
fi
install -d "$src"
touch "$src/.gvusb2-installed"
install -m 644 gvusb2-*.c gvusb2*.h Makefile dkms.conf "$src/"
if ! dkms status -m "$name" -v "$version" | grep -q "$name"; then
    dkms add "$name/$version"
fi
dkms install "$name/$version" -k "$kernel" || {
    tail -80 "/var/lib/dkms/$name/$version/build/make.log" >&2
    exit 1
}
modinfo -k "$kernel" gvusb2_video | grep default_fps || {
    echo "Another video driver takes priority. Check dkms status."
    exit 1
}
install -Dm755 fps.py /usr/local/bin/gvusb2-fps
install -Dm755 save-fps /usr/local/libexec/gvusb2-save-fps
install -Dm644 gvusb2-fps.desktop /usr/local/share/applications/gvusb2-fps.desktop
echo "Installed. Restart and open GV-USB2 FPS."
