GV-USB2 Linux Driver
====================

A linux driver for the IO-DATA GV-USB2 SD capture device.

## Experimental NTSC N64 capture on CachyOS

Based on jkl1337/GV-USB2-Driver at 7423642. Use this for a game running
in 240p. The load-time option applies to all attached GV-USB2 cards.
Each field becomes one progressive frame. The reported 60000/1001 fps
is nominal. USB completion timestamps still follow the incoming video.
An N64 may deviate from this rate. Games switching to 480i need the
default mode for full vertical resolution.

### Temporary test with an existing working driver

Extract into a path without spaces. Install matching running kernel headers,
base-devel and v4l-utils. From this directory, run these commands one at a
time and stop on errors. Close capture apps first. Leave the card connected.

```sh
sh test-fields.sh
make -C "/lib/modules/$(uname -r)/build" M="$PWD" gvusb2-video.ko
lsmod | grep gvusb2
sudo modprobe -r gvusb2_video
sudo modprobe videobuf2_vmalloc
sudo modprobe tw9910
sudo insmod ./gvusb2-video.ko progressive_240p=1
v4l2-ctl --list-devices
```

Use the listed video node in place of /dev/video0. Start the console.

```sh
v4l2-ctl -d /dev/video0 --get-fmt-video --get-parm
v4l2-ctl -d /dev/video0 --stream-mmap=6 --stream-count=1800 --stream-to=/dev/null
```

Expect UYVY 720x240 progressive and about 30 seconds of capture.
In OBS select NTSC-M, 720x240 UYVY, disable deinterlacing, stretch to
4:3 and try fractional output FPS 60000/1001. Compare motion against
the original driver. If capture stalls, check kernel logs for overflow
or packet errors. This mode rejects short fields.

Reboot to restore the installed module, or close capture apps and run
`sudo modprobe -r gvusb2_video` then `sudo modprobe gvusb2_video`.
No files are installed by the test.

### FPS slider

With the patched module loaded, install Python, Tk and v4l-utils on CachyOS
and run the control as your normal user with access to the video device.

```sh
sudo pacman -S --needed python tk v4l-utils
python3 fps.py
```

Select the card, use the slider or type 1–120 FPS (five decimal places),
then click **Apply FPS**. For NTSC 240p try **N64 240p** (59.82611).
Reopen the capture source so it queries the new rate. Match the output
rate separately if your application requires it. **Restore default**
returns to the exact standard fraction. The setting applies to all modes
on this card until reset, disconnect or driver unload.

This overrides the advertised V4L2 interval only. It does not resample,
retime, or change the incoming signal. Some applications ignore the
advertised rate. The N64 preset assumes the common progressive timing
described in the [N64 timing reference](https://github.com/meauxdal/N64-Refresh-Rate-Reference).
