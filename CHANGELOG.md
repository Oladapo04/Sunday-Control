# Changelog

## 1.7.0
- Publisher: the installer, the Windows file details and the About line now say Oladapo Adeniji.
- One-click updates (Windows): "Update now" downloads the new version, checks it against the published checksum, installs it quietly and starts it again. If anything does not match, nothing is installed and the download page is offered instead.
- Songs and Slides are now one rail icon, "Songs & slides", with a Songs | Slides switch at the top. Nothing was removed.
- Theme editor: snap guides (edges and centres stick to the screen and to other items; hold Alt to move freely), and Export / Import of themes as files (pictures and videos are not inside the file).
- Bibles in other languages: accents, dots under letters and Hausa letters are ignored when searching and typing, so "olorun" finds "Ọlọ́run". Book names in Spanish, French, Swahili and Haitian Creole are understood. A Bible file with its own book names (Yoruba, Hausa, Igbo...) is placed by order when it has all 66 books, and you can type its own book names. Plain-text and CSV files with accents, and files saved as UTF-16 or Windows ANSI, now load.
- Scripture listening understands those book names too, spoken ("Mateo 5:3", "Farawa 1:1").
- Live translation (Settings -> Translation): the verse in a second language under the verse, and the preacher's words as captions on the Output (top or bottom). Yoruba, Hausa, Igbo, Spanish, French, Swahili, Haitian Creole and Nigerian Pidgin, using the AI already set up in Sermon setup (Claude, Gemini or Ollama). "Same language" shows captions without translating.

## 1.6.2
- Screens like ProPresenter: pick which display the Output and the Stage screen use. Each always fills its display; a display can only serve one of them (picking it for one takes it off the other).
- Output and Stage screen are on/off toggles in the header; Settings -> Screens has the same controls plus "Show each display's number".
- A close button (X) appears on a full-screen window whenever the mouse moves.
- The pre-service check moved from the header into Settings -> Pre-service check.
- Settings: the tabs now run down the left side in one straight list.
- Faster dialogs: removed the blur behind dialogs (slow on integrated graphics) and fixed dropdown lists that opened blank in dark mode.

## 1.6.1
- **Name bars now change with an effect.** When you show a different name bar while one is already on screen (for example Up next → Sermon, or Worship), the old text moves out and the new text moves in, instead of jumping. Choose Roll up, Slide across, Fade or Change instantly, and set the speed, in Settings → Lower thirds ("When the text changes"). It works for the saved names and for anything you type and show with "Show now".

## 1.6.0
- **A new look for the whole app.** Light by default, with dark one click away (the sun icon). Calmer colours, softer cards and a cleaner type scale on every screen and dialog.
- **Navigation is now an icon rail on the left.** Hover an icon to see its name. The top bar holds the status chips and the actions (Output, Stage screen, Phone, Plan, Reset panels, Settings, Light/Dark, Quit), also as icons with hover names.
- **Fewer things on screen.** Beside the live preview, four icons, each on its own: **Clear words**, **Clear background** (picture or video), **Take camera off** and **Black**. An icon fades when there is nothing for it to clear. Everything else (Show again, Previous scripture, Follow reading, queue item up/down, text size) is a row of icons under the preview. Scripture and lyrics now share **one pair of buttons, Full screen and Lower third**. Search tips and the preacher-calls settings in Sermon are folded away.
- **The phone remote is restyled** to match: bigger touch targets, grouped controls, follows the phone's light or dark mode.
- **Blank window recovery.** If the app's built-in web engine ever stops (the window turns blank), the page now reloads by itself and the problem is written to `error.log`. If it happens twice within a few minutes, the app switches to safe graphics on the next start (the same as starting it with `--safe-graphics`).

## 1.5.9
- **Video and pictures from the Media tab are now a background layer.** Scripture, lyrics, slides (full screen or lower third), name captions and the scrolling text appear on top of the playing video instead of replacing it.
- A full-screen **camera** also stays behind the words now.
- **Clear layers separately:** the **Clear** button still clears only the words (scripture, lyrics, slide), and the small arrow beside it ("Clear more" on the phone) opens a short menu: Clear words, Clear background, Clear camera, Clear all. *Black* still blacks everything. In the Media tab, "Hide" is now "Remove from screen".
- The buttons under the live preview (Clear and its menu, Black, Show again, Previous scripture, Follow reading, queue item up/down, text size) are now small icons in a vertical column beside the preview (item up/down and text size sit in a row under it). Hover an icon to see its name.
- Settings → Screen themes is reorganised into three columns: the theme list, a smaller preview with the add-item tools, and the settings. The window is wider on this tab and each column scrolls on its own, so nothing gets pushed off the screen.

## 1.5.8
- **Themes can now hold shapes, text, pictures and videos**, like a presentation program. Settings, Screen themes: add items, drag them on the preview, drag the corners to resize, and set colour, fade, border, roundness, see-through, turning, font and more.
- Each item sits behind or in front of the words, and can be moved up or down in the list.
- **Move and resize the verse area** (where the verse and its reference appear), for example words on the left and a picture on the right.
- A separate design for the **lower third bar** (your logo, an accent shape, and so on), drawn inside the bar.
- Works for scripture and lyrics, on the Output and in OBS. Built-in themes stay as they are; press "Make a copy to edit" first.

## 1.5.7
- **One OBS address does everything.** Settings, Streaming now shows a single address to put in OBS. It follows the app: full screen shows the theme background, a lower third shows only the bar (see-through, camera visible), names and titles appear on top, and nothing on screen (or Black) is see-through. The older words-only and lower-thirds-only addresses still work if you already use them.
- A name caption moves clear of a scripture lower-third bar instead of covering it.

## 1.5.6
- **Lower third no longer has a full-screen background.** Only the bar is drawn; the rest of the Output is plain black (fully transparent in the OBS clear output, so a camera or video shows through). Full-screen scripture and slides keep the theme background.

## 1.5.5
- **Scripture reference in a lower third has its own settings** (Settings, lower-third section): Above or Below the text, Left, Centre or Right, and a size as a percentage of the verse text (default 60%, so it is no longer bigger than the verse). The full-screen reference is still set in the theme.
- Themes: the full-screen reference can now also go Top left or Top right.

## 1.5.4
- **Highlight words** looks like selected text: a solid coloured band with square corners, no underline or bold. Neighbouring words of the same colour join into one band (spaces and commas included).
- Only the exact words you tap are highlighted, not every copy of the same word.
- Choose the colour (six ready colours, or any colour with "Other"). Words can have different colours; tap a word with another colour to change it.

## 1.5.3
- **Follow reading.** With Listen on, when the minister starts reading the verse after the one on screen, the app moves to it by itself (one verse at a time, or the next screen in several-verses view). It also catches a skipped verse. Button "Follow reading" on the Scripture tab; off by default.

## 1.5.2
- **Import PowerPoint now shows each slide exactly as PowerPoint draws it** (background photo, text boxes with their fonts, sizes and colours, pictures, logos, shapes, lines, tables, layout and master items). Nothing more, nothing less.
- Removed "Import pictures" and "Words only". PowerPoint slides are changed in PowerPoint and imported again.

## 1.5.1

- **Highlight words in the verse on screen.** On the Scripture tab, open "Highlight words on the screen" and tap the words the minister is stressing: they turn gold and bold with an underline on the Output (full screen, lower third and OBS). Tap a word again to remove it, or press Clear highlights. Highlights go away by themselves when the verse changes.

## 1.5.0

- **PowerPoint slides come in as pictures, exactly as they look in PowerPoint.** "Import PowerPoint..." on the Slides tab asks PowerPoint on the computer to draw every slide as a picture and makes a deck of picture slides in order (needs PowerPoint installed, on Windows).
- **Import pictures...** builds a deck from pictures you exported yourself (PowerPoint: File, Export, Change File Type, PNG, All slides). Pictures are put in slide order automatically (Slide2 before Slide10).
- The earlier text-only import is still there as **Words only...**.

## 1.4.9

- **Import a PowerPoint into the Slides tab.** Press "Import PowerPoint..." and pick a .pptx file. You get a new deck with one slide per PowerPoint slide: the title becomes the heading, the rest of the words become the slide text (table rows too), and a large picture becomes the background (or a picture slide if the slide has no words). Slides with nothing in them are left out. Fonts, colours, animations and charts are not carried over; you can restyle the deck in the Edit view.

## 1.4.8

- **Fixed: "Make the final note" could get stuck or fail without saying why.** If the AI service answered with something unexpected, the button stayed on "Writing the note..." forever. Now it always finishes, shows the reason on the Notes tab (it only appeared on the Flagged tab before), and gives a plain note made without AI so you are never left with nothing.
- Long sermons get up to five minutes to be written (it was 90 seconds).

## 1.4.7

- **"Psalm 49 and verse 20" now opens Psalm 49:20**, not Psalm 49:1. Also "Psalm 49, verse 20", "Romans 8 at verse 28" and the same said in two phrases ("Psalm 49" ... "and verse 20").
- **Quoted verses are matched over a wider window.** With live streaming the words arrive in short phrases, so a long verse that is read out (without its reference) is now also matched against the last few phrases together, not just the latest one.

## 1.4.6

- **Mac and Linux builds (new).** GitHub now also builds a Mac app (`Sunday_Control_Mac.zip`, Apple Silicon) and a Linux package (`Sunday_Control_Linux.tar.gz`) next to the Windows installer. They are new and tested only by automatic checks so far. If either fails to build, the Windows release still goes out.
- The app keeps its files in the right place on each system (Application Support on a Mac, `~/.config` on Linux), finds Chrome/Edge on a Mac, and sees Homebrew's ffmpeg.
- The "update" button opens the release page on Mac and Linux (it downloads the installer only on Windows).
- The download page and README have Mac and Linux steps.

- **Moves around the passage by voice.** When a scripture is on screen and the minister says "next verse", "previous verse", "go back a verse", "verse 17", "verses 4 to 7" or "chapter 5 verse 3" (no book name), the app opens that verse in the same book. It follows your "scriptures I hear" setting: opens by itself on Automatic, or adds it to the "heard" list to tap on Ask. Verses that do not exist in the chapter are ignored.

- **Live streaming with Deepgram.** While listening, the app now keeps one live connection to Deepgram, so words appear about a second after they are spoken (grey while Deepgram is still sure, then filed in the transcript). Scripture spoken by the minister is picked up much sooner. It reconnects by itself if the internet blips. Switch it off in Settings, Sermon, if you prefer the older piece-by-piece way.
- **Fixed:** pressing Listen with Deepgram chosen no longer asks for the Whisper program.

- **Previous scripture button.** If the wrong verse opens, press "Previous scripture" (on the Scripture tab and on the phone remote) to bring back what was on screen before. Press it again to flip back.

- **Stage screen for the minister.** The old timer screen is now a full stage display: the clock, the countdown for the current item, the verse or slide on screen now (sized to fit), what is next, and a big banner for messages.
- **Messages to the stage.** On the Timer tab, type a message or tap a quick one ("5 minutes left", "1 minute left", "Wrap up", "Slow down", "Come to the front") and it fills the stage screen until you clear it.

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
