#!/usr/bin/env bash
# eShop terminal frontend: list, view, buy, create, update and delete the
# products of the eShop API.
#
#   ./frontend.sh    ↑/↓ or j/k move · Enter select · q or Esc back
#
# Talks to http://$ESHOP_HOST:$ESHOP_PORT (default 127.0.0.1:8000). When no API
# answers there, it offers to start main.py's app, and stops it on exit.
# Needs curl and jq.

[ -n "${BASH_VERSION:-}" ] || exec bash "$0" "$@"
set -u
shopt -s extglob
export LC_NUMERIC=C  # printf %.2f reads and writes 12.50, whatever the locale

DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
HOST=${ESHOP_HOST:-127.0.0.1} PORT=${ESHOP_PORT:-8000}
BASE=http://$HOST:$PORT API=http://$HOST:$PORT/products
TMP=$(mktemp -d)
SERVER_PID="" UI=0 ONLINE=0 MSG="" ERR="" KEY="" PICK=0 CODE="" BODY="" PRODUCTS="[]" STATS=""
SEL_ID="" SEL_NAME="" SEL_STOCK=0 F=() CATEGORIES=() CARD=52
declare -A CAT_COLOR

B=$'\e[1m' D=$'\e[2m' R=$'\e[0m' INV=$'\e[7m'
RED=$'\e[38;5;203m' GREEN=$'\e[38;5;114m' YELLOW=$'\e[38;5;221m' ACCENT=$'\e[38;5;213m'
SPIN=⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏

MENU=("≡  List products" "◉  View a product" "➤  Buy a product" "✚  Create a product"
      "✎  Update a product" "✖  Delete a product" "✦  Add sample products" "↩  Quit")
SAMPLES=(  # name|description|price|stock|category
  'Mechanical keyboard|Hot-swappable switches, RGB backlight|89.90|25|Electronics'
  'Noise-cancelling headphones|30 h battery, USB-C charging|199.00|12|Electronics'
  'UltraBook 14|14 inch, 16 GB RAM, 512 GB SSD|1149.00|4|Laptops'
  'Watercolor set|24 colors and a travel brush|24.50|40|Arts'
  'Arabica coffee beans|1 kg, medium roast|18.90|60|Food'
  'Linen cushion|45 x 45 cm, natural beige|29.00|0|Home'
  'Cast iron skillet|26 cm, pre-seasoned|39.95|8|Kitchen'
  'Chef knife|20 cm stainless steel blade|59.00|3|Kitchen'
)

# "eshop" in box-drawing letters, painted with a cyan → pink gradient.
LOGO=('┏━╸┏━┓╻ ╻┏━┓┏━┓' '┣╸ ┗━┓┣━┫┃ ┃┣━┛' '┗━╸┗━┛╹ ╹┗━┛╹  ')
paint_logo() {
  local colors=(51 45 39 33 69 105 141 177 213 207 206 205 204 203 209) l i line
  for l in 0 1 2; do
    line=${LOGO[l]} LOGO[l]=$B
    for (( i = 0; i < ${#line}; i++ )); do LOGO[l]+=$'\e[38;5;'"${colors[i]}m${line:i:1}"; done
    LOGO[l]+=$R
  done
}

# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

rep() { local s; printf -v s '%*s' "$2" ''; printf '%s' "${s// /$1}"; }  # $1, $2 times
money() { printf '%.2f €' "$1"; }
# fit TEXT WIDTH / right TEXT WIDTH: TEXT cut or padded to WIDTH characters, left
# or right aligned. (printf's %-10s counts bytes: é or € would shift the columns.)
fit() { if (( ${#1} > $2 )); then printf '%s…' "${1:0:$2-1}"; else printf '%s%*s' "$1" $(( $2 - ${#1} )) ''; fi; }
right() { printf '%*s%s' $(( $2 > ${#1} ? $2 - ${#1} : 0 )) '' "$1"; }
badge() { printf '\e[38;5;%sm●%s %s' "${CAT_COLOR[$1]:-250}" "$R" "$(fit "$1" "${2:-${#1}}")"; }  # CATEGORY [WIDTH]
stock_color() { if (( $1 == 0 )); then printf %s "$RED"; elif (( $1 < 5 )); then printf %s "$YELLOW"; else printf %s "$GREEN"; fi; }

# Products (a JSON list or one object) as lines of \x1f-separated fields, which
# `IFS=$'\x1f' read` splits without dropping empty ones.
rows() {
  jq -r '(if type == "array" then .[] else . end)
    | [.id, .name, .category, .price, .stock, .description, .created_at]
    | map(. // "" | tostring | gsub("[\n\t]"; " ")) | join("\u001f")'
}

# api METHOD PATH [JSON]: call the API, with a spinner unless QUIET=1. Sets CODE
# (000 when nothing answers) and BODY; fails unless CODE is 2xx.
api() {
  local args=(-s -m 5 -o "$TMP/body" -w '%{http_code}' -X "$1" "$API$2") pid i=0
  [[ -n ${3:-} ]] && args+=(-H 'content-type: application/json' --data-binary "$3")
  : > "$TMP/body"
  curl "${args[@]}" > "$TMP/code" & pid=$!
  while [[ ${QUIET:-0} == 0 ]] && kill -0 "$pid" 2>/dev/null; do
    printf '\r  %s%s%s\e[K' "$ACCENT" "${SPIN:i++ % ${#SPIN}:1}" "$R"; sleep 0.05
  done
  wait "$pid"
  [[ ${QUIET:-0} == 0 ]] && printf '\r\e[K'
  CODE=$(<"$TMP/code") BODY=$(<"$TMP/body")
  [[ $CODE == 2* ]]
}

# api_error [SEPARATOR]: the last call's error in words, the API's messages
# joined by SEPARATOR (default " · "), or why there was no answer.
api_error() {
  [[ $CODE == 000 ]] && { printf 'No answer from %s' "$BASE"; return; }
  jq -r --arg sep "${1:- · }" \
    '.detail | if type == "array" then map("\(.loc[-1]): \(.msg)") | join($sep) else tostring end' \
    <<<"$BODY" 2>/dev/null || printf 'HTTP %s' "$CODE"
}
fail() { MSG="$RED✖ $(api_error)"; }

# Fetch every product, for the header's numbers and the product pickers.
refresh() {
  local n stock value
  if api GET /; then
    ONLINE=1 PRODUCTS=$BODY
    IFS=$'\t' read -r n stock value < <(jq -r '[length, (map(.stock) | add // 0), (map(.price * .stock) | add // 0)] | @tsv' <<<"$BODY")
    STATS="$B$n$R products · $B$stock$R items in stock · worth $B$(money "$value")$R"
  else
    [[ $CODE == 000 ]] && ONLINE=0
    PRODUCTS="[]" STATS="$RED$(api_error)$R"
    return 1
  fi
}

# --------------------------------------------------------------------------- #
# Screen
# --------------------------------------------------------------------------- #

header() {
  local status="$GREEN● online$R" note="terminal frontend · q to quit"
  (( ONLINE )) || status="$RED● offline$R"
  [[ -n $SERVER_PID ]] && note="API started by frontend.sh · it stops when you quit"
  printf '\e[H\e[J\n  %s   %s  %s%s%s\n  %s   %s\n  %s   %s%s%s\n\n' \
    "${LOGO[0]}" "$status" "$D" "$BASE" "$R" "${LOGO[1]}" "$STATS" "${LOGO[2]}" "$D" "$note" "$R"
}

# Read one key press into KEY: up, down, left, right, enter, quit or none.
read_key() {
  local k rest="" s=0
  IFS= read -rsn1 k || s=$?
  (( s > 128 )) && { KEY=none; return; }  # interrupted by a window resize
  (( s )) && { KEY=quit; return; }
  case $k in
    $'\e') IFS= read -rsn2 -t 0.05 rest
      case $rest in
        '[A' | OA) KEY=up ;; '[B' | OB) KEY=down ;; '[C' | OC) KEY=right ;; '[D' | OD) KEY=left ;;
        '') KEY=quit ;; *) KEY=none ;;
      esac ;;
    '') KEY=enter ;;
    k | K) KEY=up ;; j | J) KEY=down ;; h | H) KEY=left ;; l | L) KEY=right ;; q | Q) KEY=quit ;;
    *) KEY=none ;;
  esac
}
pause() { printf '\n  %sPress any key to go back%s' "$D" "$R"; read_key; }

# choose TITLE ITEM...: arrow-key menu, starting on item PICK. Sets PICK to the
# chosen item; fails when the user backs out (q, Esc).
choose() {
  local title=$1 rows height off=0 i frame; shift
  local items=("$@")
  (( PICK < $# )) || PICK=0
  while :; do
    rows=$(stty size); rows=${rows% *}
    height=$(( rows - 12 )); (( height < 3 )) && height=3
    (( PICK < off )) && off=$PICK
    (( PICK >= off + height )) && off=$(( PICK - height + 1 ))
    frame=$(
      header
      printf '  %s%s%s\n\n' "$B" "$title" "$R"
      for (( i = off; i < $# && i < off + height; i++ )); do
        if (( i == PICK )); then printf '  %s❯ %s%s\n' "$ACCENT$B" "${items[i]}" "$R"
        else printf '    %s\n' "${items[i]}"; fi
      done
      (( $# > height )) && printf '    %s%d/%d%s\n' "$D" $(( PICK + 1 )) $# "$R"
      [[ -n $MSG ]] && printf '\n  %s%s' "$MSG" "$R"
      printf '\e[%d;1H  %s↑/↓ move · Enter select · q back%s' "$rows" "$D" "$R"
    )
    printf '%s' "$frame"
    read_key
    [[ $KEY != none ]] && MSG=""
    case $KEY in
      up) PICK=$(( (PICK + $# - 1) % $# )) ;;
      down) PICK=$(( (PICK + 1) % $# )) ;;
      enter) return 0 ;;
      quit) return 1 ;;
    esac
  done
}

# pick_product TITLE: choose a product from the list; sets SEL_ID and SEL_NAME.
pick_product() {
  local id name cat price stock rest ids=() names=() stocks=() labels=()
  refresh || { fail; return 1; }
  while IFS=$'\x1f' read -r id name cat price stock rest; do
    ids+=("$id") names+=("$name") stocks+=("$stock")
    labels+=("#$(fit "$id" 4) $(fit "$name" 26) $(fit "$cat" 12) $(right "$(money "$price")" 12)  ×$stock")
  done < <(rows <<<"$PRODUCTS")
  (( ${#ids[@]} )) || { MSG="${YELLOW}No products yet: create one, or add the samples"; return 1; }
  PICK=0
  choose "$1" "${labels[@]}" || return 1
  SEL_ID=${ids[PICK]} SEL_NAME=${names[PICK]} SEL_STOCK=${stocks[PICK]}
}

# Print ERR, the API's refusal of the last input, one message per line.
show_errors() {
  local line
  [[ -n $ERR ]] || return 0
  while IFS= read -r line; do printf '  %s✖ %s%s\n' "$RED" "$line" "$R"; done <<<"$ERR"
  printf '\n'
}

# --------------------------------------------------------------------------- #
# Product form
# --------------------------------------------------------------------------- #

# ask LABEL DEFAULT: read one field with readline, starting from DEFAULT.
ask() {
  local value prompt="  $(fit "$1" 12) "$'\001'"$ACCENT"$'\002'"›"$'\001'"$R"$'\002'" "
  IFS= read -e -r -i "$2" -p "$prompt" value || return 1
  [[ $1 == Name && -z $value ]] && return 1
  F+=("$value")
}

# pick_category CURRENT: choose a category with ←/→ on one line; adds it to F.
pick_category() {
  local i=0 j n=${#CATEGORIES[@]} chips
  for j in "${!CATEGORIES[@]}"; do [[ ${CATEGORIES[j]} == "$1" ]] && i=$j; done
  while :; do
    chips=""
    for j in "${!CATEGORIES[@]}"; do
      if (( j == i )); then chips+=$'\e[38;5;'"${CAT_COLOR[${CATEGORIES[j]}]}m$INV$B ${CATEGORIES[j]} $R "
      else chips+="$D ${CATEGORIES[j]} $R "; fi
    done
    printf '\r  %-12s %s›%s %s %s←/→%s\e[K' Category "$ACCENT" "$R" "$chips" "$D" "$R"
    read_key
    case $KEY in
      left | up) i=$(( (i + n - 1) % n )) ;;
      right | down) i=$(( (i + 1) % n )) ;;
      enter) break ;;
      quit) printf '\n'; return 1 ;;
    esac
  done
  printf '\n'
  F+=("${CATEGORIES[i]}")
}

# form TITLE NAME DESCRIPTION PRICE STOCK CATEGORY: edit the fields, starting
# from the values given; sets F. Fails if the name is left empty (cancel).
form() {
  local ok=0
  header
  printf '  %s%s%s   %sEnter: next field · empty name: cancel%s\n\n' "$B" "$1" "$R" "$D" "$R"
  show_errors
  F=()
  printf '\e[?25h\e[?7h'  # show the cursor, let long input wrap
  { ask Name "$2" && ask Description "$3" && ask "Price (€)" "$4" && ask Stock "$5"; } || ok=1
  printf '\e[?25l\e[?7l'
  (( ok == 0 )) && pick_category "$6"
}

# The API's JSON body from F. Price and stock go as text: the API converts and
# checks them. A comma works as the decimal point too.
to_json() {
  jq -nc --arg name "${F[0]}" --arg desc "${F[1]}" --arg price "${F[2]/,/.}" --arg stock "${F[3]}" --arg cat "${F[4]}" \
    '{name: $name, description: (if $desc == "" then null else $desc end), price: $price, stock: $stock, category: $cat}'
}

# submit TITLE METHOD PATH VALUES...: show the form until the API accepts it.
submit() {
  local title=$1 method=$2 path=$3 verb=Created; shift 3
  local values=("$@")
  [[ $method == PUT ]] && verb=Updated
  ERR=""
  while form "$title" "${values[@]}"; do
    if api "$method" "$path" "$(to_json)"; then
      MSG="$GREEN✔ $verb #$(jq -r .id <<<"$BODY") ${F[0]}"
      # POST answers 200 instead of 201 when the name existed: stock was added.
      [[ $method == POST && $CODE == 200 ]] &&
        MSG="$GREEN✔ $(jq -r '"#\(.id) \(.name) already existed"' <<<"$BODY"): +${F[3]} in stock, now $(jq -r .stock <<<"$BODY")"
      return
    fi
    ERR=$(api_error $'\n') values=("${F[@]}")
  done
  MSG="${D}Cancelled"
}

# --------------------------------------------------------------------------- #
# Actions
# --------------------------------------------------------------------------- #

list_products() {
  local id name cat price stock rest line
  refresh || { fail; return; }
  line=$(rep ─ 68)
  header
  printf '  %s≡  Products%s\n\n  ╭%s╮\n' "$B" "$R" "$line"
  printf "  │ $D%4s  %-24s  %-13s  %12s  %5s$R │\n  ├%s┤\n" ID NAME CATEGORY PRICE STOCK "$line"
  while IFS=$'\x1f' read -r id name cat price stock rest; do
    printf '  │ %s%4s%s  %s  %s  %s  %s%5s%s │\n' "$D" "$id" "$R" "$(fit "$name" 24)" \
      "$(badge "$cat" 11)" "$(right "$(money "$price")" 12)" "$(stock_color "$stock")" "$stock" "$R"
  done < <(rows <<<"$PRODUCTS")
  [[ $PRODUCTS == "[]" ]] && printf '  │ %s%-66s%s │\n' "$D" "No products yet: create one, or add the samples." "$R"
  printf '  ╰%s╯\n' "$line"
  pause
}

# card TEXT: one line of the product card (TEXT may hold colors).
card() {
  local plain=${1//$'\e['*([0-9;])m/} pad
  pad=$(( CARD - 4 - ${#plain} )); (( pad < 0 )) && pad=0
  printf '  │ %s%s%*s │\n' "$1" "$R" "$pad" ''
}
field() { card "$D$(fit "$1" 10)$R$2"; }

view_product() {
  local id name cat price stock desc created n level l
  pick_product "◉  View which product?" || return
  api GET "/$SEL_ID" || { fail; return; }
  IFS=$'\x1f' read -r id name cat price stock desc created < <(rows <<<"$BODY")
  n=$(( stock > 10 ? 10 : stock )) created=${created:0:16}
  if (( stock == 0 )); then level="${RED}sold out"
  elif (( stock < 5 )); then level="${YELLOW}low stock"
  else level="${GREEN}in stock"; fi
  header
  printf '  ╭─ %s#%s%s %s╮\n' "$ACCENT$B" "$id" "$R" "$(rep ─ $(( CARD - 6 - ${#id} )))"
  card "$B$(fit "$name" $(( CARD - 4 )))"
  if [[ -n $desc ]]; then
    while IFS= read -r l; do card "$D$l"; done < <(fold -s -w $(( CARD - 4 )) <<<"$desc")
  else card "${D}No description"; fi
  card ""
  field Category "$(badge "$cat")"
  field Price "$B$(money "$price")"
  field Stock "$(stock_color "$stock")$stock  $(rep ▰ $n)$D$(rep ▱ $(( 10 - n )))$R  $level"
  field Added "$D${created/T/ } UTC"
  printf '  ╰%s╯\n' "$(rep ─ $(( CARD - 2 )))"
  pause
}

update_product() {
  local id name cat price stock desc created
  pick_product "✎  Update which product?" || return
  api GET "/$SEL_ID" || { fail; return; }
  IFS=$'\x1f' read -r id name cat price stock desc created < <(rows <<<"$BODY")
  submit "✎  Update #$id" PUT "/$id/update" "$name" "$desc" "$(printf '%.2f' "$price")" "$stock" "$cat"
}

delete_product() {
  local k
  pick_product "✖  Delete which product?" || return
  header
  printf '  %s✖  Delete #%s %s?%s  This cannot be undone.  %s[y/N]%s ' "$RED$B" "$SEL_ID" "$SEL_NAME" "$R" "$B" "$R"
  IFS= read -rsn1 k
  [[ $k == [yY] ]] || { MSG="${D}Kept #$SEL_ID $SEL_NAME"; return; }
  if api DELETE "/$SEL_ID/delete"; then MSG="$GREEN✔ Deleted #$SEL_ID $SEL_NAME"; else fail; fi
}

# Pick a product, then ask how many to buy until the API accepts (an empty
# quantity cancels). The API finds the product by its name.
buy_product() {
  local qty=1 prompt="  $(fit Quantity 12) "$'\001'"$ACCENT"$'\002'"›"$'\001'"$R"$'\002'" "
  pick_product "➤  Buy which product?" || return
  ERR=""
  while :; do
    header
    printf '  %s➤  Buy %s%s   %s%s%s in stock%s · empty quantity: cancel%s\n\n' "$B" "$SEL_NAME" "$R" \
      "$(stock_color "$SEL_STOCK")" "$SEL_STOCK" "$R" "$D" "$R"
    show_errors
    printf '\e[?25h'
    IFS= read -e -r -i "$qty" -p "$prompt" qty || qty=""
    printf '\e[?25l'
    [[ -n $qty ]] || break
    if api POST /buy "$(jq -nc --arg name "$SEL_NAME" --arg stock "$qty" '{name: $name, stock: $stock}')"; then
      MSG="$GREEN✔ Bought $qty × $(jq -r '"\(.name) (#\(.id)) · \(.stock) left"' <<<"$BODY")"
      return
    fi
    ERR=$(api_error $'\n')
  done
  MSG="${D}Cancelled"
}

add_samples() {
  local n=${#SAMPLES[@]} i=0 ok=0 new=0 filled name desc price stock cat errors=""
  header
  printf '  %s✦  Adding %d sample products%s\n\n' "$B" "$n" "$R"
  for (( i = 1; i <= n; i++ )); do
    IFS='|' read -r name desc price stock cat <<<"${SAMPLES[i-1]}"
    F=("$name" "$desc" "$price" "$stock" "$cat")
    if QUIET=1 api POST /new "$(to_json)"; then (( ok++, new += CODE == 201 )); else errors+="  $RED✖ $name: $(api_error)$R"$'\n'; fi
    filled=$(( i * 30 / n ))
    printf '\r  %s%s%s%s%s  %d/%d  %s%s%s\e[K' "$ACCENT" "$(rep █ $filled)" "$D" \
      "$(rep ░ $(( 30 - filled )))" "$R" "$i" "$n" "$D" "$name" "$R"
    sleep 0.08  # long enough to see the bar move
  done
  printf '\n\n%s' "$errors"
  MSG="✦ Sample products: $new new, $(( ok - new )) restocked"
  if (( ok == n )); then MSG=$GREEN$MSG; else MSG="$YELLOW$MSG, $(( n - ok )) failed"; pause; fi
}

# --------------------------------------------------------------------------- #

start_server() {
  local py=$DIR/../.venv/bin/python i
  [[ -x $py ]] || py=python3
  (cd "$DIR" && exec "$py" -m uvicorn main:app --host "$HOST" --port "$PORT") > "$TMP/server.log" 2>&1 &
  SERVER_PID=$!
  for (( i = 0; i < 100; i++ )); do
    printf '\r  %s%s%s Starting the API ...' "$ACCENT" "${SPIN:i % ${#SPIN}:1}" "$R"
    QUIET=1 api GET /health && { printf '\r\e[K'; return 0; }
    kill -0 "$SERVER_PID" 2>/dev/null || break
    sleep 0.1
  done
  printf '\r\e[K  %sThe API did not start:%s\n\n' "$RED" "$R"
  tail -n 5 "$TMP/server.log"
  return 1
}

# The categories the API accepts, from its OpenAPI schema: they follow model.py.
load_categories() {
  local colors=(45 141 213 214 114 180 75 203 222 156) i=0 c
  mapfile -t CATEGORIES < <(curl -s -m 5 "$BASE/openapi.json" | jq -r '.components.schemas.Category.enum[]?' 2>/dev/null)
  (( ${#CATEGORIES[@]} )) || { printf 'Could not read the categories from %s/openapi.json\n' "$BASE" >&2; exit 1; }
  for c in "${CATEGORIES[@]}"; do CAT_COLOR[$c]=${colors[i++ % ${#colors[@]}]}; done
}

cleanup() {
  (( UI )) && printf '\e[?7h\e[?25h\e[?1049l'
  if [[ -n $SERVER_PID ]] && kill "$SERVER_PID" 2>/dev/null; then
    wait "$SERVER_PID" 2>/dev/null
    printf '  %sStopped the API that frontend.sh had started.%s\n' "$D" "$R"
  fi
  rm -rf "$TMP"
}

main() {
  local k choice=0 cmd
  [[ -t 0 && -t 1 ]] || { echo "frontend.sh is interactive: start it from a terminal." >&2; exit 1; }
  for cmd in curl jq; do
    command -v "$cmd" >/dev/null || { echo "frontend.sh needs $cmd." >&2; exit 1; }
  done
  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM
  trap ':' WINCH  # interrupts read_key, so the screen is redrawn at the new size

  if ! QUIET=1 api GET /health; then
    printf '  %sNo eShop API answers at %s.%s Start it? %s[Y/n]%s ' "$YELLOW" "$BASE" "$R" "$B" "$R"
    IFS= read -rsn1 k; printf '\n'
    [[ $k == [nN] ]] && exit 1
    start_server || exit 1
  fi
  load_categories
  paint_logo
  printf '\e[?1049h\e[?25l\e[?7l'; UI=1  # alternate screen, hidden cursor, no line wrap

  while :; do
    refresh
    PICK=$choice
    choose "What do you want to do?" "${MENU[@]}" || break
    choice=$PICK
    case $choice in
      0) list_products ;;
      1) view_product ;;
      2) buy_product ;;
      3) submit "✚  New product" POST /new "" "" "" 0 "" ;;
      4) update_product ;;
      5) delete_product ;;
      6) add_samples ;;
      7) break ;;
    esac
  done
}

main "$@"
