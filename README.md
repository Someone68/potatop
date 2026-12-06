# potatop

a simple process viewer in your terminal (ptop for short).

# Installation

placeholder

# Features

- process list with kill shortcut
- system resource usage

# Roadmap

- process sorting/searching
- bars/graphs for system resource usage
- configurable layouts
- migrate from ansicolors to 256/truecolor

# Usage

- Run `ptop` in your terminal to open the app.
- Scroll through processes and press `x` to terminate.

# Development

requirements:

- python 3.11+ (deps installed automatically)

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
