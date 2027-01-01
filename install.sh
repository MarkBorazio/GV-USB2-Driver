#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ $EUID == 0 ]] || { echo "Run sudo bash install.sh"; exit 1; }
name=gvusb2-ntsc
version=0.4.0_rc1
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
    rm -f /usr/local/libexec/gvusb2_monitor.py /usr/local/libexec/gvusb2-capture /etc/modprobe.d/gvusb2-ntsc.conf /usr/local/bin/gvusb2-fps \
        /usr/local/libexec/gvusb2-save-fps /usr/local/share/applications/gvusb2-fps.desktop
    if [[ -f "$src/.gvusb2-installed" ]]; then
        rm -f "$src"/{gvusb2-*.c,gvusb2*.h,Makefile,dkms.conf,.gvusb2-installed}
        rmdir "$src"
    fi
    echo "Removed. Restart to unload the driver."
    exit
fi
[[ -d /lib/modules/$kernel/build ]] || { echo "Install matching headers for $kernel and restart."; exit 1; }
if grep -qs '^CONFIG_CC_IS_CLANG=y' "/lib/modules/$kernel/build/.config"; then
    for tool in clang ld.lld llvm-nm llvm-objcopy llvm-ar; do
        command -v "$tool" >/dev/null || {
            echo "Missing $tool. On CachyOS install clang, lld and llvm, then try again."
            exit 1
        }
    done
fi
if [[ -d "$src" && ! -f "$src/.gvusb2-installed" ]]; then
    echo "$src already exists. Check your DKMS installation first."
    exit 1
fi
tmp=$(mktemp -d)
trap 'rm -f "$tmp/capture"; rmdir "$tmp"' EXIT
cc -Wall -Wextra -O2 capture.c -o "$tmp/capture"
install -d "$src"
touch "$src/.gvusb2-installed"
install -m 644 gvusb2-*.c gvusb2*.h Makefile dkms.conf "$src/"
if ! dkms status -m "$name" -v "$version" | grep -q "$name"; then
    dkms add "$name/$version"
fi
dkms build "$name/$version" -k "$kernel" || {
    log="/var/lib/dkms/$name/$version/build/make.log"
    if [[ -f "$log" ]]; then
        echo "Build failed. Please share the following output from $log" >&2
        tail -80 "$log" >&2
    fi
    exit 1
}
# Keep the previous module available until the new build succeeds.
old="$name/0.3.0_rc2"
replacing=no
if dkms status "$old" -k "$kernel" 2>/dev/null | grep -q ': installed'; then
    dkms uninstall "$old" -k "$kernel"
    replacing=yes
fi
if ! dkms install "$name/$version" -k "$kernel"; then
    if [[ $replacing == yes ]]; then
        dkms install "$old" -k "$kernel"
    fi
    exit 1
fi
if [[ $replacing == yes ]]; then
    dkms remove "$old" -k "$kernel"
fi
modinfo -k "$kernel" gvusb2_video | grep default_fps || {
    echo "Another video driver takes priority. Check dkms status."
    exit 1
}
# A failed rc1 build leaves an "added" entry that DKMS retries on updates.
# Leave built or installed copies alone, including on other kernels.
old_status=$(dkms status -m "$name" -v 0.2.0_rc1 2>/dev/null || true)
if [[ "$old_status" == "$name/0.2.0_rc1: added" ]]; then
    dkms remove "$name/0.2.0_rc1" --all
fi
install -Dm755 "$tmp/capture" /usr/local/libexec/gvusb2-capture
install -Dm644 gvusb2_monitor.py /usr/local/libexec/gvusb2_monitor.py
install -Dm755 fps.py /usr/local/bin/gvusb2-fps
install -Dm755 save-fps /usr/local/libexec/gvusb2-save-fps
install -Dm644 gvusb2-fps.desktop /usr/local/share/applications/gvusb2-fps.desktop
echo "Installed. Restart and open GV-USB2 FPS."
