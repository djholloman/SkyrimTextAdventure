# Skyrim: The Chronicles of the Dragonborn — GitHub Pages Edition

This edition runs the Python game engine in the visitor's browser using Pyodide. It uses GitHub Pages for static hosting; there is no Flask server, Render service, or backend account.

## Publish with GitHub Pages

1. Extract this ZIP.
2. Upload **the contents** of this folder to the root of your existing `SkyrimTextAdventure` repository (not the enclosing folder).
3. Commit the files to your default branch, usually `main`.
4. On GitHub, open **Settings → Pages**.
5. Under **Build and deployment**, choose **Deploy from a branch**.
6. Select branch `main` and folder `/ (root)`, then click **Save**.
7. Wait for the Pages deployment to finish. Your site will be available at:
   `https://djholloman.github.io/SkyrimTextAdventure/`

## Files

- `index.html` — game page and character creation
- `game.py` — Python game engine, executed by Pyodide
- `static/style.css` — Nordic-inspired responsive RPG styling
- `static/game.js` — browser controls and Pyodide bridge

## Notes

- Pyodide is loaded from its official CDN, so players need an internet connection on first load.
- Save games are stored in the visitor's own browser using localStorage. They are not shared between devices or browsers.
- GitHub Pages serves static files. No secrets, API keys, or server-side Python are needed.
- This is an adaptation of the supplied console game into a browser-choice interface. The original game used synchronous `input()`/`print()` loops; the browser edition uses discrete Python game actions and choice buttons.
- The game is a fan-made text adventure and is not affiliated with or endorsed by Bethesda Softworks.


## QA fixes and regression tests

The QA-tested build includes these fixes:

- Shop sales now consume one Sweetroll and pay 5 Septims; repeating the sale cannot create money.
- Successful combat retreats clear the enemy and the pending post-combat destination.
- Defeat clears active combat data.
- Invalid combat actions no longer trigger an enemy counterattack.
- Python return values are converted from Pyodide proxies into ordinary JavaScript values before rendering or saving.
- The Load button is available after the Python engine initializes, so an existing browser save can be loaded before creating a new character.

Run the included Python regression tests from the project folder:

```bash
python -m unittest discover -s tests -v
```

The tests cover character creation, shop sales, combat retreat, invalid combat actions, combat victory cleanup, and save/load round-tripping. JavaScript syntax was also checked with Node.js. The live Pyodide/browser integration should still be smoke-tested in a browser after publishing.


## Balance and mechanics

**Fus Ro Dah** deals 40 damage (ignoring defense) but needs a 3-turn recharge. It only appears once you learn it, is ready at the start of every fight, and shows as greyed-out while recharging.

**Healing** has four sources, so health is a resource to manage:

| Where | What | Cost |
|---|---|---|
| Alvor's blacksmith (Riverwood) | Healing Potion (+50 health) | 30 Septims |
| Sleeping Giant Inn (Riverwood) | Restores health and magicka | 15 Septims |
| Breezehome (Whiterun) | Restores health and magicka | Free |
| Arcadia's Cauldron (Whiterun) | Healing Potion (+50 health) | 30 Septims |

You can carry at most 4 Healing Potions. Buttons that can't be used (no magicka, no potion, shout recharging) are greyed out.

All of these numbers are constants at the top of `game.py` (`SHOUT_COOLDOWN`, `POTION_PRICE`, `POTION_CAP`, `INN_PRICE`, ...). `tests/test_balance.py` plays hundreds of seeded games and fails if the game becomes trivially easy or unwinnable, so re-run the tests after changing any of them.
