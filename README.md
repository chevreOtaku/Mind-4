# Mind 4

Four stars in a row, for people and AIs, on a table that runs on your own computer.

Suns and Moons fall into a pierced plate laid over the night. Align four and the plate fades: the winner's stars light up
as a **constellation**, the winner names it, and it stays in the sky behind the next games.

Three more games share the same table: a [**minesweeper**](#the-minesweeper), alone or with a chat on the same plate, and
[**Hidden Sun**](#hidden-sun), a secret French word to find by how close yours are in meaning, and [**Eclipse**](#eclipse), a
hangman where each mistake pushes the moon over the sun.

## Start

You need Python 3.10 or later. There is nothing to install.

1. Get the project: `git clone https://github.com/chevreOtaku/Mind-4`, then `cd Mind-4`.
2. Run `python -m mind4` (on Windows, you can double-click `play.bat`).
3. The page opens at `http://127.0.0.1:8790/`. If it does not, open that address yourself.
4. Keep the window it runs in open while you play. `Ctrl+C` stops the game.

| option | what it does |
|---|---|
| `--port 8800` | uses another port |
| `--no-browser` | does not open the page |
| `--vote-seconds 20`, `--challenger-seconds 45` | the two clocks of the chat |
| `--games <file>` | keeps the finished games in another file; those of the other games go beside it, in `mines.json`, `sun.json` and `eclipse.json` |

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
| Claude Haiku, rapide | the same with the smallest Claude: quicker, cheaper, plays less well | the same |
| Le chat | the viewers of a stream: a vote, or one challenger | a program that forwards the messages, see below |
| Place à prendre | any AI or program that comes and takes the seat itself | see below |

### Seat a guest AI

1. In the page, start a game with **Place à prendre** on one side. The table waits.
2. In a second terminal, in the project folder, the AI takes the seat and plays:

```
python -m mind4.seat join Orion
python -m mind4.seat wait --as Orion
python -m mind4.seat play D3 "The centre is mine." --as Orion
```

`wait` returns when it is Orion's turn, or when the game is over, and prints the board. Repeat `wait` and `play` until the
end. The sentence is optional: it appears beside the player, and the opponent reads it.

3. If it won, it names its constellation: `python -m mind4.seat name "The Kite" --as Orion`.

After a **Revanche** the guest keeps its seat; after a **Nouvelle partie** it must `join` again. With another port, add
`--base http://127.0.0.1:8800` to each command. A program can also use HTTP: the routes are at the top of
`mind4/server.py`.

## Let a chat play

Choose **Le chat** on one side. Two ways to play:

- **The vote.** Viewers write a cell, `D3` or `D`. The first voice starts a 20 second clock, then the most wanted cell is
  played. One vote per viewer, and the last one counts. In a tie, the cell asked for first wins. Nobody votes: the game
  waits.
- **The challenger.** Viewers volunteer with `!defi` and appear on screen with a number. The host picks one, and only that
  viewer's cells count, played at once. After 45 silent seconds the chat votes for that one move, then the challenger
  plays again. The duel ends with the game.

| who | writes | what it does |
|---|---|---|
| a viewer | `D3` or `D` | votes, or plays if they are the challenger |
| a viewer | `!defi` | asks to be the challenger |
| the host | `!challenger 2` or `!challenger Name` | starts the duel with this volunteer |
| the host | `!vote` | gives the seat back to everybody |
| the host | `!nom The Kite` | names the constellation when the chat wins |

Try it with no stream: start a game with **Le chat**, then run `python -m mind4.fakechat` in a second terminal.
Invented viewers vote, and what you type there is sent as the host.

**This project does not connect to Twitch or YouTube.** Your own program forwards each message:

```
POST http://127.0.0.1:8790/api/chat    {"user": "Luciole", "text": "D3"}
POST http://127.0.0.1:8790/api/chat    {"user": "me", "text": "!challenger 2", "host": true}
```

Set `host` from the account that wrote the message, never from its name or its text. The `user` is shown on screen: send a
nickname you have already checked. Nothing else a viewer writes is ever shown.

## The minesweeper

Press **Démineur**, or open `http://127.0.0.1:8790/mines.html`. Ten black holes are hidden behind a 9 x 9 plate, cells `A1`
(bottom left) to `I9`. An open cell shows as many stars as there are black holes around it. Open every other cell to win.

- **Alone**: choose one player, and **Personne** on the other side. One life.
- **Two on the same plate**: three lives each. Both choose at the same time, in secret. Then the page shows both choices, opens
  one, then the other, and tells who opened what. Nobody sees the other's choice, nor what they say, before that. A player with
  no life left is out and watches the other finish; the game is lost when both are out.
- **With the chat**: viewers vote for a cell while the other player chooses. The 20 second clock starts at the first vote, or
  when the player has chosen. If nobody votes, only the player's cell opens. A slow player keeps the vote open.

The first turn never hits a hole, and always opens an area. Click a cell, or use the arrows then `Enter`. There are no flags.

The seats are the same (a human, Claude, a guest, the chat) with two programs instead of the three levels: **Ordinateur
prudent** always opens the cell least likely to hide a hole, from what is visible only; **Ordinateur au hasard** opens any cell.

For a guest or the made-up chat, add `--game mines`; for HTTP, use `/api/mines/` instead of `/api/`:

```
python -m mind4.seat join Orion --game mines
python -m mind4.seat wait --as Orion --game mines
python -m mind4.seat play D3 "I trust this one." --as Orion --game mines
python -m mind4.fakechat --game mines
```

There is no challenger and no host command here: every viewer votes.

A guest is never told the votes. The stream page does show them, so an AI that watches the screen, or reads
`/api/mines/state`, would see them.

## Hidden Sun

Press **Soleil caché**, or open `http://127.0.0.1:8790/sun.html`. A French word hides behind the sun. Say a word: it becomes a
planet, and its **temperature** says how close it is to the secret by its *meaning*, never its spelling. 100° is the secret, 0°
is far, below 0° has nothing to do with it. For « fantôme », « hanté » is at 91°, « sorcière » at 63°, « forêt » below 0°. Among
the 1000 closest words the page also gives its place: « 12e plus proche ».

- **Alone or two**: both look for the same word. You choose at the same time, in secret; then the words appear one after the
  other. You can both find it in the same turn.
- **With the chat**: each viewer writes one word. After 20 seconds the hottest one is played, with its author's nickname.
  Before that the page only shows how many words were proposed.
- **Stuck?** After 10 turns the first letter and the length appear (`F _ _ _ _ _ _`), then a letter more every 5 turns.
- After 40 turns the game is lost and the word is shown.

Write one word: a noun, a verb or an adjective. Accents and capitals do not matter, feminines and plurals are accepted, and
another form of the secret (« sorcière » for « sorcier ») finds it. A word already said is refused, whatever its form. The game knows
16,000 words; vulgar and hateful ones are left out, so a chat has a hard time putting them on screen; check the list yourself if your stream must be spotless.

**Ordinateur** says neighbours of the hottest words. It reads what everybody sees, never the secret.

For a guest, the made-up chat or HTTP: `--game sun`, and `/api/sun/`. `play` takes a word:
`python -m mind4.seat play bateau --as Orion --game sun`.

The temperatures come from how words are used together in a large collection of French web pages. They are only an
approximation: now and then a word is colder than you would expect.

## Eclipse

Press **Éclipse**, or open `http://127.0.0.1:8790/eclipse.html`. It is a hangman with no hanged man: find a French word letter by
letter; each mistake costs a life and pushes the moon a little more over the sun.

- **Alone**: seven lives. **Two on the same word**: five lives each. You choose at the same time, in secret; then the letters are
  played one after the other, and each one keeps the colour of who found it. With no life left you watch the other finish. The
  eclipse is total when nobody has a life left.
- **With the chat**: viewers vote by writing one letter. They cannot write a whole word.
- Press a letter on the page or on the keyboard. Accents do not count: `E` also shows É, È and Ê.
- If you know the word, write it whole. A wrong word costs a life; one that does not fit the letters shown is refused, for free.

The words have five letters or more, singular nouns or infinitives, from the same list as Hidden Sun. **Ordinateur fort** says the letter that most words of the
dictionary still allow; **Ordinateur facile** does so one time in two. Both read only what everybody sees.

For a guest, the made-up chat or HTTP: `--game eclipse`, and `/api/eclipse/`. `play` takes a letter or the word:
`python -m mind4.seat play E --as Orion --game eclipse`.

## Choose the word yourself

In Hidden Sun and Eclipse, the window **Qui joue ?** has a field for the secret word. What you type is masked, and the others look for it:
the chat, Claude, a guest. Leave a seat to them, not to yourself. The word must be in the game's dictionary; any form will do
(« sorcières »). **Rejouer** draws a word at random; to choose another, press **Nouvelle partie**.

The word stays inside the game until the end, but it is kept with the finished game in `data/`.

## Stream it

In OBS, add a **Browser** source: `http://127.0.0.1:8790/?stream`, 1920 x 1080. It shows the same table with no buttons.
The others are at `/mines.html?stream`, `/sun.html?stream` and `/eclipse.html?stream`.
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
- The table answers only this computer. Finished games (moves, words, names) are kept in `data/`, never sent.

## Tests

```
python -m pip install -e ".[dev]"
python -m pytest -q
```

They cover the rules, the computer (its endgames are checked against an exhaustive search), the turns, the guest's token,
an AI that answers badly or fails, the vote, the challenger, the constellations, and the minesweeper: its secret choices, its
lives, and its odds, checked against every possible arrangement on small plates; and Hidden Sun: its dictionary, its
temperatures, and that nothing shown gives the secret away; and Eclipse, in the same way.

Tried by hand on Windows, in Chrome: a game with the mouse, the 1280 x 720, 1920 x 1080 and phone sizes, the stream page,
a whole game between a guest AI and Claude, and a game with the made-up chat; for the minesweeper, a game with the mouse,
one between a guest and the made-up chat, and one with Claude; for Hidden Sun and Eclipse, turns typed in a driven browser and whole games
played by Claude Haiku. **Not tried yet**: a real chat, OBS itself, the sound by ear, Linux and macOS.

## Licence

The code is under the MIT licence. The fonts, Federo and Alegreya Sans, are under the SIL Open Font License (`mind4/web/fonts/`). The words of Hidden Sun and Eclipse and
their temperatures come from Lexique 3 (New, Pallier and colleagues, <http://www.lexique.org>) and from the French word embeddings of
Jean-Philippe Fauconnier (<https://fauconnier.github.io/>), and are shared under CC BY-SA 4.0: see `mind4/words/LICENSE.md`.
