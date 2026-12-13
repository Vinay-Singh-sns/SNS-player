# SNS Player 1.1.0

Ubuntu 24.04 LTS ke liye local video player. App ka interface English mein hai. Is guide mein install karne se lekar shortcuts aur sharing tak ke steps hain.

## SNS Player mein kya badla

- Naam aur theme badal gaye hain. Black background ke saath playback controls mint green hain.
- Ek video kholenge to usi folder ki baaki videos playlist mein aa jaayengi. Jo file aapne kholi wahi pehle chalegi. Har row par single click se playback badlega.
- Har nayi video ke liye captions off hain. Video mein permanently likhe hue subtitles hataye nahi ja sakte.
- Update button [SNS Player Releases](https://github.com/Vinay-Singh-sns/SNS-player/releases) check karta hai.

## Install

1. Agar aapne ZIP download ki hai, usko **Extract Here** se extract karein.
2. Jis folder mein `sns-player_1.1.0_all.deb` hai, wahan khaali jagah par right-click karke **Open in Terminal** choose karein.
3. Neeche ki commands chalayein. Pehli baar Ubuntu se required libraries aur codecs download karne ke liye internet lag sakta hai.

```bash
sudo apt update
sudo apt install ./sns-player_1.1.0_all.deb
```

4. Agar Luma Player 1.0.0 installed hai to APT use replace karega. SNS Player pehli baar purani settings aur resume history padh leta hai. Purana config apni jagah rahega.
5. **Super** key dabakar **SNS Player** search karein. Ya terminal mein `sns-player` chalayein, bina sudo ke.
6. **Open video** se ek ya kai files select karein. **Open folder** se us folder aur uske subfolders ki videos playlist mein aayengi. Local playback ke liye account ya internet ki zaroorat nahi hai.

Agar APT kisi required package ka installation candidate nahi dikhata, **Software & Updates → Ubuntu Software** mein **Universe** enabled hai ya nahi dekhein. Enable karne ke baad upar ki dono commands dobara chalayein. Agar APT ko packages remove karne ka unexpected prompt mile, cancel karke pehle package conflict check karein.

## Update kaise karein

1. Internet chalu karke top bar mein **Update** par click karein. Player GitHub par latest public stable release ki version dekhega. Naya version mile to installer download karke checksum, app ka naam aur version check karega.
2. **Install and restart** dabayein aur Ubuntu ke password prompt ko approve karein. Player update ke baad dobara khulega. Jo video chal raha tha woh dobara khulega. Resume ke liye history on honi chahiye. Custom playlist ko pehle save kar lein.
3. Agar live release abhi publish nahi hui hai ya internet nahi chal raha hai, **Update → Open .deb** se trusted source ki nayi SNS Player installer file choose karein. Local installer ka publisher automatic verify nahi hota. Same ya lower version install nahi hoga.
4. Sirf code edit karne se installed app nahi badlega. Release ko GitHub par publish karna hoga. Repository owner ke steps source ZIP ke SETUP.md mein hain. Playback ke liye koi login nahi chahiye.

## Share

Sirf `.deb` ko kisi aur Ubuntu 24.04 user ko de sakte hain. Source code, tests, license aur guide bhi dene ke liye poori release ZIP share karein. Dependencies Ubuntu se install hoti hain. Installer mein aapki videos, watch history ya settings include nahi hain.

Playlist alag file hai. **Playlist → Save** se M3U8 export hoti hai. Ismein local file paths hote hain, videos nahi. Doosre computer par same paths na ho to us computer ka video folder dobara open karein. Remote playlist entries skip hoti hain.

## Playback

- **Open With** ke liye Files mein video par right-click karke SNS Player choose karein. File type ka default app manually set kar sakte hain. Installer defaults nahi badalta.
- Video par single click se pause/play aur double-click se fullscreen hota hai. Scroll wheel se volume change hota hai. Timeline par click ya drag karke seek karein.
- **Playlist** mein video par single click karein. Ek file kholne par sirf uske folder ki videos dikhengi. **Open folder** subfolders bhi scan karta hai. Multi-select aur saved playlist ka apna order rehta hai. Drag se order badlein. Right-click se item playlist se remove hota hai. Original video delete nahi hota. Search box mein naam type karke Enter dabane se pehla match play hoga.
- **CC** mein embedded subtitle track choose karein. External subtitles ke liye SRT, WebVTT, ASS ya SSA file drop karein. Same folder mein `movie.mp4` aur `movie.srt` hon to matching file CC menu mein dikhegi. Use select karne par hi subtitles on honge. UTF-8 recommended hai. External ASS/SSA mein dialogue text dikhega, advanced styling aur animations nahi.
- **Sliders icon → Audio track** se language choose karein. **Picture and sync** se brightness, contrast, saturation aur audio/subtitle timing adjust hoti hai. Positive delay se track baad mein chalega.
- **Sliders icon → Video size** mein Fit, Fill, Stretch, 16:9 aur 4:3 options hain. Fill se edges crop ho sakte hain. Screenshot original video frame ko PNG ke roop mein save karta hai. External subtitle text aur app controls us photo mein nahi aate.
- **Clock icon** se recent files dekhein, history clear karein ya **Remember history and position** off karein. Off karne par purani history bhi clear hoti hai. Resume ke liye pehle 4 seconds aur aakhri 3 seconds save nahi hote. App settings local file `~/.config/sns-player/settings.json` mein hain, ya aapke custom XDG config folder mein.
- **Mini player** ko Esc se normal window mein laayein. Always-on-top ka behavior desktop aur window manager par depend karta hai.

## Keyboard shortcuts

| Keys | Kaam |
| --- | --- |
| Ctrl+O / Ctrl+Shift+O | Video files / folder kholein |
| Ctrl+L / P | Playlist mein add karein / playlist dikhayein |
| Space / K | Play ya pause |
| Left / Right | 10 seconds peeche / aage |
| Shift+Left / Shift+Right | Previous / next video |
| Up / Down / M | Volume badhayein / ghatayein / mute |
| [ / ] / Backspace | Speed kam / zyada / normal, range 0.25× se 3× |
| , / . | Pause karke nominal frame rate ke hisaab se ek frame peeche / aage |
| Home / 0–9 | Shuru se / 0% se 90% tak jump |
| Ctrl+G | Seconds ya HH:MM:SS se seek |
| B | Loop ka start, phir end, phir loop clear |
| V / Ctrl+U | Subtitle menu / external file load |
| F / F11 / Esc | Fullscreen / exit fullscreen ya mini player |
| Ctrl+M | Mini player |
| R / S / I | Rotate / PNG frame save / video details |
| X / Ctrl+Q / F1 | Stop / quit / shortcuts |

## Agar video ya sound mein dikkat aaye

1. Doosri local video kholkar check karein. MP4, MKV, WebM, MOV, AVI aur kai doosre formats ka playback installed GStreamer decoders aur file ke codec par depend karta hai. Encrypted DRM streams supported nahi hain. 4K playback aur fast seeking performance hardware aur file par depend karte hain.
2. Sound ke liye **M**, player volume, Ubuntu **Settings → Sound → Output** aur audio track check karein. Agar Hindi text ke boxes dikhte hain to `sudo apt install fonts-noto-core` chalayein.
3. Terminal se `sns-player "/full/path/to/video.mp4"` chala kar error message dekhein. Agar packages missing hon to installer ki APT command dobara chalayein. App ko sudo ke saath launch na karein.
4. Uninstall ke liye `sudo apt remove sns-player` use karein. Aapki videos delete nahi hoti. Agar playback history hatani hai to uninstall se pehle app mein history off karein.

## Source and verification

This release includes Python source, Qt artwork, Debian packaging, an update workflow and a headless test suite. Ubuntu packages provide Python, PyQt5 and GStreamer. The package installs an Applications menu entry and a command-line launcher. It contains no custom installation scripts.

From the extracted release directory, rebuild with `./build.sh`. The resulting package is in `dist/`. With the runtime dependencies and Ubuntu's `ffmpeg` package installed, run the tests with `/usr/bin/python3 tests/test_player.py` and `/usr/bin/python3 tests/test_update.py`. They generate small local clips in a temporary directory and use a silent audio sink. Tests cover decoding, timing, transport, playlists, track switching, subtitles, mini mode, fullscreen state, resume and error recovery. They do not establish hardware audio output or desktop integration on every machine.

SNS Player is distributed under GPL-3.0-or-later. See LICENSE and data/copyright. The Ubuntu dependencies remain separate system packages.
