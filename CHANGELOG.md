# Changelog

## 1.4.3

- **Safer Sundays.**
  - **Pre-service check:** a chip at the top (and a window) that checks the Output screen, Bible, ProPresenter, what is on the screen now, speech-to-words, microphone, internet, AI notes, video, disk space and backups, with a button next to each problem that takes you to the fix.
  - **Backups:** a copy of your settings, names, scrolling messages, songs, order of service and queue is saved automatically every day (last seven kept). Settings -> Backup also lets you save a copy to a USB stick, move to a new computer, and restore. Keys are only included if you tick the box.
  - **Back after a restart:** if the app closes while a scripture, name bar or scrolling text is on the screen, it offers to put it back the next time it opens.
  - **Setup guide:** on a brand-new install, five quick steps (Bible, speech, Output screen, microphone test, backups). You can open it again from Settings -> Backup.

- New: **Deepgram** as an online way to turn speech into words, for the live microphone and for recordings (Settings -> Sermon -> Turn speech into words with). It is much more accurate than Whisper on a small computer. Your key stays on your computer, the Whisper files and ffmpeg are not needed, and your list of names and the Bible book names are sent to it as hints. Whisper on this computer is still the default and works offline.

- The new logo is now built into the program, so the taskbar and window icon always show it (an old icon file can no longer override it). The app also gets its own taskbar identity on Windows.

- New logo: a sun rising over a sound-desk fader. It is the app icon, the installer icon, the tab icon and the logo in the top corner.
- New: a five-second opening screen with the logo when the app starts. A fader slides along the bottom while it loads. Click or press any key to skip it, or turn it off in Settings -> General.

- Tidier screens: the sermon **Setup** (Whisper files, speed, who writes the notes) now lives in **Settings -> Sermon**, and how lower thirds look (style, colour, position, size, the scripture bar, the scrolling-text look and the OBS address) is in **Settings -> Lower thirds**, (the live preview stays on the Lower thirds tab). The Sermon and Lower thirds tabs keep only what you use during the service, plus a button that opens the right Settings page.

- Recordings are transcribed more accurately: the sound is cleaned first (rumble and hiss removed, quiet speakers lifted), each piece is read without the earlier text as a hint (this stops it getting stuck repeating one sentence), repeated sentences are collapsed, "(speaking in foreign language)" and "(audience applauding)" style guesses are removed, and a piece that comes back as a loop is read again.
- Fixed: changing *Scripture shows as* or *Lyrics show as* no longer sends the scripture back to the first verse you searched. It stays on the verse you are on, and changing the lyrics setting never touches the scripture.
- Fixed: *Most characters on one screen* can now be set as low as 40 (it used to jump back to 150). There is a separate limit for lower thirds in Settings -> General.
- New: the scripture and lyrics lower third can sit at the **top or bottom** of the screen, and you choose its height and how solid the bar is (Lower thirds tab). It is also smaller by default (about a fifth of the screen). The name lower third can go top or bottom too.
- New: **Scripture the preacher calls** (Sermon tab). While you are listening with the microphone, a reference said out loud, such as "John 3:16", "John three sixteen" or "turn to Psalm 23", opens on the Output screen by itself. If the preacher reads or retells a verse without naming it, a green bar offers it and waits for you to press Show. You can change either to *Ask me first* or *Do nothing*. Uploaded recordings never open anything on screen. There is a "Try it" box to test without a microphone.
- New: a **How quickly words appear** choice in the Sermon tab's Setup. *Fast* (the new default) sends a piece every 3 to 8 seconds and reads it with a quicker Whisper setting, so spoken scripture reaches the screen sooner. *Balanced* and *Careful* keep the longer pieces for more accurate notes. The app also tells you when the computer is not keeping up.
- Improved: fewer wrong words. Whisper is now given the hard-to-spell Bible book names (Philippians, Habakkuk...) as a hint, and a book name it spells a little wrong ("Roman's 8", "Philipians 4") is still understood when a scripture is called.
- Improved: scripture numbers said with a strong accent and spelt as they sound ("John tree sixteen", "Romans eight tirty") are understood when a scripture is called.
- New: choose who writes the sermon notes (Sermon tab, Setup): **Claude**, **Gemini** (free key from Google AI Studio) or **Ollama** (free, runs on your own computer). Ollama waits until you press Stop, then reads the sermon in small sections so it does not slow down listening. The Check button tests the connection. The Setup panel no longer runs past the edge of the column.
- New: **Scrolling text**. A line of text that scrolls across the top or bottom of the Output screen (Lower thirds tab). Save messages, choose speed, size, colours and how solid the bar is. It also appears in the OBS lower-thirds-only source.
- New: the date now shows next to the time at the top of the app.
- New: *Distance from the edge* for the name lower third and for the scripture and lyrics bar.
- Fixed: a theme you picked in Settings -> Screen themes was undone when you pressed Save on the General tab. Save now only changes the theme if you changed it in General.
- Fixed: the Copy buttons in Settings -> Streaming now copy in the app window, and the Settings window stays the same size when you switch tabs.
- Simpler screens: the "(1/3)" counter is gone from the verse reference on the Output screen, and from the names of song slides that were split in two (a split slide is now just "Verse 4"). The strip of play-order chips on the Lyrics tab is only shown while you are editing a song.
- New look. A calmer graphite palette, one set of clean line icons in place of the emoji, tidier buttons, panels, tabs and dialogs, and sentence-case headings. The live preview gets a red rim when something is on the screen, and the keyboard shortcuts fold away until you need them. On smaller windows the tabs show icons only (the open tab keeps its name, and hovering shows the others).
- New: scripture and song lyrics can now be shown **full screen or as a lower third** (a bar at the bottom of the screen). Choose for each under *Show scripture on* in the live panel on the right; the change shows at once. Scripture in a lower third uses shorter screens so the words stay a readable size. Use it with the "Words only, see-through" OBS address to lay the words over your camera.
- New: **Streaming** tab in Settings. Three permanent addresses for an OBS Browser source: the whole Output screen, the words only on a see-through background, and the lower thirds only. They never change between Sundays and can only look at the screen, not control the app.
- New **Lower thirds** tab: show a name and title bar over the Output screen (scripture, lyrics, slides, video or blank). Save a list of people, choose one of three looks, a colour, the position and size, and have it hide by itself after a few seconds (or stay until you hide it).
- For livestreams: a see-through address (`/output?lt=only`) that you can add to OBS as a Browser source. It shows only the lower third.

## 1.2.0
- New: a "new version is ready" notice, like ProPresenter's. A blue bar appears at the top with **Download update**, **What's new**, **Later** and **Skip this version**. The app checks GitHub quietly (about 25 seconds after start, then every 12 hours). It only reads the newest release number, never installs anything by itself, and does nothing when offline.
- Settings → General → Updates: shows your version, a **Check now** button and a switch to turn the notice off.
- The installer now offers to close a running Sunday Control when you install an update.

## 1.1.1
- Fixed: if the Output window was closed by mistake, the Output button could not open it again (the app said it was open, but the window was only hidden). A closed pop-up window is now really closed, so the button opens a fresh one.

## 1.1.0
- **Video behind the words.** Pick a looping video in the Media tab and it plays behind scripture, song lyrics and other slides on the Output screen. Choose what it shows behind, how dark it is, and whether it also plays when the screen is cleared. A song or slide can also use its own video as its background.
- **Videos now play in the app window.** The built-in browser engine cannot play H.264 (.mp4) video, so videos are converted to WebM automatically when you add them (the Windows download includes the converter). Videos you added earlier have a Convert button in the Media tab.
- Words get a soft shadow when a video is behind them so they stay readable.

## 1.0.3
- Pop-up questions now use the app's own "Sunday Control" dialog instead of the standard web one with the long address in its title (1.0.2 fell back to the standard one on some PCs).

## 1.0.2
- Fixed confirm, alert and input pop-ups (delete questions and similar) not appearing in the app window in 1.0.1. If the app's own pop-up cannot open, it now uses the standard one and records the reason in `error.log`.

## 1.0.1
- Fixed pop-up questions ("Delete this song?" and similar) showing dark text on a dark background in the app window. They now use a normal, readable dialog titled "Sunday Control".

## 1.0.0
- First public release as a standalone Windows app with its own built-in browser engine (no Edge, Chrome or internet needed).
- Scripture, service timer, ProPresenter link, slides, song lyrics, camera and sound input, quotes, sermon transcription, media library, phone remote.
- Fixed "too many values to unpack" when a Bible reference was written in a longer form.
- The app no longer shuts itself down after a quiet spell or after the computer sleeps.
- Settings now live in `%APPDATA%\Sunday Control` (older settings are copied across on first start).
