# GV-USB2 Linux driver for N64 capture

If your NTSC Nintendo 64 looks smooth on the TV but stutters in OBS, this fork lets you try different frame rates with an I-O DATA GV-USB2. You can keep **Yadif 2x** enabled in OBS.

The included slider changes the frame rate the driver reports to OBS. It can't change the N64's video signal or recover dropped frames. Whether it helps depends on what's causing the stutter.

## Test while playing in OBS (v0.4.0-rc.1)

**[Download the ZIP](https://github.com/MarkBorazio/GV-USB2-Driver/releases/download/v0.4.0-rc.1/gvusb2-ntsc.zip)**

Upgrading from v0.3.0-rc.2? Close OBS and GV-USB2 FPS. Extract the ZIP into a fresh folder, open a terminal there and run `sudo bash install.sh`. Restart. The installer upgrades the running kernel's driver and keeps your saved FPS. For a first install, [start here](#install-once-on-cachyos).

1. Open OBS, check that the game is visible and keep the settings you normally use. Leave Yadif 2x enabled.
2. Start a local recording in OBS if you want recording statistics. You can also test preview only.
3. Open **GV-USB2 FPS**, select your card and click **Run diagnostics with OBS (5 minutes)**.
4. Click **OK** and play normally. If you notice a hitch, click **Mark stutter** when convenient. The test also flags long intervals automatically.
5. When the five minutes end, stop any OBS recording and wait for it to finish saving. Leave OBS open and click **OK** in the test window.
6. Send just the **GV-USB2-live-….txt** file from your home folder. No screenshots or video are needed for the first pass.

**What gets saved:** frame timestamps, USB callback timing, counter changes, system and OBS CPU use, manual marks and selected numbers from the local OBS log. No video, audio, scene names, raw logs or automatic uploads. Any recording you start in OBS stays in your usual recording folder.

The monitor reads a short history from the driver every half second. It never requests a second stream. It flags frame intervals above 1.5 times the median and USB callback gaps above 4 ms. These are clues, not proof of a visible stutter. Unread samples mean the monitor fell behind. The OBS CPU figure counts 100% per core and excludes separate processes. The system figure covers all cores. Neither isolates driver CPU cost.

OBS log statistics depend on the OBS version and what was recorded. They are session totals, not timestamps for individual rendering or encoding delays. If they are missing, the rest of the test still works. If the stream stops or restarts, the app saves a partial report.

## Run a 30-second stutter test

1. Check that the console picture is visible in OBS, then close OBS completely. Leave the N64 on.
2. Open **GV-USB2 FPS**, select your card and click **Test card with OBS closed (30 seconds)**.
3. Click **OK** and keep moving through the game for 30 seconds. Try a steady camera pan or run in a circle. Avoid menus and loading screens.
4. Open your home folder. Send the **GV-USB2-report-….txt** file shown in the completion message. Nothing uploads automatically.

The test reads the card directly. It leaves your FPS setting alone and saves no pictures or sound. Reopen OBS after the test. Your OBS deinterlacing setting stays as it was.

### Reading the report

- **Reported capture FPS** comes from the driver setting. **Driver FPS** is measured from the timestamps on actual frames. **Application FPS** measures when the test program got those frames. For interlaced NTSC, expect about 30 captured frames per second before Yadif 2x.
- **Intervals** show the time between frames. Look for long gaps in the driver timestamps, or gaps that only appear when the app receives frames. The report includes each frame's timing so you can check for recurring skips.
- **iso_errors** and **urb_errors** count USB packet and transfer errors. **counter_gaps** counts packet-number mismatches. **no_buffer** counts field boundaries where the driver had no free buffer. **fields** and **odd_fields** help identify repeated field parity.
- **Exact repeats** are byte-for-byte identical pictures. **Low motion** catches similar pictures even when analogue noise changes the pixels. Neither proves a dropped frame. Missing sequence numbers only cover buffers the driver numbered.

A clean report helps narrow the search. It can't tell us what OBS or a messaging app did to a recording.

## Install once on CachyOS

These steps assume your card already works in OBS. This installer adds the video driver and a **GV-USB2 FPS** app. It leaves your audio driver alone. If you tried the temporary driver from the first release, restart before you begin.

### 1. Install the tools

Open a terminal. Run `uname -r` to check your kernel. For standard CachyOS, run:

```sh
sudo pacman -Syu --needed base-devel linux-cachyos-headers clang llvm lld pahole dkms python tk polkit v4l-utils
```

If you use a different kernel, choose the matching headers instead. For example, use `linux-cachyos-lts-headers` with `linux-cachyos-lts`. Restart if the update installed a new kernel.

### 2. Install the driver

If the previous install failed on CachyOS 7.4, run step 1 again to get the LLVM tools. Restart if the kernel changed. Use a fresh copy of the ZIP below. The installer removes the failed rc1 registration after a successful install if DKMS only lists it as added.

Extract this test ZIP into a new folder. Open **gvusb2-ntsc**. You should see `install.sh` and `fps.py` together.

Close OBS. Right-click an empty space in the folder, choose **Open Terminal Here**, and run:

```sh
sudo bash install.sh
```

Wait for **Installed** and restart your computer. Keep the folder in case you want to uninstall later. DKMS keeps its own copy of the driver source and rebuilds it when you install a new kernel with matching headers.

If the build fails, copy the compiler output printed at the end of the install. The full log is at `/var/lib/dkms/gvusb2-ntsc/0.4.0_rc1/build/make.log`.

If the installer reports a conflict with another DKMS driver, stop there. Check `dkms status` before removing anything. Some packages also provide the audio driver.

## Set your FPS

Plug in the card, turn on the console and open **GV-USB2 FPS** from your applications menu. You can also run `gvusb2-fps` in a terminal.

1. Select your card. Start with **N64 240p**, or type a rate from 1 to 120 FPS with up to five decimal places.
2. Click **Apply FPS** to try it. Open OBS and match the output rate using the table below.
3. Once you like the result, click **Save as default** and approve the password prompt. Check the **Default for all GV-USB2 cards** line.

You can close the app. The driver loads the saved rate at startup and whenever you plug in the card. You don't need to launch the app again until you want to change it.

| Button | What happens |
| --- | --- |
| Apply FPS | Changes the selected card until you unplug it or restart. Your saved rate stays the same. |
| Save as default | Applies the rate now and saves it for every GV-USB2 on this computer. Other connected cards pick it up when reconnected. |
| Restore defaults | Clears the saved rate and returns the selected card to standard TV timing. For NTSC, set OBS back to 60000/1001. |

Saving and restoring require administrator approval because they change a system setting in `/etc/modprobe.d/gvusb2-ntsc.conf`. The N64 preset only changes the rate. Capture stays interlaced so you can use Yadif 2x.

## Set up OBS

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

Record a minute of gameplay at each rate. Use the same scene each time. Compare both recordings at normal speed. Watch for regular skips as the camera moves.

If you still see skips, try the other rows below. Close OBS before changing the slider, reopen OBS, then enter the matching numbers under **Settings → Video**.

| Test | Slider | OBS numerator | OBS denominator |
| --- | --- | ---: | ---: |
| [N64 progressive timing](https://github.com/meauxdal/N64-Refresh-Rate-Reference) | N64 240p | 140711 | 2352 |
| Standard NTSC | Restore defaults | 60000 | 1001 |
| Exactly 60 FPS | 60, then Apply FPS | 60 | 1 |

To check that your setting stuck, close OBS, unplug the card, plug it back in and reopen **GV-USB2 FPS**. The **Active** rate should match the saved default.

## Uninstall

Close OBS. Open a terminal in the folder you extracted and run:

```sh
sudo bash install.sh --remove
```

Restart and restore your old OBS output rate. This removes this version of the DKMS driver, the app and the saved default. If your previous driver was installed separately, check that it still loads.

## Troubleshooting

| Problem | What to do |
| --- | --- |
| The build says the kernel build directory is missing | Check the headers in step 1. Restart if you just updated the kernel. |
| The driver did not load | Run `dkms status` and `modinfo gvusb2_video`. Look for `gvusb2-ntsc` in the first result and `default_fps` in the second. |
| The slider can't find the card | Click **Refresh**. If the list stays empty, restart and check that the new driver loaded. |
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
