# Termiball

Follow live NBA games from your terminal, with scores, box scores and play-by-play.

![Termiball showing the game list, then the box scores for a Pistons at Thunder game](docs/demo.gif)

I built this as a low-distraction way to keep up with a game while still seeing every player's stats. It's one Python file, so it's easy to change to your liking.

## Features

- Every NBA game on today's schedule, with live and final scores
- Box scores for both teams, with a `*` next to players on the court
- A play-by-play feed, newest first
- Team colors for all 30 teams, adjusted so they stay readable on a dark background
- Refreshes on its own every 15 seconds

## Install

You need Python 3.7 or newer.

**macOS or Linux**

```
curl -fsSL https://raw.githubusercontent.com/NeelPPatel05/Termiball/main/install.sh | bash
```

**Windows** (in PowerShell)

```
irm https://raw.githubusercontent.com/NeelPPatel05/Termiball/main/install.ps1 | iex
```

Then restart your terminal and run `termiball`.

**Or run it without installing**

```
git clone https://github.com/NeelPPatel05/Termiball
cd Termiball
python termiball.py
```

On Windows, run `pip install windows-curses` first.

## Controls

| Key | In the game list | In a game |
|---|---|---|
| `↑` `↓` or `K` `J` | Move | |
| `Enter` | Open a game | |
| `1` `2` | | Home and away box scores |
| `3` | | Play-by-play |
| `B` or `Backspace` | | Back to all games |
| `Q` | Quit | Quit |

## How it works

The interface is built with `curses`, and the data comes from ESPN's public API. Each game you open gets its own background thread that fetches updates, so the screen stays responsive. The thread stops when you go back, so an old game can't overwrite the one you're watching.

See the [changelog](CHANGELOG.md) for recent changes.

## Troubleshooting

- **"No NBA games scheduled today":** there are no games, or ESPN's API isn't responding. Try again later.
- **Colors look wrong:** use a terminal with 256 colors, like Windows Terminal or iTerm2.
- **`No module named '_curses'` on Windows:** run `pip install windows-curses`.
- **`curl` not found:** install it. It already comes with macOS and Windows 10 or newer.
