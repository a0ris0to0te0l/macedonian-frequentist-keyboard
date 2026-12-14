#!/bin/sh
# Try a candidate Macedonian layout in the current X11 session.
#
#   ./try-layout.sh bds          Macedonian on BDS: shared letters on their BDS keys, ќ њ љ џ ј ѓ on щ ь я ю й э
#   ./try-layout.sh bdsplus      the same with six letters moved (и о с з в т)
#   ./try-layout.sh alternation  optimised, hand alternation
#   ./try-layout.sh rolls        optimised, same-hand rolls
#   ./try-layout.sh custom       custom proposal: BDS punctuation, vowels on the left hand
#   ./try-layout.sh off          back to the normal layouts
#
# The candidate replaces the standard Macedonian layout as the third layout
# (us, bg, <candidate>, cn). Nothing is installed: the change lasts until
# "off", a logout, or until the desktop's keyboard settings are changed.
set -eu
cd "$(dirname "$0")"

NORMAL_LAYOUTS="us,bg,mk,cn"
NORMAL_VARIANTS=",bekl,nodeadkeys,"

case "${1:-}" in
  bds|bdsplus|alternation|rolls|custom)
    setxkbmap -I"$PWD/xkb" -layout "us,bg,mkopt,cn" -variant ",bekl,$1," -print \
      | xkbcomp -w 0 -I"$PWD/xkb" - "$DISPLAY"
    echo "Third layout is now: Macedonian candidate '$1'. Run './try-layout.sh off' to undo."
    ;;
  off)
    setxkbmap -layout "$NORMAL_LAYOUTS" -variant "$NORMAL_VARIANTS"
    echo "Back to $NORMAL_LAYOUTS."
    ;;
  *)
    sed -n '2,13p' "$0"; exit 1 ;;
esac
