# SNS Player 1.3.7

A local video player for Ubuntu 24.04 LTS. Play individual files, folders and saved playlists. Playback works offline and requires no account.

## Install or upgrade

**Already have SNS Player?** Use **Update** in 1.1 or **⋯ → Update SNS Player** in newer versions. The app fetches the published installer for you. Versions before 1.3 ask you to select **Install and restart** once.

For a first installation or an offline upgrade, close SNS Player. Open a terminal in the folder containing the installer and run the following commands.

```bash
sudo apt update
sudo apt install ./sns-player_1.3.7_all.deb
```

Launch **SNS Player** from the application menu or run `sns-player` as your regular user. APT installs the required Qt and GStreamer packages. If a dependency has no installation candidate, enable **Universe** in **Software & Updates**, then repeat the commands. Review any proposed package removals before continuing.

An upgrade keeps your settings and history. The installer also replaces Luma Player 1.0.0 if present. On first launch, SNS Player can import that app’s settings without deleting its configuration.

## Watch a video

- Drop a video or folder onto the window, choose **Open video** on the home screen or press **Ctrl+O**. To launch from Files, right-click a video and select **Open With → SNS Player**.
- During playback the filename appears once in the desktop title bar. The **⋯** menu sits next to the fullscreen button. It contains **Open video**, **Open folder**, **Recent videos**, **Show playlist** and **Update SNS Player**. Right-click the picture to open the same menu.
- Click once to play or pause. Double-click or press **F** to enter fullscreen. While playing, the controls, messages and pointer disappear after one second of inactivity, even if the pointer rests on a button. Move the mouse to bring the controls back. The video stays the same size as the controls appear and disappear.
- Pausing keeps controls visible. Open menus, dialogs and slider drags remain usable. Press **Esc** to dismiss the playlist or leave fullscreen. Scroll over the picture to change volume. Click or drag the timeline to seek.

## Resolution and timing

The player decodes the file at its source resolution and uses GStreamer’s playback clock and frame timestamps. The default speed is **1×**. Video delivery follows the decoder, independently of the progress bar timer. The player never transcodes or modifies your video.

| Setting | What it does |
| --- | --- |
| **Settings → Video size → Fit** | Shows the full picture at its intended aspect ratio, including non-square source pixels. This is the default. |
| **Actual size (1:1)** | Maps each decoded pixel to one physical display pixel. A large frame can extend beyond the window. Return to **Fit** to see all edges. |
| **Fill**, **Stretch**, **16:9**, **4:3** | Crops or changes the picture proportions to match your selection. |
| **Settings → Picture and sync → Reset** | Restores neutral brightness, contrast and saturation and resets timing adjustments. |
| **I** | Shows decoded dimensions, nominal frame rate when available, duration, playback speed and track details. |
| **S** | Saves a PNG at decoded frame size, with any rotation and picture adjustments. Player controls and external captions are excluded. |

The settings button uses a sliders icon. Press **Backspace** to return to normal speed. For a pixel-level comparison, select **Actual size (1:1)**, reset picture settings and turn off subtitles. The display path uses 8-bit RGB. It does not provide HDR passthrough. Resizing, color conversion, display refresh rate and system load can affect the final picture. If rendering falls behind, Qt can combine late screen updates to keep playback close to the audio clock.

## Playlists and subtitles

Opening a video maximizes the player. The playlist stays closed while the player queues nearby videos from the same directory. **Open folder** also scans subfolders. Multiple selected files and imported M3U or M3U8 playlists keep their order. Remote playlist entries are skipped.

Click the playlist icon next to **⋯** on the grey glass control bar or press **P** to toggle the playlist. Click an item to play it, drag to reorder, or type a search and press **Enter** to play the first match. Removing an item leaves its file on disk. The save icon exports local file paths to an M3U8 playlist. Share the videos separately if you move the playlist to another computer.

Captions start off for each video. Use **CC** to select an embedded track or a matching subtitle file beside the video, such as `movie.srt` beside `movie.mp4`. Drop an external subtitle file onto a playing video to enable it immediately. The player reads SRT, WebVTT, ASS and SSA text. Advanced external ASS styling and animations are omitted. Captions already burned into the video remain visible.

Choose **Settings → Audio track** to switch languages. In **Picture and sync**, a positive delay makes the chosen track play later.

## Updates and privacy

Save custom playlists first. Choose **⋯ → Update SNS Player** to check the [latest public release](https://github.com/Vinay-Singh-sns/SNS-player/releases). This action starts the entire update. The player downloads a newer stable installer to temporary storage, verifies the SHA-256 checksum, package name, version and architecture, then requests installation through Ubuntu. Approve the system authorization prompt if shown. The player restarts after installation succeeds and reopens the video that was playing.

There is no scheduled check or installation on startup. Close the dialog during the download to cancel the update. If the package cannot be verified, installation stops. If Ubuntu declines authorization, the current version stays open. Click **Retry** to make a new online update request.

If the check finishes without an update or fails, **Open .deb** lets you choose a newer local installer. Local packages require a separate **Install and restart** confirmation. Use a source you trust. Local installation checks package metadata but cannot verify the publisher. Installing a local package does not publish a release.

Under **⋯ → Recent videos**, turn off **Remember history and position** to clear and disable history. Resume positions skip the first four seconds and the final three seconds. Preferences normally live in `~/.config/sns-player/settings.json` and follow `XDG_CONFIG_HOME` if set.

## Keyboard shortcuts

| Keys | Action |
| --- | --- |
| Ctrl+O / Ctrl+Shift+O | Open files / open folder |
| Ctrl+L / P | Add files / toggle playlist |
| Space or K | Play or pause |
| Left / Right | Seek back or forward 10 seconds |
| Shift+Left / Shift+Right | Previous / next video |
| Up / Down / M | Raise volume / lower volume / mute |
| [ / ] / Backspace | Slow down / speed up / restore normal speed |
| Comma / Period | Pause and step back or forward by one nominal frame |
| Home / 0–9 / Ctrl+G | Restart / seek by tenths / jump to a time |
| B | Set loop start, set loop end, then clear the loop |
| V / Ctrl+U | Choose captions / load a subtitle file |
| F or F11 / Esc | Toggle fullscreen / exit the current view |
| Ctrl+M | Toggle mini player |
| R / S / I | Rotate / save frame / show video details |
| X / Ctrl+Q / F1 | Stop and go home / quit / show shortcuts |

## Troubleshooting

- For a playback error, try a second file and run `sns-player "/path/to/video.mp4"` in a terminal to see decoder messages. Codec support depends on the installed GStreamer plugins. Encrypted DRM streams are unsupported.
- For missing sound, check mute, volume, the selected audio track and **Ubuntu Settings → Sound → Output**. For missing text glyphs, install `fonts-noto-core`.
- For uneven playback, check **I** for the source rate, restore **1×**, try a local disk and compare the display refresh rate with the video frame rate.
- To uninstall, run `sudo apt remove sns-player`. Your videos remain on disk. Disable playback history before uninstalling if you want it cleared.

## Build and test

From the source directory, run `sh build.sh`. The installer and SHA-256 checksum appear in `dist/`. With the runtime packages and FFmpeg installed, run both test suites.

```bash
/usr/bin/python3 tests/test_player.py
/usr/bin/python3 tests/test_update.py
```

Tests use generated local clips, an offscreen Qt window, a silent audio sink and offline release fixtures. See [SETUP.md](SETUP.md) in the source distribution for the GitHub release workflow.

SNS Player is licensed under GPL-3.0-or-later. See LICENSE and data/copyright. System dependencies retain their own licenses.
