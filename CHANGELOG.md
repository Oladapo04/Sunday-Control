# Changelog

## 1.3.0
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
