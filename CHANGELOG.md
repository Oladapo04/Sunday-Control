# Changelog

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
