# Changelog

## 2026-12-23

### Added
- **Back button.** Press `B` or `Backspace` inside a game to return to the full list of games. The list reloads with the latest info and keeps your last game highlighted.
- `B all games` hint in the bottom bar.
- This changelog, plus the new key in the README.

### Fixed
- **Hard to read highlighted text.** The selected game, the "Select a Game" bar and the title bar inside a game now use black text on the light background. They were using bold black, which Windows Terminal draws as gray.
- **Team colors changing other colors.** Team colors were replacing the terminal's own bright green and bright yellow, so things like the tip-off time showed up in a team color. They now use their own color slots.

### Under the hood
- `main()` now loops between the game list and the new `watch_game()`.
- Each game gets its own background thread that stops when you go back, so an old game can't overwrite the one you're watching.
- Live data resets when a new game is opened.
