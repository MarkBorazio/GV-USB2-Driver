# GV-USB2 Linux driver for N64 capture

If your NTSC Nintendo 64 looks smooth on the TV but stutters in OBS, this fork lets you try different frame rates with an I-O DATA GV-USB2. You can keep **Yadif 2x** enabled in OBS.

The included slider changes the frame rate the driver reports to OBS. It can't change the N64's video signal or recover dropped frames. Whether it helps depends on what's causing the stutter.

**[Download v0.1.0-rc.1](https://github.com/MarkBorazio/GV-USB2-Driver/releases/download/v0.1.0-rc.1/gvusb2-ntsc.zip)** · [Release notes](https://github.com/MarkBorazio/GV-USB2-Driver/releases/tag/v0.1.0-rc.1)

This is an experimental source release. It passed simulated tests. We haven't verified the build on CachyOS or tested it with a physical card yet.

## Try it on CachyOS

These steps assume your GV-USB2 already works in OBS and you want to fix uneven motion. You'll temporarily replace the running video driver. Your installed driver stays on disk, and your audio setup stays the same. **Restart your computer to go back.**

Before you start, record a minute of gameplay with your current settings. Pick a scene you can repeat, like a long camera pan. Save the recording for comparison and note your current OBS frame rate.

### 1. Install the tools

Open a terminal and check which kernel you're running.

```sh
uname -r
```

For the standard CachyOS kernel, run the command below. If you use another kernel, replace `linux-cachyos-headers` with its matching headers package. For example, use `linux-cachyos-lts-headers` for `linux-cachyos-lts`.

```sh
sudo pacman -Syu --needed base-devel linux-cachyos-headers python tk v4l-utils
```

If the update installed a new kernel, restart before continuing.

### 2. Build the video driver

[Download the ZIP](https://github.com/MarkBorazio/GV-USB2-Driver/releases/download/v0.1.0-rc.1/gvusb2-ntsc.zip) and extract it into your Downloads folder. Open the **gvusb2-ntsc** folder. You should see `Makefile` and `fps.py` together.

Right-click an empty space in that folder, choose **Open Terminal Here**, then run these commands one at a time. Keep this terminal open for the next steps.

```sh
bash
sh test-fields.sh
make -C "/lib/modules/$(uname -r)/build" M="$PWD" gvusb2-video.ko
```

You should see `Field tests passed` and a new file called `gvusb2-video.ko`. If the build fails, stop here. Your original driver is still running.

### 3. Switch drivers

Close OBS and any other app using the card. Leave the GV-USB2 plugged in and turn on the N64. Run each line separately. If a command fails, stop and check [Troubleshooting](#troubleshooting).

```sh
sudo modprobe videobuf2_vmalloc
sudo modprobe tw9910
sudo modprobe -r gvusb2_video
sudo insmod ./gvusb2-video.ko progressive_240p=0
```

The `0` keeps the video interlaced so OBS can deinterlace it. These commands usually print nothing when they succeed.

### 4. Set the frame rate

```sh
python3 fps.py
```

Select the card, click **N64 240p**, then **Apply FPS**. Look for **Active** and **59.82611**. You can now close the slider window.

The preset name refers to the game's video signal. It only sets the number on the slider. Your capture stays at 720 × 480 interlaced.

### 5. Set up OBS

Open OBS. Under **Sources**, open the properties of your **Video Capture Device (V4L2)**. If you already have the GV-USB2 as a source, reuse it.

| Setting | What to choose |
| --- | --- |
| Device | GV-USB2 |
| Input | Composite for the yellow RCA plug, or S-Video for the round multi-pin plug |
| Video standard | NTSC-M or NTSC |
| Video format | UYVY |
| Resolution | 720 × 480 if available. OBS may select it automatically. |

Right-click the source and choose **Deinterlacing → Yadif 2x**. Keep your existing field order.

Next, open **Settings → Video**. Change the FPS dropdown to **Fractional FPS Value**. Enter the following values.

| Numerator | Denominator |
| ---: | ---: |
| 140711 | 2352 |

Click **Apply**, then **OK**. This sets the output rate for the whole OBS profile. The slider doesn't change it for you.

**Why does the card show about 29.91 FPS?** Each interlaced frame contains two fields. Yadif 2x turns each field into a separate output frame, so OBS can produce about 59.83 FPS from 29.91 captured frames per second.

## Check whether it helped

Record the same scene again for a minute. Compare both recordings at normal speed. Watch for regular skips as the camera moves.

If you still see skips, try the other rows below. Close OBS before changing the slider, reopen OBS, then enter the matching numbers under **Settings → Video**.

| Test | Slider | OBS numerator | OBS denominator |
| --- | --- | ---: | ---: |
| [N64 progressive timing](https://github.com/meauxdal/N64-Refresh-Rate-Reference) | N64 240p | 140711 | 2352 |
| Standard NTSC | Restore default | 60000 | 1001 |
| Exactly 60 FPS | 60, then Apply FPS | 60 | 1 |

You can also type a custom rate from 1 to 120 FPS with up to five decimal places. The setting resets when you unplug the card or unload the driver.

## Go back to your original setup

Restart the computer and put your original FPS setting back under **Settings → Video** in OBS. There's nothing to uninstall from the kernel.

To try the driver again after restarting, open a terminal in the same folder and repeat steps 3 and 4. If the kernel has changed, rebuild the driver in step 2 first.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| The build says the kernel build directory is missing | Check the headers in step 1. Restart if you just updated the kernel. |
| The module is in use | Close OBS, including its system tray icon, and any other capture apps. Retry step 3. |
| The slider can't find the card | Click **Refresh**. If the list stays empty, check that the last command in step 3 succeeded. |
| The picture is black | Check that the console is on and that Composite or S-Video matches the cable you're using. |
| The recording still stutters | Open **View → Stats** in OBS. Check for frames lost to rendering or encoding lag. |

To check the card without OBS, close OBS and list the video devices.

```sh
v4l2-ctl --list-devices
```

Find the device listed under GV-USB2. Replace `/dev/video0` below if yours has a different number.

```sh
v4l2-ctl -d /dev/video0 --get-fmt-video --get-parm
v4l2-ctl -d /dev/video0 --stream-mmap=6 --stream-count=900 --stream-to=/dev/null
```

The second command captures about 30 seconds of video without saving a file. If you need help, include the output, your kernel version from `uname -r`, and any error messages.

## Credits

Based on [Isaac Lozano's GV-USB2 driver](https://github.com/Isaac-Lozano/GV-USB2-Driver) with [jkl1337's updates](https://github.com/jkl1337/GV-USB2-Driver/tree/7423642).
