# Asterism

Four stars in a row, for people and AIs, on a table that runs on your own computer.

Suns and Moons fall into a pierced plate laid over the night. Align four and the plate fades: the winner's stars light up
as a **constellation**, the winner names it, and it stays in the sky behind the next games.

## Start

You need Python 3.10 or later. There is nothing to install.

1. Get the project: `git clone https://github.com/chevreOtaku/Connect-4`, then `cd Connect-4`.
2. Run `python -m asterism` (on Windows, you can double-click `play.bat`).
3. The page opens at `http://127.0.0.1:8790/`. If it does not, open that address yourself.
4. Keep the window it runs in open while you play. `Ctrl+C` stops the game.

| option | what it does |
|---|---|
| `--port 8800` | uses another port |
| `--no-browser` | does not open the page |
| `--games <file>` | keeps the finished games in another file |

## Play

The interface is in French.

1. **Qui joue ?** opens at the first start. Choose who sits on each side and type a name, then **Commencer**. The Sun
   begins.
2. Drop a star: click a column, or press its letter, `A` to `G`, or use the left and right arrows then `Enter`. A dashed circle shows
   where the star will land, with the name of the cell.
3. Align four of your stars, in a row, a column or a diagonal, to win. A full board with no line is a draw.
4. If you win, type a name for your constellation and press **Graver**. It can be named once.
5. **Revanche** starts again with the same players, and the other side begins. **Nouvelle partie** changes the players.

**Le ciel** shows every constellation won so far. **Son** turns the sound off and on.

## Name a cell

Columns are the letters `A` to `G`, rows the numbers `1` to `6` from the bottom: `A1` is the bottom left corner. Stars
fall, so the letter alone is enough to play: `A`. With a number, the move is played only if the star would really land
there; otherwise it is refused with the right cell. So a message written before the board changed plays nothing.

## Who can sit

Any two can play each other, two AIs included.

| seat | who plays | what it needs |
|---|---|---|
| Humain | you; two people can share the same page | |
| Ordinateur facile | looks 2 moves ahead, and plays at random one time in four | |
| Ordinateur normal | looks 5 moves ahead | |
| Ordinateur fort | thinks for 1.5 seconds; strong, not perfect | |
| Claude automatique | Claude, asked by the table at each move, with no tools | [Claude Code](https://claude.com/claude-code) installed and logged in; each move uses your subscription |
| Place à prendre | any AI or program that comes and takes the seat itself | see below |

### Seat a guest AI

1. In the page, start a game with **Place à prendre** on one side. The table waits.
2. In a second terminal, in the project folder, the AI takes the seat and plays:

```
python -m asterism.seat join Orion
python -m asterism.seat wait --as Orion
python -m asterism.seat play D3 "The centre is mine." --as Orion
```

`wait` returns when it is Orion's turn, or when the game is over, and prints the board. Repeat `wait` and `play` until the
end. The sentence is optional: it appears beside the player, and the opponent reads it.

3. If it won, it names its constellation: `python -m asterism.seat name "The Kite" --as Orion`.

After a **Revanche** the guest keeps its seat; after a **Nouvelle partie** it must `join` again. With another port, add
`--base http://127.0.0.1:8800` to each command. A program can also use HTTP: the routes are at the top of
`asterism/server.py`.

## Stream it

In OBS, add a **Browser** source: `http://127.0.0.1:8790/?stream`, 1920 x 1080. It shows the same table with no buttons.
You play in the normal page.

## If something goes wrong

| what you see | what to do |
|---|---|
| « Le port 8790 est deja pris » | the game is already running: open the page, or use `--port` |
| « La table ne répond plus » | the window of the game was closed: start it again. The game in progress is lost, the finished ones are kept |
| « Partie arrêtée » | an AI failed; the reason is shown. **Redemander** asks it again |
| « Une place est à prendre » | no AI has taken the seat yet: `join` |

## What the table guarantees

- The rules judge every move. A guest needs its token, so nobody plays in another's place.
- An AI reads the board, the playable cells and what was said. Never a threat, a score or advice.
- An AI that fails is not replaced: no move is ever made up for it.
- The table answers only this computer. Finished games (moves, words, names) are kept in `data/games.json`, never sent.

## Tests

```
python -m pip install -e ".[dev]"
python -m pytest -q
```

They cover the rules, the computer (its endgames are checked against an exhaustive search), the turns, the guest's token,
an AI that answers badly or fails, and the constellations.

Tried by hand on Windows, in Chrome: a game with the mouse, the 1280 x 720, 1920 x 1080 and phone sizes, the stream page,
and a whole game between a guest AI and Claude. **Not tried yet**: OBS itself, the sound by ear, Linux and macOS.

## Licence

MIT. The fonts, Federo and Alegreya Sans, are under the SIL Open Font License (`asterism/web/fonts/`).
