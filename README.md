# Sunday Control

A free church-service operator console for Windows (and, new, Mac and Linux). It runs on your own computer, in its own window, **with no internet needed**, and sits alongside ProPresenter (or works on its own).

![Song lyrics on the output screen](docs/img/lyrics.jpg)

## What it does

- **Scripture** - type "heb 11:6" or "1 cor 13:4-7" and it appears on the output screen. Several Bible versions, word search.
- **Slides** - simple editable decks with a heading and body, each with its own font and colour.
- **Lyrics** - songs split into slides, play order, a set list that moves on to the next song.
- **Timer and order of service** - countdown for each item, a stage-monitor timer screen.
- **ProPresenter link** - send scripture, quotes and cues to ProPresenter, or show them on Sunday Control's own output.
- **Camera and sound input** - show a camera or microphone on the output screen.
- **Sermon** - live transcription on your PC (whisper.cpp), flagged quotable lines, notes. Optional Claude notes if you add your own key.
- **Quotes** - send a flagged quote to the screen with one click.
- **Phone remote** - control it from a phone on the same Wi-Fi.
- **Lower thirds** - a name and title bar that slides in over the Output screen (three looks, your colour, auto-hide). Also works as a see-through OBS browser source for livestreams.
- **Scripture the preacher calls** - while listening to the sermon, a spoken reference ("John 3:16", "turn to Psalm 23") opens on the Output screen by itself, and a verse that is read or retold without a reference is offered for you to approve.
- **Notes by Claude, Gemini or Ollama** - pick the one you have: a Claude key, a free Gemini key, or Ollama running on your own computer.
- **Scrolling text** - a line of announcements that scrolls along the top or bottom of the Output screen (Lower thirds tab). You choose the speed, size and colours.
- **Video behind the words** - a looping video behind scripture, lyrics and slides on the Output screen.
- **Media** library, themes, and a live-output panel on every tab.

Everything runs locally. Nothing is sent anywhere unless you switch on the optional Claude notes yourself.

## Install (Windows 10 or 11, 64-bit)

1. Open the [Releases page](../../releases/latest) and download **Sunday_Control_Setup.exe**.
2. Run it. It installs for your own account (no administrator password needed) and adds a Start-menu entry.
3. Windows may say "Windows protected your PC" because this app is not code-signed. Click **More info**, then **Run anyway**.

Prefer no installer? Download **Sunday_Control_Portable.zip**, unzip it anywhere (a USB stick is fine) and run `Sunday_Control.exe`.

The window uses its own built-in browser engine, so it does not depend on Edge, Chrome or the internet. That is why the download is a few hundred MB.

### Mac (new, Apple Silicon)

1. Download **Sunday_Control_Mac.zip** from the [Releases page](../../releases/latest) and unzip it. Drag **Sunday_Control** into your Applications folder.
2. The first time, **right-click it and choose Open**, then press Open again. (The app is not signed by Apple, so a double-click is refused once.) If the Mac says it is damaged, open Terminal and run `xattr -dr com.apple.quarantine /Applications/Sunday_Control.app`.
3. Allow the **microphone** when the Mac asks.
4. For video conversion and recordings, install ffmpeg once: `brew install ffmpeg`.

### Linux (new, 64-bit, Ubuntu 22.04 or newer)

1. Download **Sunday_Control_Linux.tar.gz** and unpack it: `tar xzf Sunday_Control_Linux.tar.gz`.
2. Run `./Sunday_Control_Linux/install.sh` once to add it to your applications menu, or start `Sunday_Control_Linux/Sunday_Control/Sunday_Control` directly.
3. For video conversion and recordings: `sudo apt install ffmpeg`.

The Mac and Linux versions are new and have so far only been tested by automatic checks, not on a church computer. ProPresenter itself runs on Mac and Windows only, so the ProPresenter links work only where it runs. Please [report anything odd](../../issues).

## Videos

Add pictures and videos in the **Media** tab. The app window can play WebM video, but not H.264 (the usual `.mp4`), so the app **converts videos to WebM for you** when you add them. Conversion takes about as long as the video lasts and you can keep working while it runs. Videos added before this feature show a **Convert** button.

To put a video behind the words, go to **Media → Video behind the words**, choose a video, and tick where it should play (scripture, song lyrics, other slides). A song or slide can also use its own video: in its editor choose **A picture or video** as the background. Tip: use a short, smooth, not-too-bright loop and raise **Darken** if the words are hard to read. The background video is shown on Sunday Control's own Output screen, not in ProPresenter.

## First run

1. **Load a Bible.** Open **Settings → Bible** and choose a Bible file (`.json` or `.sqlite`). The free KJV from [scrollmapper/bible_databases](https://github.com/scrollmapper/bible_databases) works. No Bible text is bundled with the app, so you can use the versions your church is licensed for.
2. **Open the output screen.** Click **Output**, drag that window to the projector, double-click it for full screen.
3. **Optional: ProPresenter.** On the ProPresenter tab, enter the address and port shown in ProPresenter's *Network* settings.
4. **Optional: phone remote.** Click **Phone** and open the address it shows in your phone's browser. The first time, allow the app through Windows Firewall on *private* networks.

## Full screen or lower third

In the live panel on the right, **Scripture shows as** and **Lyrics show as** each have a **Full screen** and a **Lower third** button. In a lower third the words sit in a bar at the bottom of the screen, using the colour you chose on the Lower thirds tab. You can change it while something is live.

## Using it in OBS (livestream)

Open **Settings → Streaming**. In OBS add **one** *Browser* source, paste the address and set the size to 1920 x 1080. That single address follows what you choose in the app: full-screen scripture, lyrics and slides show with the theme background; a lower third shows only the bar over your camera; names and titles appear on top; and when nothing is on screen (or Black is pressed) it is see-through. The address never changes between Sundays, and it can only look at the screen, not control the app. OBS has to be on the same PC. Videos behind the words play in OBS once they have been converted by the app.

To show a name on screen, open the **Lower thirds** tab, type a name and title and press **Show now**, or **Save to the list** and press **Show** next to it later. For a livestream, use the same single OBS address as above; names appear on it as a see-through lower third.

## Sermon transcription (offline)

The Sermon tab needs two free extras, kept outside the installer because they are large:

- **whisper.cpp** (`whisper-cli.exe`) and a model file such as `ggml-large-v3-turbo.bin` (best accuracy) or `ggml-small.en.bin` (faster PC).
- **ffmpeg**, only if you want to transcribe recordings.

Open **Sermon → Setup → Find them for me** and the app searches your PC for them, or point it at the files yourself.

## If something goes wrong

| Problem | Try |
|---|---|
| The window is blank or glitchy | Start **Sunday Control (safe graphics)** from the Start menu. |
| You would rather use Edge or Chrome | Start **Sunday Control (browser window)**. |
| The microphone or camera is not found | Windows **Settings → Privacy → Microphone / Camera** → allow desktop apps. |
| The app does not start at all | Look in `%APPDATA%\Sunday Control\error.log` and [open an issue](../../issues) with its contents. |

Your songs, slides, settings and media live in `%APPDATA%\Sunday Control`. Copy that folder to move to another PC.

## Run or build from source

```bash
pip install -r requirements.txt
python src/sunday_control.pyw          # opens the app
python src/sunday_control.pyw --browser  # use Edge/Chrome instead of the built-in engine
```

Without PySide6 installed it still runs and opens in a browser app window.

To build the app yourself: on Windows `build\build_windows.bat`; on a Mac or Linux `pip install -r requirements.txt pyinstaller && python build/build.py` (needs Python 3.10+). To make the installer, also install [Inno Setup](https://jrsoftware.org/isinfo.php) and compile `installer/sunday_control.iss`.

## Publishing a new version

GitHub builds the installer for you:

1. Change `APP_VERSION` in `src/sunday_control.pyw` (and add a line to `CHANGELOG.md`).
2. Commit, then `git tag v1.0.1` and `git push origin main v1.0.1`.
3. After a few minutes the **Releases** page has the installer, the portable zip and a checksum file.

The build checks that the built-in browser engine is packed and that the app starts before it publishes anything.

The download website is the `docs/` folder: in the repository's **Settings → Pages**, choose *Deploy from a branch*, branch `main`, folder `/docs`.

## Privacy

Sunday Control collects nothing and has no analytics. Your data stays in `%APPDATA%\Sunday Control`. When it is online it asks GitHub whether a newer version exists, so it can show a "new version ready" notice (it sends nothing about you, never installs anything by itself, and you can turn it off in Settings). The other things that use the network are the ones you switch on yourself: the optional Claude notes (sends the sermon text to Anthropic using your own key), the ProPresenter link, and the phone remote. Full details: [privacy page](https://oladapo04.github.io/Sunday-Control/privacy.html).

## Code signing policy

Free code signing provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

- Signed releases are built only from this repository by the GitHub Actions workflow in `.github/workflows/release.yml`, from a tagged commit.
- Publisher: Oladapo Adeniji.
- Committers and reviewers: [Oladapo04](https://github.com/Oladapo04). Approvers: [Oladapo04](https://github.com/Oladapo04).
- A release that is not signed yet shows Windows' "unknown publisher" warning; click **More info**, then **Run anyway**. Checksums are published with each release.
- Privacy: see above.

## Notes

- Not affiliated with ProPresenter / Renewed Vision.
- The Windows download includes [FFmpeg](https://ffmpeg.org/) (an LGPL build from [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds)), used only to convert videos. FFmpeg is copyright the FFmpeg developers; its licence file is in the `ffmpeg` folder of the app.
- Built with Python and Qt for Python (PySide6, LGPL). The program is MIT licensed - see `LICENSE`.
