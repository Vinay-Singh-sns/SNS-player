# SNS Player 2.0

A native C++ video player for Ubuntu 24.04 LTS on AMD64 and ARM64. The Qt interface uses translucent grey controls over the picture. Playback works offline.

## Install or upgrade

**Already have SNS Player?** Use **Update** in 1.1 or **⋯ → Update SNS Player** in newer versions. The app fetches the published installer for you. Versions before 1.3 ask you to select **Install and restart** once.

For a first installation or an offline upgrade, download the latest package for your processor from [Releases](https://github.com/Vinay-Singh-sns/SNS-player/releases/latest) and close SNS Player. Open a terminal in the folder containing the installer and run the following commands.

```bash
sudo apt update
sudo apt install ./sns-player_*_$(dpkg --print-architecture).deb
```

Launch **SNS Player** from the application menu or run `sns-player` as your regular user. APT installs the required Qt and libmpv packages. If a dependency has no installation candidate, enable **Universe** in **Software & Updates**, then repeat the commands. Review any proposed package removals before continuing.

The 1.x updater downloads the compatibility package automatically. It selects the C++ executable on AMD64 and ARM64. Other CPU types retain the earlier Python player. An upgrade keeps your settings and history. The installer also replaces Luma Player 1.0.0 if present. On first launch, SNS Player can import that app’s settings without deleting its configuration.

## Watch a video

- Drop a video or folder onto the window, choose **Open video** on the home screen or press **Ctrl+O**. To launch from Files, right-click a video and select **Open With → SNS Player**.
- During playback the filename appears once in a black title bar. The **⋯** menu sits next to the fullscreen button. It contains **Open video**, **Open folder**, **Recent videos**, **Show playlist** and **Update SNS Player**. Right-click the picture to open the same menu.
- Hold the left mouse button anywhere on the playing picture for 450 ms to watch at **2×**. Release to return to **1×**, even if you previously selected another speed.
- Click once to play or pause. Double-click the video or press **F** or **F11** to toggle fullscreen. The black title bar disappears immediately. During playback, the controls, messages and pointer disappear after one second of inactivity, even if the pointer rests on a button. Move the mouse to bring the controls back. The video stays the same size as the controls appear and disappear.
- Outside fullscreen, pausing keeps controls visible. In fullscreen they also disappear after one second when paused. Open menus, dialogs and slider drags remain usable. Press **Esc** to dismiss the playlist or leave fullscreen. Scroll over the picture to change volume. Click or drag the timeline to seek.

## Resolution and timing

The player decodes the file at its source resolution and uses libmpv’s playback clock and frame timestamps. The default speed is **1×**. Video delivery follows the decoder, independently of the progress bar timer. The player never transcodes or modifies your video.

| Setting | What it does |
| --- | --- |
| **Settings → Video size → Fit** | Shows the full picture at its intended aspect ratio, including non-square source pixels. This is the default. |
| **Actual size (1:1)** | Maps each decoded pixel to one physical display pixel. A large frame can extend beyond the window. Return to **Fit** to see all edges. |
| **Fill**, **Stretch**, **16:9**, **4:3** | Crops or changes the picture proportions to match your selection. |
| **Settings → Picture and sync → Reset** | Restores neutral brightness, contrast and saturation and resets timing adjustments. |
| **I** | Shows decoded dimensions, nominal frame rate when available, duration, playback speed and track details. |
| **S** | Saves a PNG at decoded frame size, using libmpv. Player controls and external captions are excluded. |

The settings button uses a sliders icon. Press **Backspace** to return to normal speed. For a pixel-level comparison, select **Actual size (1:1)**, reset picture settings and turn off subtitles. 

The player requests hardware decoding where supported and uses OpenGL to present video. Only visible panels use the blur buffers. The renderer falls back to software when an appropriate OpenGL context is unavailable. Press **I** to inspect the renderer, decoder and dropped frames. A decoder labeled **Software** can still use OpenGL for presentation. The codec, GPU, drivers, display refresh rate and system load affect smoothness. HDR passthrough is not guaranteed.

If the driver behaves poorly, switch decoding in Settings or try the full software path with `SNS_SOFTWARE=1 sns-player /path/to/video.mp4`. The desktop controls system file pickers and authorization prompts.

## Playlists and subtitles

Opening a video maximizes the player. The playlist stays closed while the player queues nearby videos from the same directory. **Open folder** also scans subfolders. Multiple selected files and imported M3U or M3U8 playlists keep their order. Remote playlist entries are skipped.

Click the playlist icon next to **⋯** on the grey glass control bar or press **P** to toggle the playlist. Click an item to play it, drag to reorder, or type a search and press **Enter** to play the first match. Removing an item leaves its file on disk. The save icon exports local file paths to an M3U8 playlist. Share the videos separately if you move the playlist to another computer.

Captions start off for each video. Use **CC** to select an embedded track or a matching subtitle file beside the video, such as `movie.srt` beside `movie.mp4`. Drop an external subtitle file onto a playing video to enable it immediately. The player reads SRT, WebVTT, ASS and SSA text. Captions already burned into the video remain visible.

Choose **Settings → Audio track** to switch languages. In **Picture and sync**, a positive delay makes the chosen track play later.

## Updates and privacy

Save custom playlists first. Choose **⋯ → Update SNS Player** to check the [latest public release](https://github.com/Vinay-Singh-sns/SNS-player/releases). This action starts the entire update. The player downloads a newer stable installer to temporary storage, verifies the SHA-256 checksum, package name, version and architecture, then requests installation through Ubuntu. Approve the system authorization prompt if shown. The player restarts after installation succeeds and reopens the video that was playing.

There is no scheduled check or installation on startup. Close the dialog during the download to cancel the update. If the package cannot be verified, installation stops. If Ubuntu declines authorization, the current version stays open. Click **Check again** to make a new online update request.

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

- For a playback error, try a second file and run `sns-player "/path/to/video.mp4"` in a terminal to see decoder messages. Codec support depends on the installed libmpv and FFmpeg libraries. Encrypted DRM streams are unsupported.
- For missing sound, check mute, volume, the selected audio track and **Ubuntu Settings → Sound → Output**. For missing text glyphs, install `fonts-noto-core`.
- For uneven playback, check **I** for the source rate, restore **1×**, try a local disk and compare the display refresh rate with the video frame rate.
- To uninstall, run `sudo apt remove sns-player`. Your videos remain on disk. Disable playback history before uninstalling if you want it cleared.

## Build and test

Install the build dependencies and build a native package from the repository root.

```bash
sudo apt update
sudo apt install g++ pkg-config qtbase5-dev libqt5svg5 libmpv-dev ffmpeg desktop-file-utils xvfb xauth libgl1-mesa-dri
SNS_TESTS=1 sh build.sh
(cd dist && sha256sum -c SHA256SUMS)
mkdir -p dist/clips
ffmpeg -v error -f lavfi -i testsrc2=size=640x360:rate=30 -t 14 -c:v libx264 -preset ultrafast dist/clips/01.mp4
QT_QPA_PLATFORM=offscreen dist/native-tests dist/clips/01.mp4
SNS_REQUIRE_GL=1 xvfb-run -a dist/native-tests dist/clips/01.mp4
```

The tests use temporary settings and silent audio. The earlier Python tests cover the legacy implementation. See [SETUP.md](SETUP.md) for release and migration details.

SNS Player is licensed under GPL-3.0-or-later. See LICENSE and data/copyright. System dependencies retain their own licenses.
