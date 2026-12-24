# Changelog

## 2026-12-23 (Install and Score Fixes)

### Fixed
- **Mac and Linux installer.** A typo made `install.sh` stop before installing anything.
- **Scores in the game list.** Live and final games now show their scores. Before, they only showed the game clock.
- **Live status.** The scoreboard now says `LIVE` with the quarter and clock during a game.

### Added
- Demo GIF in the README.

## 2026-12-23 (Team Colors Update)

### Added
- **Team colors.** Each team's name, score, team totals and player stats now appear in that team's color on the watch screen. All 30 teams are included.
- **Readability check.** Dark team colors are brightened until they are easy to read. If two teams have similar colors, the away team switches to a different one.

### Fixed
- **Scoreboard alignment.** Team names, scores, game status and quarter scores are now centered, and the game time no longer touches the away score.
- **Gray team colors.** The previous update caused both teams to show up in gray on Windows.
- **Light terminal themes.** The app now always uses a dark background so white text never lands on white.
- **Dim text.** Quarter scores, tabs and hints use a lighter gray.
- **Startup crash.** The app no longer crashes on terminals that only support 8 colors.

### Changed
- Players on the court are now marked only by the green `*`, since every row uses the team color.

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
