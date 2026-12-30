# ScrutifAI community packs

A free list of programs for ScrutifAI computers, made by the community.

A ScrutifAI computer is a Linux desktop (Debian 13) that an AI agent works on. A pack is a small folder of text
files that tells your PC how to install one program on those computers. ScrutifAI has packs of its own. The packs
in this list are made by other people.

## Read this before you install a pack

- These programs are made by other people, not by ScrutifAI.
- ScrutifAI has not checked them for safety.
- The automatic checks only test the format of a pack and that its program starts. They do not test what the
  program does.
- You use a pack at your own risk. There is no warranty.
- A pack works on your own PC only. ScrutifAI's servers never install a pack from this list.

A pack's install script runs when your PC builds its desktop image. The program then runs inside the computers
ScrutifAI starts on your PC. It can read the files you give those computers and it can use the internet from them.
Install a pack only if you trust its author. The author is named in the pack's `pack.json`.

## How to install a pack

You need ScrutifAI on your own PC. Then use one of these two ways.

1. In a terminal:

   ```
   npx scrutifai apps add community/<name>
   ```

   For example: `npx scrutifai apps add community/visidata`

2. In the ScrutifAI app on your own PC: open the Community page and choose the pack.

ScrutifAI shows a warning and asks you first. Then your PC downloads the pack and builds it into its computers. The
next computer you start has the program.

## What is in this list

| Path | What it is |
| --- | --- |
| `packs/<name>/` | One folder per pack: `pack.json` (what the pack is) and `install.sh` (how it installs). |
| `index.json` | The list the app reads. It names every file of every pack with its size and sha256. |
| `removed.json` | Packs that were taken off the list, each with the reason. The app refuses to install them. |
| `reserved.txt` | The names of ScrutifAI's own packs. A community pack cannot use one of these names. |
| `tools/` | The scripts that check the packs and write `index.json`. |

To see what a pack does before you install it, read its `install.sh`. It is a short script.

## How to report a pack

If a pack does harm, is broken, or is not what it says it is, open an issue:
https://github.com/scrutifai/packs/issues/new?template=report-a-pack.md

Name the pack and say what happened. A maintainer can remove a pack at any time. A removed pack goes into
`removed.json`, and the app then refuses to install it.

## How to add a pack

See [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

The tools of this list (the files in `tools/` and `.github/`) are under the MIT licence. See [LICENSE](LICENSE).

The files of a pack (`pack.json`, `install.sh` and anything else in its folder) are under the MIT licence too.

The program a pack installs has its own licence. The pack names it in its `pack.json`.

The names of the programs belong to their makers. A pack is not made, checked or endorsed by the maker of the
program it installs. It only tells your PC where to download that program from.
