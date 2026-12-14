# Paper Parade

An original cut-paper holiday demo for the Zeal 8-bit Computer and Zeal Video Board 1.0.0. Six scenes carry a gold spark from December 2026 to midnight on January 1, 2027. Opus drew the indexed GIF artwork. Opus also co-composed the four-voice Zeal Music Tracker score. The Hanukkah scene plays “Shamash Bulgar” in D freygish. Christmas brings in “Deck the Halls” with high answering bells. The Las Posadas scene trades a solo call for an answer in thirds, and “Lantern Tune” pairs a pentatonic melody with delayed plucked notes before the midnight countdown. The score includes the sound effects.

## Run

Extract the playable package into one directory on a Zeal OS volume. It contains the `parade` executable and seven `.zar` archives. Change into that directory and run:

```text
./parade
```

Allow the opening load to finish. The show plays once for about 1 minute and 29 seconds, then returns to the shell. Press Escape to leave during playback.

The build targets a 10 MHz Zeal system with 512 KiB RAM, a ZVB with RPU, and a Zeal OS version with page allocation. The show allocates 24 extra 16 KiB pages. Five scene changes move cached graphics to video memory behind the curtain, in verified DMA transfers of up to 1 KiB per refresh. A readback mismatch switches background transfers to CPU copies. The CPU uploads sprite graphics and checks the stored graphics against the build during loading.

## Build

From the project directory with the Zeal Development Environment installed:

```sh
zde cmake
```

Copy the contents of `bin/` to one directory on the target. It contains the `parade` executable and all seven ZAR archives. The linker writes `parade.ihx` and `parade.map` to `debug/`.

The source GIFs and ZMT score live in `assets/`. The normal build converts the supplied GIFs with the SDK's `gif2zeal` tool and packages them with Zeal Archiver. Each scene archive contains its tiles and tilemap. The shared theater archive contains the sprite sheet, palette and score. To regenerate the original GIFs or music, run:

```sh
python3 tools/gen_art.py  # requires Pillow
python3 tools/score.py
zde cmake
```

## Timing

The score plays 28 two-bar phrases from 16 reusable 32-row patterns. ZMT arrangement effects select 20, 24 or 28 frames per quarter note. The program keeps the song packed and decodes the upcoming row into one shared SDK pattern. Scene boundaries follow the first sounded row of each movement.
