#!/usr/bin/env bash
# Exercise launcher.
#
#   ./run.sh    pick an exercise with ↑/↓ (or j/k), Enter to run it, q or Esc to quit
#
# Every .py file of the repository is listed, grouped by folder. Labels come from
# the folder's markdown: its "# Title" for the folder, "## Exercice N · Title" for
# exN.py. A script whose folder (or a parent folder) holds a requirements.txt runs
# in .venv/, which is created and filled with those requirements on first use.

[ -n "${BASH_VERSION:-}" ] || exec bash "$0" "$@"
set -u

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
VENV=$ROOT/.venv

BOLD=$'\e[1m' DIM=$'\e[2m' RESET=$'\e[0m'
CYAN=$'\e[36m' GREEN=$'\e[32m' YELLOW=$'\e[33m' RED=$'\e[31m'

# Time to wait for the rest of an arrow key's escape sequence. Fractional
# timeouts need bash 4+ (macOS still ships bash 3.2).
ESC_TIMEOUT=0.05
(( BASH_VERSINFO[0] >= 4 )) || ESC_TIMEOUT=1

# One entry per menu line. KIND: section, item or blank. TEXT: folder or file
# name. NOTE: title shown next to it. FILE: the item's path from the repo root.
KIND=() TEXT=() NOTE=() FILE=()
NAME_WIDTH=0 FIRST=0 LAST=0
SEL=0 OFFSET=0 UI_ACTIVE=0 KEY="" PY=""

add_line() { KIND+=("$1"); TEXT+=("$2"); NOTE+=("$3"); FILE+=("$4"); }

# --------------------------------------------------------------------------- #
# Discovery
# --------------------------------------------------------------------------- #

# Title of folder $1: the first "# heading" of its markdown files.
folder_title() {
  local md line
  for md in "$ROOT/$1"/*.md; do
    [[ -f $md ]] || continue
    line=$(grep -m1 '^# ' "$md") && { printf '%s' "${line#\# }"; return; }
  done
}

# Title of script $2 in folder $1, when it is numbered (ex1.py, ex01_fibonacci.py,
# exercice3.py...): the matching "## Exercice N · Title" heading of the folder.
exercise_title() {
  local line
  [[ $2 =~ ^ex[a-z]*_?0*([0-9]+)[^0-9] ]] || return 0
  line=$(cat "$ROOT/$1"/*.md 2>/dev/null |
    grep -m1 -E "^#+ *Exercice +0*${BASH_REMATCH[1]}([^0-9]|$)") || return 0
  if [[ $line == *"· "* ]]; then printf '%s' "${line#*· }"; else printf '%s' "${line#\#* }"; fi
}

# Fill the menu with every .py file, skipping hidden folders, virtualenvs and
# private modules (_*.py), sorted by folder then by name (ex2 before ex10).
discover() {
  local dir name prev=""
  while IFS=$'\t' read -r dir name; do
    if [[ $dir != "$prev" ]]; then
      (( ${#KIND[@]} )) && add_line blank "" "" ""
      add_line section "$dir" "$(folder_title "$dir")" ""
      prev=$dir
    fi
    add_line item "$name" "$(exercise_title "$dir" "$name")" "$dir/$name"
    (( FIRST )) || FIRST=$(( ${#KIND[@]} - 1 ))
    LAST=$(( ${#KIND[@]} - 1 ))
    (( ${#name} > NAME_WIDTH )) && NAME_WIDTH=${#name}
  done < <(
    cd "$ROOT" &&
      find . -mindepth 1 \( -name '.*' -o -name __pycache__ -o -name venv -o -name node_modules \) -prune \
        -o -type f -name '*.py' ! -name '_*' -print |
      awk '{ sub(/^\.\//, ""); d = $0
             if (sub(/\/[^\/]*$/, "", d)) f = substr($0, length(d) + 2); else { d = "."; f = $0 }
             print d "\t" f }' |
      LC_ALL=C sort -t "$(printf '\t')" -k1,1 -k2,2V
  )
}

# --------------------------------------------------------------------------- #
# Menu
# --------------------------------------------------------------------------- #

# Alternate screen, hidden cursor, no line wrapping (long lines are clipped).
enter_ui() { printf '\e[?1049h\e[?25l\e[?7l'; UI_ACTIVE=1; }
leave_ui() { (( UI_ACTIVE )) || return 0; printf '\e[?7h\e[?25h\e[?1049l'; UI_ACTIVE=0; }

draw() {
  local size rows height top i line more="" out
  size=$(stty size 2>/dev/null) || size="24 80"
  rows=${size% *}
  height=$(( rows - 4 ))
  (( height < 1 )) && height=1

  # Scroll just enough to show the selection, and its folder title above it.
  top=$SEL
  while (( top > 0 )) && [[ ${KIND[top-1]} == section ]]; do (( top-- )); done
  (( top < OFFSET )) && OFFSET=$top
  (( SEL >= OFFSET + height )) && OFFSET=$(( SEL - height + 1 ))

  out="  ${BOLD}Exercises${RESET}${DIM} · ${ROOT##*/}${RESET}"$'\e[K\n\e[K\n'
  for (( i = OFFSET; i < OFFSET + height && i < ${#KIND[@]}; i++ )); do
    case ${KIND[i]} in
      section) line="  ${BOLD}${TEXT[i]}${RESET}${NOTE[i]:+  ${DIM}${NOTE[i]}${RESET}}" ;;
      item)
        printf -v line '%-*s' "$NAME_WIDTH" "${TEXT[i]}"
        if (( i == SEL )); then
          line="  ${CYAN}${BOLD}❯ ${line}${RESET}${NOTE[i]:+  ${CYAN}${NOTE[i]}${RESET}}"
        else
          line="    ${line}${NOTE[i]:+  ${DIM}${NOTE[i]}${RESET}}"
        fi ;;
      *) line="" ;;
    esac
    out+="$line"$'\e[K\n'
  done
  (( OFFSET > 0 )) && more+="↑"
  (( i < ${#KIND[@]} )) && more+="↓"

  printf '\e[H%s\e[J\e[%d;1H  %s↑/↓ move · Enter run · q quit%s%s\e[K' \
    "$out" "$rows" "$DIM" "${more:+ · $more more}" "$RESET"
}

# Read one key press into KEY: up, down, home, end, enter, quit or none.
read_key() {
  local key rest="" status
  IFS= read -rsn1 key
  status=$?
  if (( status > 128 )); then KEY=none; return; fi  # interrupted by a signal (window resize)
  if (( status != 0 )); then KEY=quit; return; fi  # end of input
  case $key in
    $'\e')
      IFS= read -rsn2 -t "$ESC_TIMEOUT" rest
      case $rest in
        '[A' | OA) KEY=up ;;
        '[B' | OB) KEY=down ;;
        '[H' | OH) KEY=home ;;
        '[F' | OF) KEY=end ;;
        '') KEY=quit ;;  # Esc on its own
        *) KEY=none ;;
      esac ;;
    '') KEY=enter ;;
    k | K) KEY=up ;;
    j | J) KEY=down ;;
    q | Q) KEY=quit ;;
    *) KEY=none ;;
  esac
}

# Select the next item in direction $1 (1 down, -1 up), wrapping around.
move() {
  local n=${#KIND[@]} i=$SEL
  while :; do
    i=$(( (i + $1 + n) % n ))
    [[ ${KIND[i]} == item ]] && { SEL=$i; return; }
  done
}

# --------------------------------------------------------------------------- #
# Running an exercise
# --------------------------------------------------------------------------- #

system_python() {
  command -v python3 || command -v python || { printf '%sPython 3 not found.%s\n' "$RED" "$RESET" >&2; return 1; }
}

# Set PY to the interpreter for the scripts of folder $1. With a requirements.txt
# in that folder or a parent: .venv's python, after installing the requirements
# the first time (a stamp file in .venv remembers each requirements.txt content).
# Without: .venv's python if there is one, the system python otherwise.
prepare_python() {
  local dir=$1 req="" base stamp
  while :; do
    [[ -f $ROOT/$dir/requirements.txt ]] && { req=$ROOT/$dir/requirements.txt; break; }
    [[ $dir == . ]] && break
    dir=$(dirname "$dir")
  done

  if [[ -z $req ]]; then
    if [[ -x $VENV/bin/python ]]; then PY=$VENV/bin/python; else PY=$(system_python) || return 1; fi
    return 0
  fi

  if [[ ! -x $VENV/bin/python ]]; then
    base=$(system_python) || return 1
    printf '%sCreating the virtual environment .venv ...%s\n' "$DIM" "$RESET"
    "$base" -m venv "$VENV" || { printf '%sCould not create .venv.%s\n' "$RED" "$RESET"; return 1; }
  fi
  stamp=$VENV/.run-sh-requirements-$(cksum < "$req" | cut -d' ' -f1)
  if [[ ! -f $stamp ]]; then
    printf '%sInstalling %s into .venv ...%s\n' "$DIM" "${req#"$ROOT"/}" "$RESET"
    "$VENV/bin/python" -m pip install --disable-pip-version-check --quiet -r "$req" ||
      { printf '%sCould not install %s.%s\n' "$RED" "${req#"$ROOT"/}" "$RESET"; return 1; }
    touch "$stamp"
  fi
  PY=$VENV/bin/python
}

# Run the selected script on the normal screen, so its output stays in the
# terminal's scrollback after the menu is closed.
run_selected() {
  local file=${FILE[SEL]} dir status key
  dir=$(dirname "$file")
  leave_ui
  printf '\n%s▶ %s%s%s  %s(Ctrl+C stops it)%s\n\n' \
    "$BOLD$CYAN" "$file" "${NOTE[SEL]:+ · ${NOTE[SEL]}}" "$RESET" "$DIM" "$RESET"

  if prepare_python "$dir"; then
    trap ':' INT  # Ctrl+C stops the exercise, not this launcher
    (cd "$ROOT/$dir" && exec "$PY" "${file##*/}")
    status=$?
    trap 'exit 130' INT
    case $status in
      0) printf '\n%s✓ Done%s\n' "$GREEN" "$RESET" ;;
      130) printf '\n%s■ Interrupted%s\n' "$YELLOW" "$RESET" ;;
      *) printf '\n%s✗ Exited with code %d%s\n' "$RED" "$status" "$RESET" ;;
    esac
  fi

  printf '%sPress any key to go back to the menu, q to quit.%s' "$DIM" "$RESET"
  IFS= read -rsn1 key
  printf '\n'
  [[ $key == [qQ] ]] && exit 0
  enter_ui
}

# --------------------------------------------------------------------------- #

main() {
  if [[ ! -t 0 || ! -t 1 ]]; then
    printf 'run.sh is interactive: start it from a terminal.\n' >&2
    exit 1
  fi
  discover
  if (( ${#KIND[@]} == 0 )); then
    printf 'No exercise (.py file) found under %s.\n' "$ROOT" >&2
    exit 1
  fi
  SEL=$FIRST

  trap leave_ui EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap ':' WINCH  # interrupts read_key, so the menu is redrawn at the new size
  enter_ui
  while :; do
    draw
    read_key
    case $KEY in
      up) move -1 ;;
      down) move 1 ;;
      home) SEL=$FIRST ;;
      end) SEL=$LAST ;;
      enter) run_selected ;;
      quit) break ;;
    esac
  done
}

main "$@"
