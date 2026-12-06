# potatop

a simple process viewer in your terminal (ptop for short).
![demo gif](https://github.com/Someone68/potatop/blob/main/demo.gif?raw=true)

## Quickstart

With pipx:

```bash
pipx install potatop
ptop
```

## Features

- process list with kill shortcut
- filtering processes
- sort by cpu, mem, pid, and more
- system cpu and memory usage

## Roadmap

- bars/graphs for system resource usage
- configurable layouts, configuration in general
- migrate from ansicolors to 256/truecolor

## Usage

- Run `ptop` in your terminal to open the app.
- The keybinds are listed at the bottom status bar. Currently, they are not configurable.

## Development

requirements:

- python 3.11.10+ (deps installed automatically)

```bash
git clone https://github.com/Someone68/ptop.git && cd ptop

# pep 668: set up venv
python -m venv .venv
source .venv/bin/activate # use activate.fish for fish shell

# install dependencies
pip install -e .

# run the app
ptop
```
